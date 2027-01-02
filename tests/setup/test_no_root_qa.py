"""No device, saved state, network, signing or candidate dispatch."""
from contextlib import redirect_stdout, redirect_stderr, nullcontext
import io
import json
from pathlib import Path
import runpy
import subprocess
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[2]
QA = runpy.run_path(str(ROOT / 'scripts/no-root-qa.py'))
REPLAY = runpy.run_path(str(ROOT / 'scripts/no-root-replay.py'))


class NoRootQA(unittest.TestCase):
    def test_default_is_offline_and_cannot_grant_acceptance(self):
        output = io.StringIO()
        with patch.dict(QA['INPUTS'], git=Mock(side_effect=[b'', b'a'*40])), \
                patch.object(subprocess, 'run', side_effect=AssertionError), redirect_stdout(output):
            self.assertEqual(QA['main']([]), 0)
        plan = json.loads(output.getvalue())
        self.assertFalse(plan['release_acceptance'])
        self.assertNotIn('results', plan)
        self.assertEqual(set(plan['scope']), QA['ALL'])
        self.assertEqual(set(plan['checks']), {'window', 'viewport', 'input-and-startup', 'pair-and-rollback'})
        for args in (['--device-replay'], ['--network-home', 'stock'], ['--prior-catalog', 'x']):
            with self.assertRaises(SystemExit), redirect_stderr(io.StringIO()):
                QA['main'](args)

    def test_source_includes_removals_and_expands_unknowns(self):
        for name, scope in [('native/app/native.js', {'controls', 'startup', 'update-recovery'}),
                            ('launcher/theme.css', {'ui-controls'}), ('unknown', QA['ALL'])]:
            with patch.dict(QA['INPUTS'], snapshot=Mock(side_effect=[{name: 'old'}, {}])):
                self.assertEqual(QA['source_scope']('before', 'after'), scope)
        self.assertEqual(list(QA['commands'](set())), [])

    def test_verified_artifacts_only_expand_source_scope(self):
        def catalog():
            return dict(engine=dict(sha256='a'*64), releases={
                name: dict(components=[dict(name=k, sha256='b'*64) for k in ('home', 'helper')])
                for name in ('no-root', 'no-root-720p')})
        current, previous = catalog(), catalog()
        flags = SimpleNamespace(artifact='new', prior_catalog='old')
        trusted = dict(trusted_tools=nullcontext, verify_artifact=Mock(return_value=(
            b'new', current, dict(source='c'*40, run_id=123, attempt=1))),
            read=Mock(return_value=b'old'), ENVELOPE='fixture', verify_catalog=Mock(return_value=previous))
        check = Mock()
        with patch.object(runpy, 'run_path', return_value=trusted), patch.dict(QA['INPUTS'], verify_inputs=check):
            self.assertEqual(QA['artifact_scope'](flags, 'head', {}), {'update-recovery'})
            check.assert_called_once_with('c'*40, 'head')
            current['releases']['no-root-720p']['components'][1]['sha256'] = 'f'*64
            report = {}
            self.assertEqual(QA['artifact_scope'](flags, 'head', report), {'controls', 'startup', 'update-recovery'})
            self.assertEqual(report['changed_packages'], ['no-root-720p/helper'])
            current['releases']['no-root']['components'][0]['sha256'] = 'e'*64
            self.assertEqual(QA['artifact_scope'](flags, 'head', {}), QA['ALL'])
            trusted['verify_catalog'].side_effect = ValueError('invalid signature')
            with self.assertRaises(ValueError):
                QA['artifact_scope'](flags, 'head', {})

    def test_no_retry_and_no_shortcut_from_simulation_to_network_success(self):
        plan = list(QA['commands'](set(), 'overlay', True))
        self.assertEqual([case for case, _ in plan], ['synthetic-arm', 'network-home'])
        self.assertIn('click.cytv.overlay', plan[-1][1])
        valid = dict(status='pass', surface='overlay', path='network HOME', start='com.webos.app.mediadiscovery',
                     start_confirmed=True, home_sent=True, actual='requested destination',
                     expected='requested destination', first_expected_foreground_ms=20, stable_foreground_ms=1020)
        for bad in (dict(surface='card'), dict(stable_foreground_ms=1019), dict(home_sent=False),
                    dict(cleanup='disconnect-unconfirmed'), dict(actual='unknown'), {}):
            reply = SimpleNamespace(returncode=0, stdout=json.dumps(dict(valid, **bad)))
            with patch.object(subprocess, 'run', side_effect=[OSError(), reply]) as run:
                results = QA['execute'](plan)
            self.assertEqual(run.call_count, 2)
            self.assertEqual(results['synthetic-arm']['outcome'], 'blocked')
            self.assertEqual(results['network-home']['outcome'], 'blocked' if bad else 'passed')

    def test_device_replay_requires_idle_pinned_developer_profile(self):
        from cytv.state import Store
        from cytv.transport import SSH
        profile = dict(host='fixture', edition='no-root', port=9922)
        qa = dict(PROFILE=Path('unused'), saved_profile=lambda _: ('fixture', 'id', None), neighbor_mac=lambda _: 'id')
        with patch.object(runpy, 'run_path', return_value=qa), patch('sys.platform', 'darwin'), \
                patch.object(Store, '__init__', return_value=None), patch.object(Store, 'lock', return_value=nullcontext()), \
                patch.object(Store, 'profiles') as profiles, patch.object(Store, 'pending') as pending, \
                patch.object(Store, 'connection_profile', return_value=(profile, False)), \
                patch.object(Store, 'device_path', return_value=None), patch.object(SSH, 'connect') as connect:
            for saved, busy in [([], False), ([profile], True), ([dict(profile, connection='root-ssh')], False),
                                ([profile, profile], False)]:
                profiles.return_value, pending.return_value = saved, busy
                with self.assertRaises(ValueError):
                    REPLAY['on_device'](b'fixture', 'expected')
            connect.assert_not_called()
            profiles.return_value = [profile]
            remote = connect.return_value
            remote.run.return_value = 'wrong'
            with self.assertRaises(ValueError):
                REPLAY['on_device'](b'fixture', 'expected')
            self.assertTrue(connect.call_args.kwargs['require_pin'])
            self.assertFalse(connect.call_args.kwargs['persist'])
            self.assertIn('prisoner', remote.run.call_args.args[0])
            self.assertIn('trap ', remote.run.call_args.args[0])
            remote.close.assert_called_once()
