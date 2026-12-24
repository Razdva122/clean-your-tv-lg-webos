import json
import shlex
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from cytv import cli, diagnostics, i18n, state
from cytv.desktop import DesktopConsole
from cytv.errors import TVCommandError
from cytv.operations import Installer
from cytv.recovery_state import assess, assessment_summary


class UnconfirmedBetaSubmissionTests(unittest.TestCase):
    def setUp(self):
        self.addCleanup(i18n.set_language, i18n.language_choice())
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.store = state.Store(folder.name)
        self.profile = state.target('192.0.2.10', 'root', root_variant='node012-beta')
        self.store.save(self.profile)
        state.private_write(self.store.device_dir(self.profile) / 'known_hosts', b'fixture-pin')
        self.observation = {'status': 'read', 'deployment_stage': 'install-submitting',
                            'deploy_lease': 'open', 'private': 'PRIVATE'}
        self.remote = Mock()
        self.remote.run.side_effect = self.run_command
        self.events = []

    def run_command(self, command, **options):
        if 'CYTV_NODE_VERSION' in command:
            return 'CYTV_NODE_VERSION v0.12.2'
        if 'NODE_OPTIONS' in command and b'deploy.json' in options.get('data', b''):
            return json.dumps(self.observation)
        return ''

    def command(self, action, *options, write=None):
        args = [action, '--edition', 'root', '--host', self.profile['host'], '--port', '22',
                '--data-dir', str(self.store.root), '--language', 'en', *options]
        with patch('cytv.package.verify_payload', return_value={}), \
                patch('cytv.root_runtime.select_payload', return_value=(self.store.root, {})):
            return cli.main(args, ask=lambda _: 'y', write=write or DesktopConsole(
                lambda key, value: self.events.append((key, value))), connect=lambda *_: self.remote)

    def test_read_only_reports_the_tv_checkpoint_without_creating_a_host_receipt(self):
        def snapshot():
            return {p: p.read_bytes() for p in self.store.root.rglob('*') if p.is_file()}
        before = snapshot()
        for stage in ('install-submitting', 'install-accepted'):
            with self.subTest(stage=stage):
                self.observation['deployment_stage'] = stage
                lines = []
                self.assertEqual(self.command('status', '--read-only', write=lines.append), 0, lines)
                result = json.loads(lines[-1])
                self.assertEqual(result['status']['deployment_stage'], stage)
                self.assertEqual(result['recovery'], {'state': 'blocked', 'reason': 'root-submission-unverified',
                                                      'actions': ['check', 'retain-evidence']})
                self.assertNotIn('PRIVATE', str(lines))
                lines = []
                self.assertEqual(self.command('status', '--result-json', write=lines.append), 0, lines)
                self.assertEqual(json.loads(lines[-1])['outcome'], {'state': 'waiting-for-evidence', 'action': 'check'})
                self.assertEqual(snapshot(), before)

    def test_status_and_recovery_only_offer_to_check_and_retain_evidence(self):
        for action in ('status', 'recover'):
            with self.subTest(action=action):
                self.events.clear()
                self.assertEqual(self.command(action), 0, self.events)
                plans = [v for k, v in self.events if k == 'recovery-plan']
                self.assertTrue(plans)
                self.assertEqual(plans[-1]['state'], 'blocked')
                self.assertEqual(plans[-1].get('reason'), 'root-submission-unverified')
                self.assertEqual(plans[-1]['actions'], ['check', 'retain-evidence'])
                report = json.loads(next(Path(v) for k, v in self.events if k == 'report').read_text())
                self.assertIsNone(report['pending'])
                self.assertEqual(report['status']['deployment_stage'], 'install-submitting')
                self.assertFalse(report['status']['can_resume_root_setup'])
                advice = report['recovery']
                self.assertEqual(assessment_summary(advice), assessment_summary(plans[-1]))
                self.assertEqual(advice['category'], 'interrupted-install')
                self.assertEqual(advice['next_action'], 'retain-evidence')
                self.assertEqual(assessment_summary(advice)['reason'], 'root-submission-unverified')
                facts = report['recovery_evidence']
                self.assertIn(('recovery-evidence', facts), self.events)
                self.assertEqual(facts['packages'], 'Package state is unknown.')
                self.assertEqual(facts['home'], 'Home routing is unknown.')
                self.assertEqual(facts['remaining'], 'Install')
                self.assertNotIn('PRIVATE', json.dumps(report))
                self.assertIsNone(self.store.pending(self.profile))
                self.remote.upload.assert_not_called()
                self.remote.upload_file.assert_not_called()
                for call in self.remote.luna.call_args_list:
                    self.assertIn(call.args[0], ('com.webos.service.tv.systemproperty/getSystemInfo',
                                                 'com.webos.service.tvpower/power/getPowerState'))

    def failed_restore_report(self):
        installation = dict(state='unsupported', reason='unsupported_device', can_install=False, can_maintain=False)

        def run(command, **options):
            if 'install_driver.py' in command:
                return json.dumps(dict(state='unsupported', installation=installation))
            if 'deploy.py' in command:
                raise TVCommandError(1)
            return self.run_command(command, **options)

        self.remote.run.side_effect = run
        with patch.object(Installer, '_python', return_value='python3'), \
                patch.object(Installer, 'coordinator_code', return_value='/fixture'):
            self.assertEqual(self.command('restore', '--yes'), 2)
        report = json.loads(next(Path(v) for k, v in self.events if k == 'report').read_text())
        self.assertEqual(report['reason_code'], 'ssh-command-failed')
        self.assertEqual(report['ssh_command']['exit_status'], 1)
        self.assertEqual(report['status']['product']['installation'], installation)
        return report

    def test_failed_restore_keeps_both_the_incompatible_inspection_and_the_tv_marker(self):
        report = self.failed_restore_report()
        self.assertEqual(report['recovery']['state'], 'blocked')
        self.assertEqual(report['status']['deployment_stage'], 'install-submitting')
        self.assertIsNone(report['pending'])

    def test_inconsistent_tv_journal_cannot_supply_a_stage_after_restore_failure(self):
        self.observation['status'] = 'inconsistent'
        report = self.failed_restore_report()
        self.assertNotIn('deployment_stage', report['status'])
        self.assertNotIn('recovery_evidence', report)

    def test_only_a_current_beta_submission_can_replace_idle(self):
        stage = {'deployment_stage': 'install-submitting'}
        for profile, observation in (
                ({'edition': 'no-root'}, stage), ({'edition': 'root'}, stage),
                (self.profile, dict(stage, pending={'action': 'install'})),
                (self.profile, {'device': {'product': {'installation': {'reason': 'unsupported_device'}}}}),
                (self.profile, {'deployment_stage': 'installed-recovery-only'}),
                (self.profile, {'deployment_stage': 'absent'}),
                (self.profile, {'deployment_stage': 'PRIVATE'})):
            self.assertEqual(assess(profile, None, observation)['state'], 'idle')
        self.assertEqual(assess(self.profile, None, dict(stage, active_operation='PRIVATE'))['reason'],
                         'foreign-operation')
        self.assertEqual(assess(self.profile, {'action': 'install', 'previous': {}}, stage)['reason'],
                         'inherited-operation')
        self.assertEqual(assess(self.profile, None, {'device': stage})['state'], 'blocked')


