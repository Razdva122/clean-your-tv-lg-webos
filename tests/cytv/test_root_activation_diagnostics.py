"""Read fixed metadata and bounded log categories without executing retained code."""
import importlib
import json
import os
from pathlib import Path
import tempfile
import unittest


@unittest.skipUnless(os.name == 'posix', 'TV filesystem metadata requires POSIX')
class ActivationSnapshotTests(unittest.TestCase):
    def setUp(self):
        self.module=importlib.import_module('cytv.root_activation_diagnostics')
        namespace={'__name__':'fixture'}
        exec(self.module.PROGRAM,namespace)
        self.read_snapshot=namespace['snapshot']
        self.namespace=namespace
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name).resolve()/'root';self.root.mkdir(mode=0o700)
        self.installed=Path(self.tmp.name).resolve()/'apps';self.installed.mkdir(mode=0o700)
        (self.root/'release.json').write_text('{"version":"0.8.4","secret":"PRIVATE"}')
        app=self.installed/'usr/palm/applications/com.cleanyourtv.root.preview'
        app.mkdir(parents=True);(app/'appinfo.json').write_text('{"id":"com.cleanyourtv.root.preview","version":"0.8.4","secret":"PRIVATE"}')
        self.log=self.root/'emergency.log';self.log.write_text('ValueError: Inactive or stale health context\n');self.log.chmod(0o600)

    def snapshot(self,cursor=None):
        return self.read_snapshot(self.root,self.installed,os.getuid(),cursor)

    def test_versions_and_legacy_refusal_are_observations_not_admission(self):
        result=self.snapshot()
        self.assertEqual(result['runtime_release'],'0.8.4')
        self.assertEqual(result['components'],{'root':'0.8.4'})
        self.assertEqual(result['component_reads']['system_updater'],'missing')
        self.assertEqual(result['health_log'],{'status':'read','scope':'historical-tail','health_refusal':'generic'})
        self.assertNotIn('PRIVATE',json.dumps(result))
        self.assertFalse(any('can_resume' in k for k in result))

    def test_only_new_attempt_events_are_classified_after_cursor(self):
        before=self.snapshot()
        with self.log.open('a') as out:
            out.write(json.dumps({'event':'health-context-rejected','reason':'boot-mismatch','token':'PRIVATE'})+'\n')
            out.write(json.dumps({'event':'emergency-recovery','reason':'supervisor_error','transaction':'PRIVATE'})+'\n')
        result=self.snapshot(before['cursor'])
        self.assertEqual(result['health_log'],{'status':'read','scope':'since-enable','health_refusal':'boot-mismatch','supervisor_error':True})
        self.assertNotIn('PRIVATE',json.dumps(result))
        empty=self.snapshot(result['cursor'])
        self.assertNotIn('health_refusal',empty['health_log'])

    def test_supervisor_decision_is_correlated_and_redacted(self):
        from cytv.diagnostic_context import root_diagnostics_summary
        incident = dict(event='emergency-recovery', reason='supervisor_error',
                        transaction='PRIVATE-transaction', pid=88, uptime=92)
        expected = dict(phase='active', enabled=True, shutdown=False,
                        home_present=True, failsafe_present=True, same_session=False)
        decision = dict(incident, event='bound-exit-decision', **expected, extra='PRIVATE')
        base = dict(status='read', scope='historical-tail', supervisor_error=True)
        for records, match in (
                ([incident, decision], dict(expected, reason='supervisor_error')),
                ([decision, incident], None),
                ([incident, dict(decision, transaction='other')], None),
                ([incident, dict(decision, reason='device_removed')], None),
                ([incident, dict(decision, phase='PRIVATE')], None),
                ([incident, dict(decision, shutdown=0)], None),
                ([incident, decision, dict(incident, transaction='new')], None),
                ([incident, decision, dict(decision, shutdown=True)], None),
                ([incident, dict(incident, reason='observer_exit'), decision], None),
        ):
            with self.subTest(records=records):
                self.log.write_text(''.join(json.dumps(row) + '\n' for row in records))
                snapshot = self.snapshot()
                report = dict(base, bound_exit_decision=match) if match is not None else base
                self.assertEqual(snapshot['health_log'], report)
                self.assertEqual(root_diagnostics_summary(snapshot)['health_log'], report)
                self.assertNotIn('PRIVATE', json.dumps(snapshot))

        self.log.write_text(json.dumps(incident) + '\n')
        cursor = self.snapshot()['cursor']
        with self.log.open('a') as log:
            log.write(json.dumps(decision) + '\n')
        self.assertNotIn('bound_exit_decision', self.snapshot(cursor)['health_log'])

        self.log.write_text('prior log entry\n')
        cursor = self.snapshot()['cursor']
        nullable = dict(expected, failsafe_present=None, same_session=None)
        with self.log.open('a') as log:
            log.write(json.dumps(incident) + '\n')
            log.write(json.dumps(dict(decision, **nullable)) + '\n')
        observed = self.snapshot(cursor)['health_log']
        self.assertEqual(observed, dict(base, scope='since-enable', bound_exit_decision=dict(nullable, reason="supervisor_error")))
        self.assertEqual(root_diagnostics_summary({'health_log':observed})['health_log'], observed)

        self.log.write_text(json.dumps(incident) + '\n'
                            + json.dumps(decision)[:-1] + ', "transaction":"PRIVATE-transaction"}\n')
        self.assertNotIn('bound_exit_decision', self.snapshot()['health_log'])

        for value in (dict(expected, phase='PRIVATE'), dict(expected, enabled=1)):
            unsafe = {'health_log':dict(base, bound_exit_decision=value)}
            self.assertNotIn('bound_exit_decision', root_diagnostics_summary(unsafe)['health_log'])
        sanitized = {'health_log':dict(base, bound_exit_decision=dict(expected, token='PRIVATE'))}
        self.assertEqual(root_diagnostics_summary(sanitized)['health_log']['bound_exit_decision'], expected)

    def test_profile_exit_reason_requires_latest_matching_recovery(self):
        from cytv.diagnostic_context import root_diagnostics_summary
        incident = dict(event='emergency-recovery', reason='escape', transaction='PRIVATE')
        fields = dict(phase='active', enabled=True, shutdown=False, home_present=True,
                      failsafe_present=False, same_session=True)
        decision = dict(incident, event='bound-exit-decision', **fields)

        def observe(*rows):
            self.log.write_text(''.join(json.dumps(row) + '\n' for row in rows))
            snapshot = self.snapshot()
            self.assertNotIn('PRIVATE', json.dumps(snapshot))
            exported = root_diagnostics_summary(snapshot)['health_log']
            self.assertEqual(exported, snapshot['health_log'])
            return exported.get('bound_exit_decision')

        for reason in ('escape', 'observer_exit', 'device_removed', 'input_lost',
                       'heartbeat_timeout', 'channel_error', 'bad_protocol'):
            with self.subTest(reason=reason):
                self.assertEqual(observe(dict(incident, reason=reason), dict(decision, reason=reason)),
                                 dict(fields, reason=reason))
        self.assertEqual(observe(dict(incident, reason='supervisor_error'),
                                 dict(decision, reason='supervisor_error'), incident, decision),
                         dict(fields, reason='escape'))
        for rows in ((decision,), (incident, dict(decision, reason='observer_exit')),
                     (incident, dict(decision, transaction='other')),
                     (incident, decision, dict(incident, transaction='new')),
                     (incident, decision, dict(decision, shutdown=True)),
                     (incident, decision, dict(decision, reason='input_lost')),
                     (dict(incident, reason='PRIVATE'), dict(decision, reason='PRIVATE'))):
            self.assertIsNone(observe(*rows))
        for reason in ('PRIVATE', [], None):
            log = dict(status='read', scope='historical-tail', supervisor_error=True,
                       bound_exit_decision=dict(fields, reason=reason))
            self.assertNotIn('bound_exit_decision', root_diagnostics_summary({'health_log':log})['health_log'])

    def test_rotation_and_truncation_never_attribute_history_to_new_attempt(self):
        before=self.snapshot()
        self.log.write_text('x\n')
        self.assertEqual(self.snapshot(before['cursor'])['health_log']['scope'],'historical-tail')
        self.log.rename(self.root/'emergency.previous.log')
        self.log.write_text('ValueError: Inactive or stale health context\n');self.log.chmod(0o600)
        self.assertNotEqual(self.log.stat().st_ino,before['cursor']['inode'])
        self.assertEqual(self.snapshot(before['cursor'])['health_log']['scope'],'historical-tail')

    def test_unsafe_symlink_and_hostile_reasons_are_not_exported(self):
        self.log.unlink();self.log.symlink_to(self.root/'release.json')
        self.assertEqual(self.snapshot()['health_log']['status'],'unsafe')
        self.log.unlink();self.log.write_text('{"event":"health-context-rejected","reason":{"password":"PRIVATE"}}\n');self.log.chmod(0o600)
        self.assertNotIn('PRIVATE',json.dumps(self.snapshot()))

    def test_snapshot_is_passive_even_when_retained_modules_would_execute(self):
        marker=self.root/'executed'
        (self.root/'deploy.py').write_text('open('+repr(str(marker))+',"w").write("BAD")')
        before={str(p):p.read_bytes() for p in self.root.iterdir() if p.is_file()}
        self.snapshot()
        self.assertFalse(marker.exists())
        self.assertEqual(before,{str(p):p.read_bytes() for p in self.root.iterdir() if p.is_file()})

    def test_large_log_append_still_binds_to_enable_window(self):
        self.log.write_text('x'*80000+'\n')
        before=self.snapshot()
        with self.log.open('a') as out:out.write('{"event":"health-context-rejected","reason":"boot-mismatch"}\n')
        result=self.snapshot(before['cursor'])
        self.assertEqual(result['health_log']['scope'],'since-enable')
        self.assertEqual(result['health_log']['health_refusal'],'boot-mismatch')

    def test_partial_baseline_cannot_turn_appended_suffix_into_an_event(self):
        self.log.write_text('not a complete record ')
        before=self.snapshot()
        with self.log.open('a') as out:
            out.write('{"event":"health-context-rejected","reason":"boot-mismatch"}\n')
            out.write('{"event":"emergency-recovery","reason":"supervisor_error"}\n')
        result=self.snapshot(before['cursor'])
        self.assertEqual(result['health_log'],{'status':'read','scope':'since-enable','supervisor_error':True})

    def test_same_size_rewrite_with_changed_metadata_is_historical(self):
        before=self.snapshot();info=self.log.stat();raw=self.log.read_bytes()
        self.log.write_bytes(raw)
        os.utime(self.log,ns=(info.st_atime_ns,info.st_mtime_ns+1000000000))
        self.assertEqual(self.snapshot(before['cursor'])['health_log']['scope'],'historical-tail')


    def test_resume_session_is_validated_without_exporting_it(self):
        boot = '12345678-1234-1234-1234-123456789abc'
        token = 'a' * 32
        directory = self.root/'c1-keyfilter'
        directory.mkdir(mode=0o700)
        kernel_boot = self.root/'boot-id'
        kernel_boot.write_text(boot + '\n')
        self.namespace['BOOT'] = kernel_boot
        config = f'CYTV-C1-KEYFILTER-1\ntoken {token}\nboot {boot}\ndev 1\nino 2\nsize 3\nmtime_ns 4\n'
        session = boot + ':session-' + 'b'*32
        intent = dict(schema=1, enabled=True, phase='active', token=token, boot=boot, session=session)
        for name, text in (('config', config), ('intent.json', json.dumps(intent)),
                           ('stopped', f'{token} normal_shutdown\n')):
            path = directory/name
            path.write_text(text)
            path.chmod(0o600)
        report = self.snapshot()
        self.assertEqual(report['compositor']['original_stop'], 'normal_shutdown')
        self.assertNotIn(session, json.dumps(report))
        (directory/'intent.json').write_text(json.dumps(dict(intent, phase='starting')))
        self.assertEqual(self.snapshot()['compositor'], {'status':'unsafe'})

    def compositor_fixture(self):
        boot = '12345678-1234-1234-1234-123456789abc'
        token = 'a' * 32
        kernel_boot = self.root / 'boot-id'
        kernel_boot.write_text(boot + '\n')
        self.namespace['BOOT'] = kernel_boot
        directory = self.root / 'c1-keyfilter'
        directory.mkdir(mode=0o700)

        def write(name, contents):
            path = directory / name
            path.write_text(contents)
            path.chmod(0o600)

        write('config', f'CYTV-C1-KEYFILTER-1\ntoken {token}\nboot {boot}\ndev 1\nino 2\nsize 3\nmtime_ns 4\n')
        write('intent.json', json.dumps(dict(schema=1, enabled=False, phase='disabled', token=token, boot=boot)))
        return boot, token, directory, write

    def test_failed_home_refreshes_matching_attempt_even_when_status_times_out(self):
        from unittest.mock import Mock, patch
        from cytv import diagnostics, operations, state
        boot, token, directory, write = self.compositor_fixture()
        profile = state.target('tv.local', 'root')
        store = state.Store(self.tmp.name)
        installer = operations.Installer(Mock(), store, profile, self.root, {}, lambda *_: None)
        installer.tv_info.update(home_backend_schema=3, root_diagnostics={'compositor':{'status':'stale'}})
        installer.outcome.values['home_button'] = 'not-working'
        write('outcome', f'{token} controller_lost\n')
        rows = [
            dict(event='input-observer-fault', transaction=token, reason='read_error', errno=19),
            dict(event='controller-exit', token=token, phase='native-status-timeout'),
            dict(event='input-observer-exit', transaction=token, reason='guardian_closed', errno=32),
            dict(event='controller-exit', token='b'*32, phase='filter-missing'),
            dict(event='input-observer-fault', transaction=token, reason='PRIVATE'),
        ]
        write('native.log', ''.join(json.dumps(row) + '\n' for row in rows))
        with patch.object(installer, 'root_action', side_effect=TimeoutError), \
                patch.object(self.module, 'collect', return_value=self.snapshot()):
            installer._verified_home_token = 'b'*32
            installer.observe_failed_root_home_button()
            self.assertEqual(installer.tv_info['root_diagnostics']['compositor'], {'status':'stale'})
            installer._verified_home_token = token
            installer.observe_failed_root_home_button()
        report = json.loads(diagnostics.create_report(store, 'install', profile, 'install-complete',
                            tv_info=installer.tv_info).read_text())
        self.assertEqual(report['tv']['root_diagnostics']['compositor'], {
            'status':'read', 'scope':'retained', 'original_stop':'controller_lost',
            'controller_exit_phase':'native-status-timeout', 'last_input_fault':'device-removed',
            'guardian_pipe_closed':True})
        for private in (token, boot, 'PRIVATE'):
            self.assertNotIn(private, json.dumps(report))

    def test_input_evidence_requires_same_attempt_and_allowlisted_values(self):
        from cytv.diagnostic_context import root_diagnostics_summary
        _, token, _, write = self.compositor_fixture()
        write('outcome', f'{token} input_lost\n')
        rows = [dict(event='controller-exit', token=token, phase='native-status-timeout'),
                dict(event='input-observer-exit', transaction='b'*32, reason='guardian_closed'),
                dict(event='input-observer-fault', transaction=token, reason='reconnect_failed')]
        write('native.log', ''.join(json.dumps(row) + '\n' for row in rows))
        observed = self.snapshot()['compositor']
        self.assertEqual(observed, {'status':'read', 'scope':'retained', 'original_stop':'input_lost',
                                    'last_input_fault':'reconnect_failed'})
        observed.update(controller_exit_phase='PRIVATE', last_input_fault='PRIVATE', guardian_pipe_closed=1)
        self.assertEqual(root_diagnostics_summary({'compositor':observed})['compositor'],
                         {'status':'read', 'scope':'retained', 'original_stop':'input_lost'})

    def test_boot_restore_origin_requires_matching_stop_and_private_event(self):
        from cytv.diagnostic_context import root_diagnostics_summary
        _, token, directory, write = self.compositor_fixture()
        event = {'event':'boot-restore-off', 'token':token}
        for stop, record, accepted in (
                ('boot_recovery', {}, False), ('explicit_off', event, True), ('escape', event, False),
                ('explicit_off', dict(event, token='b'*32), False),
                ('explicit_off', dict(event, extra='PRIVATE'), False)):
            write('stopped', f'{token} {stop}\n')
            write('native.log', json.dumps(record) + '\n')
            observed = self.snapshot()['compositor']
            expected = dict(status='read', scope='retained', original_stop=stop)
            if accepted:
                expected['restore_origin'] = 'boot'
            self.assertEqual(observed, expected)
            self.assertEqual(root_diagnostics_summary({'compositor':observed})['compositor'], expected)
        write('native.log', json.dumps(event) + '\n')
        (directory/'native.log').chmod(0o644)
        self.assertNotIn('restore_origin', self.snapshot()['compositor'])

    def test_home_failure_survives_activation_history_and_doctor_export(self):
        from cytv import diagnostics, state
        from cytv.errors import TVCommandError
        boot, token, directory, write = self.compositor_fixture()
        write('outcome', f'{token} home_failed\n')
        store = state.Store(self.tmp.name)
        profile = state.target('tv.local', 'root')
        store.begin(profile, 'install', stage='enable')
        for reason in ('launch-rejected', 'launch-invalid-reply', 'launch-timeout',
                       'launch-command-failed', 'interrupted', 'post-launch-unhealthy'):
            write('home-failure', f'{token} {boot} {reason}\n')
            observed = self.snapshot({'compositor':['b'*32, boot]})
            self.assertEqual(observed['compositor'], {
                'status':'read', 'scope':'since-enable', 'original_stop':'home_failed',
                'home_failure_reason':reason})
        diagnostics.create_report(store, 'install', profile, 'activate-root', TVCommandError(1),
                                  {'root_diagnostics':observed})
        (directory/'home-failure').unlink()
        report = json.loads(diagnostics.create_report(store, 'doctor', profile, 'doctor-complete',
                            tv_info={'root_diagnostics':self.snapshot()}).read_text())
        self.assertEqual(report['first_failure']['tv']['root_diagnostics']['compositor'], observed['compositor'])
        self.assertNotIn('home_failure_reason', report['tv']['root_diagnostics']['compositor'])
        for private in (token, boot, 'PRIVATE'):
            self.assertNotIn(private, json.dumps(report))

    def test_home_failure_requires_private_matching_record_and_known_reason(self):
        from cytv.diagnostic_context import root_diagnostics_summary
        boot, token, directory, write = self.compositor_fixture()
        write('stopped', f'{token} home_failed\n')
        expected = {'status':'read', 'scope':'retained', 'original_stop':'home_failed'}
        good = f'{token} {boot} launch-rejected\n'
        for raw in (good.replace(token, 'b'*32), good.replace(boot, boot[::-1]),
                    good.replace('launch-rejected', 'private'), good.rstrip(), good*2):
            write('home-failure', raw)
            self.assertEqual(self.snapshot()['compositor'], expected)
        write('home-failure', good)
        (directory/'home-failure').chmod(0o644)
        self.assertEqual(self.snapshot()['compositor'], expected)
        (directory/'home-failure').chmod(0o600)
        write('stopped', f'{token} explicit_off\n')
        self.assertNotIn('home_failure_reason', self.snapshot()['compositor'])
        for stop, reason in (('explicit_off', 'launch-rejected'), ('home_failed', {'secret':'PRIVATE'}),
                             ('home_failed', 'PRIVATE')):
            forged = dict(expected, original_stop=stop, home_failure_reason=reason)
            self.assertNotIn('home_failure_reason', root_diagnostics_summary({'compositor':forged})['compositor'])

    def test_retained_compositor_stop_and_guardian_reply(self):
        boot, token, directory, write = self.compositor_fixture()
        kernel_boot = self.namespace['BOOT']
        write('outcome', f'{token} broker_expired\n')
        reply = json.dumps(dict(returnValue=False, backend='c1-native-gate',
            routing='compositor-keyfilter-v1', state='stopped', mounted=False, healthy=False,
            stock_verified=True, stopped=True, token=token, guardian_pid=0,
            reason='ui_release_failed', profiles=None))
        write('native.log', reply + '\n')
        self.assertEqual(self.snapshot().get('compositor'), {
            'status':'read', 'scope':'retained', 'original_stop':'broker_expired',
            'guardian_release':'ui_release_failed'})
        from cytv.diagnostic_context import root_diagnostics_summary
        for phase, reason in (('waiting-for-ready', 'input_expired'), ('waiting-for-ping', 'ui_release_failed')):
            with self.subTest(phase=phase):
                write('outcome', f'{token} input_expired\n')
                before = self.snapshot()['cursor']
                record = dict(json.loads(reply), reason=reason, input_timeout_phase=phase,
                              returnValue=reason == 'input_expired')
                write('native.log', json.dumps(record) + '\n')
                snapshot = self.snapshot(before)
                expected = {'status':'read', 'scope':'retained', 'original_stop':'input_expired',
                            'input_timeout_phase':phase}
                if reason == 'ui_release_failed':
                    expected['guardian_release'] = reason
                self.assertEqual(snapshot['compositor'], expected)
                self.assertEqual(root_diagnostics_summary(snapshot)['compositor'], expected)
                self.assertNotIn(token, json.dumps(root_diagnostics_summary(snapshot)))
                for altered in (dict(record, token='b'*32), dict(record, input_timeout_phase='PRIVATE')):
                    write('native.log', json.dumps(altered) + '\n')
                    self.assertNotIn('input_timeout_phase', self.snapshot()['compositor'])
                unsafe = dict(snapshot, compositor=dict(snapshot['compositor'], input_timeout_phase='PRIVATE'))
                self.assertNotIn('input_timeout_phase', root_diagnostics_summary(unsafe)['compositor'])
        write('outcome', f'{token} input_expired\n')
        for phase in ('activation-deadline', 'waiting-for-ready', 'waiting-for-ping',
                      'waiting-for-controller', 'waiting-for-broker'):
            with self.subTest(activation_timeout_phase=phase):
                record = dict(json.loads(reply), activation_timeout_phase=phase)
                write('native.log', json.dumps(record) + '\n')
                snapshot = self.snapshot()
                expected = {'status':'read', 'scope':'retained', 'original_stop':'input_expired',
                            'guardian_release':'ui_release_failed', 'activation_timeout_phase':phase}
                self.assertEqual(snapshot['compositor'], expected)
                self.assertEqual(root_diagnostics_summary(snapshot)['compositor'], expected)
                self.assertNotIn(token, json.dumps(root_diagnostics_summary(snapshot)))
                for altered in (dict(record, token='b'*32), dict(record, activation_timeout_phase='PRIVATE')):
                    write('native.log', json.dumps(altered) + '\n')
                    self.assertNotIn('activation_timeout_phase', self.snapshot()['compositor'])
                unsafe = dict(snapshot, compositor=dict(snapshot['compositor'], activation_timeout_phase='PRIVATE'))
                self.assertNotIn('activation_timeout_phase', root_diagnostics_summary(unsafe)['compositor'])
        write('native.log', json.dumps(dict(json.loads(reply), activation_timeout_phase='waiting-for-broker')) + '\n')
        write('outcome', f'{token} broker_expired\n')
        self.assertNotIn('activation_timeout_phase', self.snapshot()['compositor'])
        write('outcome', f'{token} broker_expired\n')
        for invalid in (reply, reply[:-1] + ', "token":"' + token + '"}\n',
                        reply.replace('"guardian_pid": 0', '"guardian_pid": false') + '\n',
                        reply.replace(token, 'b' * 32) + '\n'):
            with self.subTest(invalid=invalid):
                write('native.log', invalid)
                self.assertEqual(self.snapshot()['compositor']['original_stop'], 'broker_expired')
                self.assertNotIn('guardian_release', self.snapshot()['compositor'])
        write('outcome', f'{token} controller_lost\n')
        timeout = {'event':'controller-configd-timeout', 'token':token}
        for rows in ((timeout, json.loads(reply)), (json.loads(reply), timeout)):
            with self.subTest(rows=rows):
                write('native.log', ''.join(json.dumps(row) + '\n' for row in rows))
                observed = self.snapshot()['compositor']
                expected = {'status':'read', 'scope':'retained', 'original_stop':'controller_lost',
                            'guardian_release':'ui_release_failed', 'controller_timeout_phase':'configd-read'}
                self.assertEqual(observed, expected)
                self.assertEqual(root_diagnostics_summary({'compositor':observed})['compositor'], expected)
        write('native.log', json.dumps(dict(timeout, token='b'*32)) + '\n')
        self.assertNotIn('controller_timeout_phase', self.snapshot()['compositor'])
        write('outcome', f'{token} broker_expired\n')
        write('native.log', json.dumps(timeout) + '\n')
        self.assertNotIn('controller_timeout_phase', self.snapshot()['compositor'])
        watch = {'event':'controller-watch-unacknowledged', 'token':token}
        write('native.log', json.dumps(watch) + '\n')
        self.assertNotIn('controller_startup', self.snapshot()['compositor'])
        (directory/'outcome').unlink()
        for stop in (None, 'explicit_off'):
            with self.subTest(stop=stop):
                if stop:
                    write('outcome', f'{token} {stop}\n')
                observed = self.snapshot()['compositor']
                expected = {'status':'read', 'scope':'retained', 'controller_startup':'watch-unacknowledged'}
                if stop:
                    expected['original_stop'] = stop
                self.assertEqual(observed, expected)
                self.assertEqual(root_diagnostics_summary({'compositor':observed})['compositor'], expected)
                self.assertNotIn(token, json.dumps(observed))
        for altered in (dict(watch, token='b'*32), dict(watch, extra='PRIVATE')):
            write('native.log', json.dumps(altered) + '\n')
            self.assertNotIn('controller_startup', self.snapshot()['compositor'])
        write('outcome', f'{token} broker_expired\n')
        previous = self.snapshot()['cursor']
        write('outcome', ('b'*32)+' broker_expired\n')
        self.assertEqual(self.snapshot()['compositor'], {'status':'stale'})
        write('outcome', f'{token} broker_expired\n')
        self.assertEqual(self.snapshot(previous)['compositor']['scope'], 'retained')

        read = self.namespace['read']
        def replace_intent(path, *args, **kwargs):
            result = read(path, *args, **kwargs)
            if path.name == 'outcome':
                name = directory/'intent.json'
                intent = name.read_text()
                name.unlink()
                write('intent.json', intent)
            return result
        self.namespace['read'] = replace_intent
        try:
            self.assertEqual(self.snapshot()['compositor'], {'status':'inconsistent'})
        finally:
            self.namespace['read'] = read

        for member in ('outcome', 'stopped'):
            with self.subTest(changed_stop=member):
                if member == 'stopped':
                    (directory / 'outcome').unlink()
                write(member, f'{token} broker_expired\n')
                changed = False
                def rewrite_stop(path, *args, **kwargs):
                    nonlocal changed
                    result = read(path, *args, **kwargs)
                    if path.name == member and not changed:
                        changed = True
                        write(member, f'{token} explicit_off\n')
                    return result
                self.namespace['read'] = rewrite_stop
                try:
                    self.assertEqual(self.snapshot()['compositor'], {'status':'inconsistent'})
                finally:
                    self.namespace['read'] = read
                    (directory / member).unlink()
                    write('outcome', f'{token} broker_expired\n')

        write('stopped', f'{token} explicit_off\n')
        self.assertEqual(self.snapshot()['compositor'], {'status':'inconsistent'})
        (directory / 'stopped').unlink()
        kernel_boot.write_text('b' + boot[1:] + '\n')
        self.assertEqual(self.snapshot()['compositor'], {'status':'stale'})
        (directory / 'intent.json').unlink()
        self.assertEqual(self.snapshot()['compositor'], {'status':'missing'})
