import errno
import json
import os
import shlex
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch
from cytv import diagnostics, state
from cytv.errors import TVCommandError, UserError


class HomeDiagnosticsTests(unittest.TestCase):
    @unittest.skipUnless(os.name == 'posix', 'requires POSIX file group ownership')
    def test_root_ssh_publishes_diagnostics_with_the_helper_state_group(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp).resolve() / 'helper-state'
            directory.mkdir()
            group = (5000 if os.getuid() == 0 else
                     next((gid for gid in os.getgroups() if gid != os.getegid()), os.getegid()))
            os.chown(directory, -1, group)
            control = directory / 'control.json'
            control.write_text('{}')
            control.chmod(0o640)
            os.chown(control, -1, os.getegid())
            requests = []
            permissions = []

            class Remote:
                def upload(self, path, data, mode):
                    raise AssertionError('Root SSH upload leaves the control record in the SSH group')

                def run(self, command, data=None, timeout=None):
                    if command == '/usr/bin/node':
                        script = data.replace(
                            b'/media/developer/apps/usr/palm/applications/com.local.nativehome/state',
                            str(directory).encode())
                        result = subprocess.check_output(['node'], input=script).decode()
                        requests.append(json.loads(control.read_text()))
                        current = control.stat()
                        permissions.append((current.st_gid, current.st_mode & 0o777))
                        return result
                    return '\n'.join(json.dumps(dict(event='home-diagnostic',
                        session=requests[0]['nonce'], trigger=trigger))
                        for trigger in ('started', 'expired'))

            report = diagnostics.collect_home_report(Remote(), state.Store(tmp),
                state.target('192.0.2.55', 'no-root', connection='root-ssh'), Mock())
            self.assertTrue(json.loads(report.read_text())['helper_diagnostics']['complete'])
            self.assertEqual(permissions, [(group, 0o660), (group, 0o660)])
            start, stop = requests
            self.assertEqual(start['cmd'], 'diagnostics-start')
            self.assertEqual(stop, {'cmd': 'diagnostics-stop', 'nonce': start['nonce']})

    def test_collects_one_allowlisted_report_and_stops_recording(self):
        class Remote:
            def __init__(self): self.commands = []
            def upload(self, path, data, mode):
                self.commands.append(json.loads(data))
            def run(self, command):
                session = self.commands[0]['nonce']
                return '\n'.join(json.dumps(x) for x in [
                    {'event':'launch','secret':'PAIRINGKEY'},
                    {'event':'home-diagnostic','session':'old','trigger':'home'},
                    {'event':'home-diagnostic','session':session,'trigger':'started','time':1},
                    {'event':'home-diagnostic','session':session,'trigger':'foreground','foreground':'com.webos.app.home','foregroundAgeMs':0,'secret':'PAIRINGKEY',
                     'openingKept':True,'watchedExit':False},
                    {'event':'home-diagnostic','session':session,'trigger':'startup-foreground','id':'youtube.leanback.v4','openingKept':True},
                    {'event':'home-diagnostic','session':session,'trigger':'ir-home-unconfirmed',
                     'acceptedLaunches':2,'presentationContextRequested':True,'surface':'lg-home',
                     'secret':'PAIRINGKEY'},
                    {'event':'home-diagnostic','session':session,'trigger':'ir-home-unconfirmed',
                     'acceptedLaunches':99,'presentationContextRequested':'PAIRINGKEY','surface':'PAIRINGKEY'},
                    {'event':'home-diagnostic','session':session,'trigger':'presentation-context',
                     'launchSequence':1,'contextState':'superseded','generation':'PAIRINGKEY'},
                    {'event':'home-diagnostic','session':session,'trigger':'presentation-context',
                     'launchSequence':2,'contextState':'PAIRINGKEY'},
                    {'event':'home-diagnostic','session':session,'trigger':'home-pause','pauseState':'refused','launchSequence':2},
                    {'event':'home-diagnostic','session':session,'trigger':'home-pause','pauseState':'PAIRINGKEY'},
                    {'event':'home-diagnostic','session':session,'trigger':'power','powerState':'Standby'},
                    {'event':'home-diagnostic','session':session,'trigger':'power','powerState':'Power Off'},
                    {'event':'home-diagnostic','session':session,'trigger':'power','powerState':'PAIRINGKEY'},
                    {'event':'home-diagnostic','session':session,'trigger':'overlay-handoff',
                     'launchSequence':2,'handoffState':'missing-generation','params':'PAIRINGKEY',
                     'foreground':'PAIRINGKEY','id':'PAIRINGKEY'},
                    {'event':'home-diagnostic','session':session,'trigger':'overlay-handoff',
                     'handoffState':'PAIRINGKEY','generation':'PAIRINGKEY'},
                    {'event':'home-diagnostic','session':session,'trigger':'overlay-handoff',
                     'handoffState':'missing-generation-card-changed','id':'PAIRINGKEY',
                     'foreground':'PAIRINGKEY','displayId':123,'generation':456,'appId':'PAIRINGKEY'},
                    {'event':'home-diagnostic','session':session,'trigger':'expired','time':2},
                ])
        with tempfile.TemporaryDirectory() as tmp:
            remote = Remote()
            from cytv.checks import CheckList
            checks = CheckList()
            checks.update('ssh', 'pass')
            def metadata(*args, **kwargs):
                self.assertEqual(remote.commands[-1]['cmd'], 'diagnostics-stop')
                return dict(returnValue=True, modelName='OLED55C1', firmwareVersion='03.10.11',
                            sdkVersion='6.0.0', serialNumber='PAIRINGKEY')
            remote.luna = metadata
            path = diagnostics.collect_home_report(remote, state.Store(tmp),
                state.target('192.0.2.55', 'no-root'), lambda text: None,
                tv_info={'frontend': 'desktop'}, checks=checks)
            value = json.loads(path.read_text())
            self.assertEqual(value['frontend'], 'desktop')
            self.assertEqual(value['checks']['ssh'], 'pass')
            self.assertEqual(value['tv']['modelName'], 'OLED55C1')
            self.assertEqual(value['tv']['firmwareVersion'], '03.10.11')
            self.assertTrue(value['helper_diagnostics']['complete'])
            self.assertEqual(value['helper_diagnostics']['home_button'], 'not-tested')
            records = value['helper_diagnostics']['records']
            self.assertEqual(len(records), 16)
            self.assertEqual(records[14]['handoffState'], 'missing-generation-card-changed')
            self.assertIs(records[1]['openingKept'], True)
            self.assertIs(records[1]['watchedExit'], False)
            self.assertNotIn('openingKept', records[2])
            self.assertFalse({'appId', 'foreground', 'id', 'displayId', 'generation'} & records[14].keys())
            self.assertEqual(records[12]['handoffState'], 'missing-generation')
            self.assertNotIn('handoffState', records[13])
            self.assertEqual([r.get('powerState') for r in records if r['trigger'] == 'power'],
                             ['Standby', 'Power Off', None])
            self.assertEqual(records[7]['pauseState'], 'refused')
            self.assertNotIn('pauseState', records[8])
            self.assertEqual(records[5]['launchSequence'], 1)
            self.assertEqual(records[5]['contextState'], 'superseded')
            self.assertNotIn('contextState', records[6])
            self.assertEqual(records[2]['id'], 'youtube.leanback.v4')
            self.assertEqual(records[3]['acceptedLaunches'], 2)
            self.assertIs(records[3]['presentationContextRequested'], True)
            self.assertEqual(records[3]['surface'], 'lg-home')
            for name in ('acceptedLaunches', 'presentationContextRequested', 'surface'):
                self.assertNotIn(name, records[4])
            self.assertEqual(len(list(path.parent.glob('*.json'))), 1)
            self.assertNotIn('PAIRINGKEY', path.read_text())
            self.assertEqual(remote.commands[-1]['cmd'], 'diagnostics-stop')

    def test_exports_window_types_and_time_from_extra_foreground_diagnostics(self):
        remote = Mock()
        windows = [
            {'appId': 'youtube.leanback.v4', 'windowType': '_WEBOS_WINDOW_TYPE_CARD'},
            {'appId': 'com.webos.app.fullhome', 'windowType': '_WEBOS_WINDOW_TYPE_HOME'},
        ]

        def read_log(_command):
            session = json.loads(remote.upload.call_args.args[1])['nonce']
            events = [
                {'trigger': 'started', 'time': 85000},
                {'trigger': 'foreground-windows', 'time': 85012, 'windows': [
                    dict(windows[0], windowId='private-window'),
                    dict(windows[1], processId='private-process'),
                    {'appId': 'invalid app ID', 'windowType': '_WEBOS_WINDOW_TYPE_HOME'},
                ]},
                {'trigger': 'foreground-windows', 'time': 85030, 'windows': []},
                {'trigger': 'home-window', 'windowState': 'overlay', 'launchSequence': 2},
                {'trigger': 'home-window', 'windowState': 'private-window'},
                {'trigger': 'presentation-outcome', 'outcome': 'timeout', 'trace': 'private-token'},
                {'trigger': 'presentation-outcome', 'outcome': 'private-outcome'},
                {'trigger': 'presentation-dismissed'},
                {'trigger': 'presentation-progress', 'launchSequence': 2, 'trace': 'private-trace',
                 'launchEntry': 'relaunch', 'windowStage': 'received', 'rendererReady': False,
                 'contextTimeouts': 0, 'cancelledBy': 'hidden'},
                {'trigger': 'presentation-progress', 'windowStage': 'context', 'launchEntry': 'initial',
                 'rendererReady': True, 'contextTimeouts': 2, 'cancelledBy': None},
                {'trigger': 'presentation-progress', 'windowStage': 'unobserved'},
                {'trigger': 'presentation-progress', 'windowStage': 'private-stage', 'launchEntry': 'private-entry',
                 'rendererReady': 1, 'contextTimeouts': True, 'cancelledBy': 'private-cause'},
                {'trigger': 'presentation-outcome', 'outcome': 'blur', 'host': 'card', 'entry': 'initial',
                 'elapsedMs': 25400, 'readyMs': 21000, 'focused': False, 'visible': True, 'trace': 'private-token'},
                {'trigger': 'presentation-outcome', 'outcome': 'frame', 'host': 'private-host', 'entry': 'private-entry',
                 'elapsedMs': -1, 'readyMs': True, 'visible': 'private-value'},
                {'trigger': 'expired', 'time': 145000},
            ]
            return '\n'.join(json.dumps(dict(event='home-diagnostic', session=session, **event))
                             for event in events)

        remote.run.side_effect = read_log
        with tempfile.TemporaryDirectory() as tmp:
            path = diagnostics.collect_home_report(remote, state.Store(tmp),
                state.target('192.0.2.55', 'no-root'), Mock())
            records = json.loads(path.read_text())['helper_diagnostics']['records']
            self.assertEqual(
                [(record['time'], record['windows']) for record in records
                 if record['trigger'] == 'foreground-windows'],
                [(85012, windows), (85030, [])])
            self.assertEqual(records[3]['windowState'], 'overlay')
            self.assertEqual(records[3]['launchSequence'], 2)
            self.assertNotIn('windowState', records[4])
            self.assertEqual(records[5]['outcome'], 'timeout')
            self.assertNotIn('outcome', records[6])
            self.assertEqual(records[7]['trigger'], 'presentation-dismissed')
            self.assertEqual(records[8]['launchEntry'], 'relaunch')
            self.assertEqual(records[8]['cancelledBy'], 'hidden')
            self.assertIs(records[8]['rendererReady'], False)
            self.assertEqual(records[9]['contextTimeouts'], 2)
            self.assertEqual(records[10]['windowStage'], 'unobserved')
            self.assertFalse(any(key in records[11] for key in
                ('windowStage', 'launchEntry', 'rendererReady', 'contextTimeouts', 'cancelledBy')))
            for key, value in dict(outcome='blur', host='card', entry='initial', elapsedMs=25400,
                                   readyMs=21000, focused=False, visible=True).items():
                self.assertEqual(records[12][key], value)
                if key != 'outcome':
                    self.assertNotIn(key, records[13])
            self.assertNotIn('private-', path.read_text())

    def test_diagnostic_requires_explicit_physical_observation(self):
        from cytv.terminal import Console

        for answer, destination, result in (
                (None, None, 'not-tested'), ('4', None, 'not-tested'),
                ('2', 'lg-home', 'not-working'), ('3', 'no-visible-response', 'not-working'),
                ('1', 'cytv-home', 'confirmed-by-user')):
            with self.subTest(answer=answer), tempfile.TemporaryDirectory() as tmp, patch('time.sleep'):
                remote, output = Mock(), []

                def read_log(command):
                    session = json.loads(remote.upload.call_args.args[1])['nonce']
                    # Foreground and home events alone cannot identify the input source.
                    events = [{'trigger': 'started', 'foreground': 'com.webos.app.mediadiscovery'}]
                    if remote.run.call_count > 1:
                        events += [{'trigger': 'home'}, {'trigger': 'foreground', 'foreground': 'com.gathin.tvhome'},
                                   {'trigger': 'expired'}]
                    return '\n'.join(json.dumps(dict(event='home-diagnostic', session=session, **event))
                                     for event in events)

                remote.run.side_effect = read_log
                ask = None if answer is None else Mock(return_value=answer)
                path = diagnostics.collect_home_report(remote, state.Store(tmp),
                    state.target('192.0.2.55', 'no-root'), Console(output.append), ask=ask)
                report = json.loads(path.read_text())['helper_diagnostics']
                self.assertEqual(report['home_button'], result)
                self.assertEqual(report.get('home_destination'), destination)
                text = ' '.join(' '.join(output).split())
                self.assertEqual(text.count('physical TV remote'), 1)
                self.assertIn('Clean Your TV Home should open.', text)
                if ask is not None:
                    ask.assert_called_once()
                self.assertEqual([json.loads(call.args[1])['cmd'] for call in remote.upload.call_args_list],
                                 ['diagnostics-start', 'diagnostics-stop'])

    def test_scenarios_record_owner_answers_and_existing_session_evidence(self):
        from cytv import cli
        cases = (
            ('live-tv', ['2'], 'home_destination', 'lg-home'),
            ('back-exit', ['3'], 'screen_after_back', 'live-tv'),
            ('after-standby', ['1'], 'home_destination', 'cytv-home'),
            ('background-audio', ['1', '1'], 'full_screen_audio', 'continued'),
            ('background-audio', ['4', ''], 'full_screen_audio', 'unknown'),
        )
        for scenario, answers, field, expected in cases:
            with self.subTest(scenario=scenario, expected=expected), tempfile.TemporaryDirectory() as tmp, patch('time.sleep'):
                remote, output = Mock(), []
                answers = iter(answers)
                initial, final = 'com.webos.app.livetv', 'com.gathin.tvhome'

                def read_log(_command):
                    session = json.loads(remote.upload.call_args_list[0].args[1])['nonce']
                    events = [dict(trigger='started', foreground=initial)]
                    if remote.run.call_count > 1:
                        events += [dict(trigger='launch-request', id=final), dict(trigger='expired', foreground=final)]
                    return '\n'.join(json.dumps(dict(event='home-diagnostic', session=session,
                                                    raw='PRIVATE', **event)) for event in events)

                remote.run.side_effect = read_log
                code = cli.main(['home-diagnostics', '--home-scenario', scenario, '--edition', 'no-root',
                                 '--host', '192.0.2.55', '--data-dir', tmp, '--language', 'en'],
                                ask=lambda prompt: 'y' if 'Ready to record?' in prompt else next(answers),
                                write=output.append, connect=lambda *args: remote)
                self.assertEqual(code, 0)
                path, = (Path(tmp) / 'reports').glob('*.json')
                raw = path.read_text()
                report = json.loads(raw)['helper_diagnostics']
                self.assertEqual(report['scenario'], scenario)
                self.assertEqual(report[field], expected)
                self.assertEqual(report['initial_cached_foreground'], initial)
                self.assertEqual(report['last_cached_foreground'], final)
                self.assertEqual(report['records'][1]['id'], final)
                draft = diagnostics.issue_draft(json.loads(raw))
                self.assertIn(scenario, draft['body'])
                self.assertIn(expected, draft['body'])
                self.assertIn('launch-request=1', draft['body'])
                self.assertNotIn(initial, str(draft))
                self.assertNotIn(final, str(draft))
                self.assertNotIn('PRIVATE', raw)
                self.assertNotIn('192.0.2.55', raw)
                self.assertEqual([json.loads(call.args[1])['cmd'] for call in remote.upload.call_args_list],
                                 ['diagnostics-start', 'diagnostics-stop'])
                if scenario == 'back-exit':
                    self.assertEqual(report['home_button'], 'not-tested')
                    self.assertNotIn('home_destination', report)
                    self.assertNotIn('Briefly press Home once', ' '.join(output))

    def test_issue_draft_keeps_partial_capture_distinct_and_filters_untrusted_values(self):
        capture = dict(scenario='back-exit', complete=False, screen_after_back='PRIVATE',
                       records=[{'trigger': 'home'}, {'trigger': 'PRIVATE'}, None, {'trigger': []}])
        report = dict(action='home-diagnostics', edition='no-root', helper_diagnostics=capture)
        body = diagnostics.issue_draft(report)['body']
        self.assertIn('incomplete', body)
        self.assertIn('home=1', body)
        self.assertNotIn('PRIVATE', body)
        for key, value in (('action', 'install'), ('edition', 'root'), ('helper_diagnostics', {'scenario': []})):
            self.assertNotIn('Helper scenario', diagnostics.issue_draft(dict(report, **{key: value}))['body'])

    def test_skipped_back_and_audio_observations_are_unknown(self):
        from cytv import home_scenarios
        for scenario, key in [('back-exit', 'screen_after_back'), ('background-audio', 'full_screen_audio')]:
            observations = home_scenarios.observed(None, Mock(), scenario)
            self.assertEqual(observations, {'home_button': 'not-tested', key: 'unknown'})

    def test_desktop_and_android_offer_the_same_scenario_before_capture(self):
        import sys
        from cytv import cli, home_scenarios
        from cytv.desktop import DesktopConsole, Prompt
        bridge_dir = Path(__file__).resolve().parents[2] / 'android/app/src/main/python'
        with patch.object(sys, 'path', [str(bridge_dir), *sys.path]):
            from android_bridge import AndroidConsole, Callbacks
        for frontend in ['desktop', 'android']:
            with self.subTest(frontend=frontend), tempfile.TemporaryDirectory() as tmp:
                native = Mock()
                write = DesktopConsole(Mock()) if frontend == 'desktop' else AndroidConsole(Callbacks(native))
                choices = []
                def answer(prompt):
                    if 'Diagnostic scenario' in prompt:
                        if frontend == 'desktop':
                            item = Prompt(prompt, write.options)
                            self.assertEqual(item.default, '1')
                            choices.extend(label for _, label, _ in item.options)
                            write.options.clear()
                        else:
                            native.request.return_value = '3'
                            response = write.callbacks.ask(prompt)
                            event = json.loads(native.request.call_args.args[0])
                            self.assertEqual(event['defaultChoice'], '1')
                            choices.extend(option['label'] for option in event['options'])
                            return response
                        return '3'
                    return 'y'
                with patch('cytv.diagnostics.collect_home_report', return_value=Path(tmp)/'report.json') as collect:
                    code = cli.main(['home-diagnostics', '--edition', 'no-root', '--host', '192.0.2.55',
                                     '--data-dir', tmp, '--language', 'en'], write=write, ask=answer,
                                    connect=lambda *args: Mock())
                self.assertEqual(code, 0)
                self.assertEqual(choices, [scenario.label for scenario in home_scenarios.SCENARIOS.values()])
                self.assertEqual(collect.call_args.kwargs['scenario'], 'back-exit')

    def test_report_686_replay_keeps_waiting_for_restarted_helper(self):
        # The six observed events end at 4.268 s, then SSH reads stale logs.
        prefix = [
            ('started', 0), ('sample', 1379), ('monitor-reset', 2390),
            ('monitor', 2439), ('sample', 2855), ('sample', 4268),
        ]
        clock = [0]
        remote = Mock()
        def read_log(command):
            request = json.loads(remote.upload.call_args_list[0].args[1])
            events = [dict(event='home-diagnostic', session=request['nonce'],
                           trigger=trigger, time=offset)
                      for trigger, offset in prefix]
            if clock[0] >= 85:
                events.extend([
                    dict(event='home-diagnostic', session=request['nonce'],
                         trigger='resumed', time=85000, controllerPid=22),
                    dict(event='home-diagnostic', session=request['nonce'],
                         trigger='launch-request', time=85001, id='com.gathin.tvhome'),
                    dict(event='home-diagnostic', session=request['nonce'],
                         trigger='foreground', time=86000, foreground='youtube.leanback.v4'),
                ])
            if clock[0] >= 146:
                events.append(dict(event='home-diagnostic', session=request['nonce'],
                                   trigger='expired', time=146000))
            return '\n'.join(map(json.dumps, events))
        remote.run.side_effect = read_log
        with tempfile.TemporaryDirectory() as tmp, patch('time.monotonic', side_effect=lambda: clock[0]), \
                patch('time.sleep', side_effect=lambda seconds: clock.__setitem__(0, clock[0] + seconds)):
            path = diagnostics.collect_home_report(remote, state.Store(tmp),
                state.target('192.0.2.55', 'no-root'), Mock())
            capture = json.loads(path.read_text())['helper_diagnostics']
        self.assertTrue(capture['complete'])
        self.assertEqual(len(capture['records']), 10)
        self.assertEqual(capture['records'][6]['trigger'], 'resumed')
        self.assertEqual(capture['records'][8]['foreground'], 'youtube.leanback.v4')
        self.assertEqual(len(remote.upload.call_args_list), 2)
        self.assertLessEqual(clock[0], 190)

    def test_disconnect_before_monitor_reset_waits_for_late_helper_restart(self):
        clock = [0]
        before, after = Mock(), Mock()
        def event(trigger, **fields):
            request = json.loads(before.upload.call_args_list[0].args[1])
            return json.dumps(dict(event='home-diagnostic', session=request['nonce'],
                                   trigger=trigger, **fields))
        def read_before(command):
            if before.run.call_count == 1:
                return event('started', time=1)
            raise ConnectionResetError()
        before.run.side_effect = read_before
        after.run.return_value = ''
        after.run.side_effect = lambda command: '\n'.join([
            event('resumed', time=85000, controllerPid=22),
            event('foreground', time=86000, foreground='youtube.leanback.v4'),
            event('expired', time=146000)])
        def reconnect():
            if clock[0] < 85:
                raise ConnectionRefusedError()
            return after
        with tempfile.TemporaryDirectory() as tmp, patch('time.monotonic', side_effect=lambda: clock[0]), \
                patch('time.sleep', side_effect=lambda seconds: clock.__setitem__(0, clock[0] + seconds)):
            path = diagnostics.collect_home_report(before, state.Store(tmp),
                state.target('192.0.2.55', 'no-root'), Mock(), reconnect=reconnect)
            capture = json.loads(path.read_text())['helper_diagnostics']
        self.assertTrue(capture['complete'])
        self.assertGreater(clock[0], 70)
        self.assertGreater(capture['connection']['reconnect_attempts'], 1)
        self.assertEqual(capture['records'][1]['trigger'], 'resumed')
        self.assertEqual(json.loads(before.upload.call_args.args[1])['durationMs'], 180000)
        self.assertEqual(json.loads(after.upload.call_args.args[1])['cmd'], 'diagnostics-stop')

    def test_cli_recovers_the_same_recording_after_standby_disconnect(self):
        from paramiko import SSHException
        from cytv import cli

        before = Mock()
        after = Mock()
        clock = [0]

        def line(trigger, **fields):
            request = json.loads(before.upload.call_args_list[0].args[1])
            return json.dumps(dict(event='home-diagnostic', session=request['nonce'],
                                   trigger=trigger, **fields))

        def first_read(command):
            if before.run.call_count == 1:
                return line('started', time=1)
            raise SSHException('session closed during standby')

        before.run.side_effect = first_read
        def read_after_wake(command):
            events = [line('started', time=1)]
            if clock[0] >= 12:
                events.append(line('foreground', time=12000, foreground='com.gathin.tvhome'))
            if clock[0] >= 13:
                events.append(line('foreground', time=13000, foreground='youtube.leanback.v4'))
            if clock[0] >= 23:
                events.append(line('launch-request', time=23000, id='com.gathin.tvhome', private='PRIVATE'))
            if clock[0] >= 60:
                events.append(line('expired', time=60001))
            return '\n'.join(events)

        after.run.side_effect = read_after_wake
        def tv_still_asleep():
            clock[0] += 12
            raise OSError(errno.ENETUNREACH, 'network unreachable during standby')

        def connect_to_tv(*args, **kwargs):
            if connect.call_count == 1:
                return before
            if connect.call_count == 2:
                tv_still_asleep()
            return after

        connect = Mock(side_effect=connect_to_tv)
        with tempfile.TemporaryDirectory() as tmp, patch('time.monotonic', side_effect=lambda: clock[0]), \
                patch('cytv.diagnostics.time.sleep', side_effect=lambda seconds: clock.__setitem__(0, clock[0] + seconds)):
            code = cli.main(['home-diagnostics', '--host', '192.0.2.55', '--edition', 'no-root',
                             '--data-dir', tmp, '--language', 'en'],
                            ask=lambda prompt: '' if 'Home button result' in prompt else 'y',
                            write=lambda _: None, connect=connect)
            self.assertEqual(code, 0)
            path, = (Path(tmp) / 'reports').glob('diagnostic-*.json')
            raw = path.read_text()
            capture = json.loads(raw)['helper_diagnostics']
            self.assertTrue(capture['complete'])
            self.assertEqual(capture['home_button'], 'not-tested')
            self.assertEqual([record['trigger'] for record in capture['records']],
                             ['started', 'foreground', 'foreground', 'launch-request', 'expired'])
            self.assertEqual(capture['records'][2]['foreground'], 'youtube.leanback.v4')
            self.assertNotIn('PRIVATE', raw)
        self.assertEqual(connect.call_count, 3)
        for attempt in connect.call_args_list[1:]:
            self.assertEqual(attempt.kwargs, {'persist': False})
            self.assertFalse(attempt.args[3]('untrusted-key', False))
        before.close.assert_called_once()
        after.close.assert_called_once()
        before.upload.assert_called_once()
        after.upload.assert_called_once()
        start = json.loads(before.upload.call_args.args[1])
        stop = json.loads(after.upload.call_args.args[1])
        self.assertEqual(start['cmd'], 'diagnostics-start')
        self.assertEqual(stop, {'cmd': 'diagnostics-stop', 'nonce': start['nonce']})

    @unittest.skipUnless(os.name == 'posix', 'Requires a POSIX shell for the TV command')
    def test_reads_rotated_wake_events_in_order(self):
        remote = Mock()
        with tempfile.TemporaryDirectory() as tmp:
            def read_log(command):
                log = Path(tmp) / 'controller.log'
                start = json.loads(remote.upload.call_args.args[1])
                def event(trigger):
                    return json.dumps(dict(event='home-diagnostic', session=start['nonce'],
                                           trigger=trigger)) + '\n'
                log.with_suffix('.log.previous').write_text(event('started') + event('foreground'))
                log.write_text(event('foreground') + event('launch-request') + event('expired'))
                return subprocess.check_output(command.replace(
                    '/media/developer/apps/usr/palm/applications/com.local.nativehome/state', tmp),
                    shell=True, text=True)

            remote.run.side_effect = read_log
            path = diagnostics.collect_home_report(remote, state.Store(tmp),
                state.target('192.0.2.55', 'no-root'), Mock())
            capture = json.loads(path.read_text())['helper_diagnostics']
        self.assertTrue(capture['complete'])
        self.assertEqual([record['trigger'] for record in capture['records']],
                         ['started', 'foreground', 'launch-request', 'expired'])

    def test_only_bounded_relay_outcomes_reach_the_recording(self):
        remote = Mock()

        def read(command):
            session = json.loads(remote.upload.call_args.args[1])['nonce']
            return '\n'.join(json.dumps(dict(event='home-diagnostic', session=session, **event)) for event in (
                dict(trigger='started'),
                dict(trigger='relay-exit', relayCode=27, retry=False, release='sync-dropped'),
                dict(trigger='relay-exit', relayCode=20, retry=True, release='triple-home'),
                dict(trigger='relay-exit', relayCode=True, retry='PRIVATE', release='PRIVATE'),
                dict(trigger='expired')))

        remote.run.side_effect = read
        with tempfile.TemporaryDirectory() as tmp:
            path = diagnostics.collect_home_report(remote, state.Store(tmp),
                state.target('192.0.2.55', 'no-root'), Mock())
            capture = json.loads(path.read_text())['helper_diagnostics']
        exits = [r for r in capture['records'] if r['trigger'] == 'relay-exit']
        self.assertEqual(len(exits), 3)
        self.assertEqual(exits[0]['release'], 'sync-dropped')
        self.assertIs(exits[0]['retry'], False)
        self.assertEqual(exits[1]['relayCode'], 20)
        self.assertIs(exits[1]['retry'], True)
        self.assertNotIn('release', exits[1])
        self.assertNotIn('relayCode', exits[2])
        self.assertNotIn('PRIVATE', str(capture))

    def test_lost_helper_after_live_tv_reports_final_readback_without_claiming_session_exit(self):
        for result in (dict(state='failed', controller_running=False, relay_exit_code=24, secret='PRIVATE'),
                       OSError('PRIVATE')):
            remote = Mock()

            def read(command, timeout=None):
                if timeout is not None:
                    if isinstance(result, Exception):
                        raise result
                    return json.dumps(result)
                session = json.loads(remote.upload.call_args.args[1])['nonce']
                return '\n'.join(json.dumps(dict(event='home-diagnostic', session=session, trigger=trigger))
                                 for trigger in ('started', 'home'))

            remote.run.side_effect = read
            with tempfile.TemporaryDirectory() as tmp, patch('time.sleep'), \
                    patch('time.monotonic', side_effect=[0, 0, 191, 191]):
                path = diagnostics.collect_home_report(remote, state.Store(tmp),
                    state.target('192.0.2.55', 'no-root'), Mock(), scenario='live-tv')
                report = json.loads(path.read_text())['helper_diagnostics']
            self.assertFalse(report['complete'])
            self.assertEqual(report['after_recording'], {'state': 'unavailable'} if isinstance(result, Exception)
                             else {'state': 'failed', 'controller_running': False, 'relay_exit_code': 24})
            self.assertNotIn('PRIVATE', str(report))
            self.assertEqual([r['trigger'] for r in report['records']], ['started', 'home'])

    def test_saves_partial_recording_when_tv_does_not_reconnect_in_time(self):
        remote = Mock()

        def read_log(command):
            if remote.run.call_count > 1:
                raise TVCommandError(-1)
            request = json.loads(remote.upload.call_args.args[1])
            return json.dumps(dict(event='home-diagnostic', session=request['nonce'], trigger='started'))

        remote.run.side_effect = read_log
        reconnect = Mock(side_effect=ConnectionRefusedError)
        write = Mock()
        with tempfile.TemporaryDirectory() as tmp, patch('time.sleep'), \
                patch('time.monotonic', side_effect=[0, 0, 2, 4, 190, 190]):
            path = diagnostics.collect_home_report(remote, state.Store(tmp),
                state.target('192.0.2.55', 'no-root'), write, reconnect=reconnect)
            report = json.loads(path.read_text())['helper_diagnostics']
        self.assertFalse(report['complete'])
        self.assertEqual(report['failure_stage'], 'log-read')
        self.assertEqual([record['trigger'] for record in report['records']], ['started'])
        reconnect.assert_called_once()
        remote.upload.assert_called_once()
        self.assertIn('incomplete', write.call_args.args[0])

    def test_does_not_retry_when_reconnect_rejects_host_identity(self):
        remote = Mock()
        remote.run.side_effect = ConnectionResetError()
        reconnect = Mock(side_effect=UserError('Host key was not verified.',
                                              reason_code='ssh-identity-unverified'))
        with tempfile.TemporaryDirectory() as tmp, patch('time.sleep'):
            with self.assertRaisesRegex(UserError, 'Host key was not verified') as failure:
                diagnostics.collect_home_report(remote, state.Store(tmp),
                    state.target('192.0.2.55', 'no-root'), Mock(), reconnect=reconnect)
        self.assertEqual(failure.exception.home_diagnostic_stage, 'log-read')
        reconnect.assert_called_once()
        remote.upload.assert_called_once()

    def test_unsupported_helper_stops_and_explains_without_waiting_a_minute(self):
        class Remote:
            def __init__(self): self.commands=[]
            def upload(self,path,data,mode): self.commands.append(json.loads(data))
            def run(self,command): return '{}'
        with tempfile.TemporaryDirectory() as tmp, patch('time.sleep'), patch('time.monotonic', side_effect=[0,0,1,6]):
            remote=Remote()
            store = state.Store(tmp)
            profile = state.target('192.0.2.55', 'no-root')
            with self.assertRaisesRegex(UserError,'Helper') as failure:
                diagnostics.collect_home_report(remote, store, profile, lambda text: None)
            self.assertEqual(remote.commands[-1]['cmd'],'diagnostics-stop')
            path = diagnostics.create_report(store, 'home-diagnostics', profile, 'home-diagnostics', failure.exception)
            self.assertEqual(json.loads(path.read_text()).get('helper_diagnostics'),
                             {'failure_stage': 'start-unacknowledged', 'scenario': 'usual-home',
                              'startup': {'state': 'unavailable'}})

    @unittest.skipUnless(shutil.which('node'), 'requires Node')
    def test_unacknowledged_recording_reports_only_saved_release_category_and_age(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp) / 'state'
            directory.mkdir()
            log = directory / 'controller.log'
            start = dict(event='start', startupSchema=1, pid=1234, generation='PRIVATE')
            failed = dict(state='failed', controller_running=False, relay_exit_code=27)
            remote = Mock()

            def run(command, timeout=None):
                if timeout is None:
                    return ''
                _, flag, program, generation = shlex.split(command)
                program = program.replace("'/media/developer/apps/usr/palm/applications/com.local.nativehome'",
                                          json.dumps(Path(tmp).as_posix()))
                return subprocess.check_output(['node', flag, 'Date.now=function(){return 200000000};' + program,
                                                generation], text=True)

            remote.run.side_effect = run
            store = state.Store(tmp)
            profile = state.target('192.0.2.55', 'no-root')

            def capture(*events):
                log.write_text(''.join(json.dumps(item) + '\n' for item in (start, *events)))
                with patch('time.sleep'), patch('time.monotonic', side_effect=[0, 0, 1, 6]):
                    with self.assertRaises(UserError) as failure:
                        diagnostics.collect_home_report(remote, store, profile, Mock())
                self.assertEqual(json.loads(remote.upload.call_args.args[1])['cmd'], 'diagnostics-stop')
                path = diagnostics.create_report(store, 'home-diagnostics', profile, 'home-diagnostics', failure.exception)
                result = json.loads(path.read_text())['helper_diagnostics']
                self.assertEqual(result['failure_stage'], 'start-unacknowledged')
                return result['startup']

            exit_record = dict(event='worker-exit', code=27)
            for tag in ('triple-home', 'sync-dropped'):
                saved = dict(exit_record, release=tag, time=199940000)
                self.assertEqual(capture(saved), dict(failed, relay_release=tag, relay_exit_age_seconds=60))
            self.assertEqual(capture(exit_record), failed)
            for timestamp in (None, -1, 0, True, 'PRIVATE', 200000001):
                self.assertEqual(capture(dict(saved, time=timestamp)), dict(failed, relay_release=tag))
            for newer in (dict(event='worker-ready'), dict(event='worker', message='INPUT_WAIT'),
                          dict(event='worker', message='EXIT 17')):
                self.assertEqual(capture(saved, newer), dict(state='stopped', controller_running=False))
            self.assertEqual(capture(dict(exit_record, time=199999500)), dict(failed, relay_exit_age_seconds=0))
            self.assertEqual(capture(saved, start), dict(state='stopped', controller_running=False))
            self.assertEqual(capture(dict(saved, code=17)), dict(failed, relay_exit_code=17))
            self.assertEqual(capture(dict(exit_record, release='PRIVATE', time=200000001)), failed)
            self.assertEqual(capture(dict(exit_record, time=1)), dict(failed, relay_exit_age_seconds=86400))
            self.assertEqual(capture(saved, {'event': 'worker-start'}, exit_record), failed)
            self.assertEqual(capture(saved, {'event': 'worker-exit', 'code': None}),
                             dict(state='failed', controller_running=False))
            remote.run.side_effect = lambda command, **kw: 'unreadable' if kw else ''
            self.assertEqual(capture(saved), {'state': 'unavailable'})

    def test_cli_exports_failed_control_upload_separately_from_log_read_failure(self):
        from cytv import cli
        for failed_upload, probe, expected in (
            (True, 'unavailable', {'failure_stage': 'start-upload', 'state_directory': 'unavailable'}),
            (True, 'access-denied', {'failure_stage': 'start-upload', 'state_directory': 'access-denied'}),
            (True, 'access-available', {'failure_stage': 'start-upload', 'state_directory': 'access-available'}),
            (True, 'PRIVATE-REMOTE-OUTPUT', {'failure_stage': 'start-upload', 'state_directory': 'unknown'}),
            (True, OSError('PRIVATE-REMOTE-OUTPUT'), {'failure_stage': 'start-upload', 'state_directory': 'unknown'}),
            (False, None, {'failure_stage': 'log-read'}),
        ):
            with self.subTest(probe=probe), tempfile.TemporaryDirectory() as tmp:
                remote = Mock()
                remote.run.side_effect = [probe if failed_upload else TVCommandError(1)]
                if failed_upload:
                    remote.upload.side_effect = [TVCommandError(1), TVCommandError(2)]
                code = cli.main(['home-diagnostics', '--host', '192.0.2.55', '--edition', 'no-root',
                                 '--data-dir', tmp, '--language', 'en'],
                                ask=lambda _: 'y', write=lambda _: None, connect=lambda *args: remote)
                self.assertEqual(code, 2)
                path, = (Path(tmp) / 'reports').glob('diagnostic-*.json')
                raw = path.read_text()
                report = json.loads(raw)
                self.assertEqual(report.get('helper_diagnostics'), dict(expected, scenario='usual-home'))
                self.assertEqual(report['ssh_command'], {'exit_status': 1})
                self.assertIsNone(report['pending'])
                self.assertNotIn('PRIVATE-REMOTE-OUTPUT', raw)
                self.assertNotIn('192.0.2.55', raw)
                self.assertEqual([json.loads(call.args[1])['cmd'] for call in remote.upload.call_args_list],
                                 ['diagnostics-start', 'diagnostics-stop'])
                self.assertEqual(remote.run.call_count, 1)

    def test_cli_action_saves_report_without_installing(self):
        from cytv import cli
        from unittest.mock import MagicMock
        with tempfile.TemporaryDirectory() as tmp, patch('cytv.cli.Installer') as installer, patch('cytv.diagnostics.collect_home_report') as collect:
            collect.return_value = __import__('pathlib').Path(tmp) / 'diagnostic-123456abcdef.json'
            code = cli.main(['home-diagnostics', '--host', '192.0.2.55', '--edition', 'no-root', '--data-dir', tmp, '--language', 'en'],
                            ask=lambda _: 'y', write=lambda _: None, connect=lambda *args: MagicMock())
            self.assertEqual(code, 0)
            collect.assert_called_once()
            installer.return_value.install.assert_not_called()

    def test_cancellation_stops_recording(self):
        class Remote:
            def __init__(self): self.commands=[]
            def upload(self,path,data,mode): self.commands.append(json.loads(data))
            def run(self,command): raise KeyboardInterrupt
        with tempfile.TemporaryDirectory() as tmp:
            remote=Remote()
            with self.assertRaises(KeyboardInterrupt):
                diagnostics.collect_home_report(remote,state.Store(tmp),state.target('192.0.2.55', 'no-root'),lambda text:None)
            self.assertEqual(remote.commands[-1]['cmd'],'diagnostics-stop')