class BetaDiagnosticsTests(unittest.TestCase):
    def test_report_keeps_repair_stage_and_passive_observations_without_raw_data(self):
        with TemporaryDirectory() as folder:
            store = state.Store(folder)
            profile = state.target('192.0.2.10', 'root', root_variant='node012-beta')
            error = TVCommandError(1)
            error.root_beta_repair_failure = {
                'stage': 'register', 'reason': 'timeout', 'message': 'private exception'
            }
            tv = {'root_beta_state': {'status': 'read', 'runner': 'patched',
                                      'pending_proof': 'original', 'ready_proof': 'missing',
                                      'private': 'private content'}}
            report = json.loads(Path(diagnostics.create_report(
                store, 'recover', profile, 'recover', error, tv)).read_text())
            self.assertEqual(report['root_beta_repair_failure'], {
                'stage': 'register', 'reason': 'timeout'
            })
            self.assertEqual(report['tv']['root_beta_state']['runner'], 'patched')
            self.assertNotIn('private', json.dumps(report['tv']['root_beta_state']))
            self.assertNotIn('private exception', json.dumps(report))

    def test_passive_read_uses_system_node_from_stdin_only(self):
        from cytv import root_passive

        remote = Mock()
        remote.run.return_value = '{"status":"read","runner":"original","private":"secret"}'
        self.assertEqual(root_passive.collect_beta(remote), {'status': 'read', 'runner': 'original'})
        command = remote.run.call_args.args[0]
        self.assertEqual(command, 'env -u NODE_OPTIONS -u NODE_PATH /usr/bin/node')
        self.assertIn(b'recovery-provision.pending.json', remote.run.call_args.kwargs['data'])
        remote.upload.assert_not_called()

    def test_private_python_binding_failure_exports_only_fixed_stage(self):
        from cytv import root_install_recovery
        from cytv.operations import Installer

        with TemporaryDirectory() as folder:
            root = Path(folder)
            (root/'python_binding.py').write_text(
                "def verify_binding(_): raise ValueError('private binding path')\n")
            # Model the POSIX TV path, including on a Windows installer host.
            stage = root.as_posix()
            observed = []

            def execute(command, *, timeout):
                argv = shlex.split(command)
                self.assertEqual(argv[-2:], [stage+'/provision.py', 'repair_beta_recovery'])
                result = subprocess.run(argv, capture_output=True, text=True, timeout=timeout)
                observed.append(result)
                raise TVCommandError(result.returncode)

            installer = Mock()
            installer._python_command = Installer._python_command
            installer.remote.run.side_effect = execute
            with patch.object(root_install_recovery, 'recovery_python', return_value=sys.executable):
                with self.assertRaises(TVCommandError):
                    root_install_recovery.run(installer, stage, 'provision.py',
                                              ['repair_beta_recovery'], timeout=10)
            result, = observed
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stderr, '')
        self.assertEqual(json.loads(result.stdout), {'returnValue': False,
            'root_beta_repair_failure': {'stage': 'python-binding', 'reason': 'failed'}})

    def test_ssh_failure_envelope_is_projected(self):
        from cytv.transport import SSH

        ssh = SSH.__new__(SSH)
        ssh._command_channel = Mock()

        def chunks(*args):
            yield b'{"returnValue":false,"root_beta_repair_failure":{"stage":"write-runner","reason":"failed","raw":"private"}}'
            raise TVCommandError(1)

        ssh.chunks = chunks
        with self.assertRaises(TVCommandError) as error:
            ssh.run('fixture')
        self.assertEqual(error.exception.root_beta_repair_failure,
                         {'stage': 'write-runner', 'reason': 'failed'})

    def test_interrupted_beta_status_does_not_launch_service_or_stage_recovery(self):
        from cytv.operations import Installer

        installer = Mock(profile={'edition': 'root', 'root_variant': 'node012-beta'}, tv_info={})
        installer.store.pending.return_value = None
        observation = {'status': 'read', 'deployment_stage': 'provision-finalize-starting',
                       'runner': 'patched', 'ready_proof': 'missing'}
        with patch('cytv.diagnostic_context.collect_node_version'), \
                patch('cytv.root_passive.collect_beta', return_value=observation):
            result = Installer.status(installer)
        self.assertEqual(result['deployment_stage'], 'provision-finalize-starting')
        self.assertEqual(installer.tv_info['root_beta_state'], observation)
        installer._status.assert_not_called()
        installer._collect_observed_root_diagnostics.assert_not_called()
