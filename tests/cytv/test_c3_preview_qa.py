import importlib.util
import json
from pathlib import Path
import unittest
from unittest.mock import patch

SPEC = importlib.util.spec_from_file_location(
    'preview_qa', Path(__file__).resolve().parents[2] / 'scripts/c3-preview-qa.py')
preview = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(preview)


CARD = '_WEBOS_WINDOW_TYPE_CARD'
POPUP = '_WEBOS_WINDOW_TYPE_POPUP'
ROOT_CARD = ((preview.ROOT_HOME, CARD),)
LEGACY = ((preview.qa.MEDIA_PLAYER, CARD), (preview.ROOT_HOME, POPUP))
SAVER = ((preview.SCREENSAVER, POPUP),)


class FakeTV:
    def __init__(self, base=ROOT_CARD):
        self.base = base
        self.t = 0
        self.open = False
        self.keys = []
        self.disconnected = False
        self.extra = []
        self.ignore = None

    async def connect(self):
        pass

    async def disconnect(self):
        self.disconnected = True

    async def sleep(self, seconds):
        self.t += seconds

    async def button(self, key):
        self.keys.append(key)
        self.t += .02
        self.pending = key != self.ignore

    async def request(self, uri, payload):
        assert uri == 'com.webos.applicationManager/getForegroundAppInfo'
        assert payload == {'extraInfo': True}
        self.t += .03
        layers = self.base + (SAVER if self.open else ())
        if getattr(self, 'pending', False):
            self.pending = False
            self.open = not self.open
        return {'foregroundAppInfo': [
            {'appId': app, 'windowType': kind} for app, kind in layers] + self.extra}


class PreviewTests(unittest.IsolatedAsyncioTestCase):
    async def test_complete_series(self):
        for base, name in [(ROOT_CARD, 'root-card'), (LEGACY, 'media-player-root-popup')]:
            with self.subTest(background=name):
                await self.check_series(base, name)

    async def check_series(self, base, name):
        tv = FakeTV(base)
        result = {'samples': []}
        await preview.measure(tv, result, now=lambda: tv.t, sleep=tv.sleep)
        self.assertEqual(result['background'], name)
        rows = result['samples']
        self.assertEqual(result['status'], 'complete')
        self.assertEqual(tv.keys, ['ENTER', 'BACK', 'ENTER', 'ENTER'] * 3 + ['ENTER', 'BACK'])
        self.assertFalse(tv.open)
        self.assertNotIn('after', rows[0])
        self.assertEqual([r['after'] for r in rows[1:]], ['BACK', 'OK'] * 3)
        self.assertEqual([r['requested_gap_ms'] for r in rows[1:]],
                         [250, 250, 1000, 1000, 6000, 6000])
        for r in rows[1:]:
            self.assertEqual(r['actual_gap_ms'], r['requested_gap_ms'] + 30)
        for r in rows:
            self.assertEqual(r['last_absent_request_ms'], 20)
            self.assertEqual(r['ok_to_popup_ms'], 180)
            self.assertEqual(r['dismiss_to_absent_ms'], 180)

    async def test_unsafe_starts_send_nothing(self):
        for layers in [(), LEGACY[:1], LEGACY[1:], ROOT_CARD * 2, LEGACY + LEGACY[1:],
                       ROOT_CARD + LEGACY[:1], ROOT_CARD + LEGACY[1:],
                       ROOT_CARD + (('private.app', CARD),), ROOT_CARD + SAVER,
                       LEGACY + SAVER, ROOT_CARD + SAVER * 2,
                       ROOT_CARD + ((preview.SCREENSAVER, CARD),)]:
            with self.subTest(layers=layers):
                tv = FakeTV(layers)
                result = await preview.run(tv)
                self.assertEqual(result['status'], 'blocked')
                self.assertNotIn('private.app', json.dumps(result))
                self.assertEqual(tv.keys, [])
                self.assertTrue(tv.disconnected)

    async def test_invalid_visible_card(self):
        for fields in [dict(displayId=1), dict(pip=True), dict(multiview=True),
                       dict(viewType='other'), dict(windowType=[])]:
            with self.subTest(fields=fields):
                tv = FakeTV(())
                tv.extra.append(dict(appId=preview.ROOT_HOME, windowType=CARD) | fields)
                result = await preview.run(tv)
                self.assertIn(result['reason'], ('unexpected-layers', 'layers-incomplete'))
                self.assertEqual(tv.keys, [])

    async def test_background_pinned_across_polls_and_repeats(self):
        for initial, changed in [(ROOT_CARD, LEGACY), (LEGACY, ROOT_CARD)]:
            for phase in ('open', 'settle', 'close', 'repeat'):
                with self.subTest(initial=initial, phase=phase):
                    tv = FakeTV(initial)
                    result = {'samples': []}

                    async def change_during_sleep(seconds):
                        await tv.sleep(seconds)
                        current = 'repeat' if result['phase'] == 'preflight' else result['phase']
                        if current == phase:
                            tv.base = changed

                    with self.assertRaisesRegex(preview.qa.Blocked, 'background-changed'):
                        await preview.measure(tv, result, now=lambda: tv.t, sleep=change_during_sleep)
                    expected = ['ENTER'] if phase in ('open', 'settle') else ['ENTER', 'BACK']
                    self.assertEqual(tv.keys, expected)

    async def test_extra_popup_during_settle_prevents_dismissal(self):
        tv = FakeTV()

        async def interrupt(seconds):
            await tv.sleep(seconds)
            if seconds == preview.qa.STABLE_FOR:
                tv.extra.append(dict(appId='private.app', windowType=POPUP))

        result = {'samples': []}
        with self.assertRaisesRegex(preview.qa.Blocked, 'unexpected-layers'):
            await preview.measure(tv, result, now=lambda: tv.t, sleep=interrupt)
        self.assertEqual(tv.keys, ['ENTER'])
        self.assertNotIn('private.app', json.dumps(result))

    async def test_missed_open_never_sends_blind_back(self):
        tv = FakeTV()
        tv.ignore = 'ENTER'
        with patch.object(preview.qa, 'WINDOW', .05):
            result = await preview.run(tv)
        self.assertEqual(result['reason'], 'open-timeout')
        self.assertIsNone(result['samples'][0]['ok_to_popup_ms'])
        self.assertEqual(tv.keys, ['ENTER'])
        self.assertTrue(tv.disconnected)

    async def test_missed_close_stops_before_repeat(self):
        tv = FakeTV()
        tv.ignore = 'BACK'
        with patch.object(preview.qa, 'WINDOW', .05), patch.object(
                preview.qa, 'STABLE_FOR', 0), patch.object(preview, 'POLL', .005):
            result = await preview.run(tv)
        self.assertEqual(result['reason'], 'close-timeout')
        self.assertIsNone(result['samples'][0]['dismiss_to_absent_ms'])
        self.assertEqual(tv.keys, ['ENTER', 'BACK'])
        self.assertTrue(tv.disconnected)

    async def test_lost_popup_before_dismissal(self):
        tv = FakeTV()

        async def lost(seconds):
            await tv.sleep(seconds)
            if seconds == preview.qa.STABLE_FOR:
                tv.open = False

        result = {'samples': []}
        with self.assertRaisesRegex(preview.qa.Blocked, 'unexpected-popup-state'):
            await preview.measure(tv, result, now=lambda: tv.t, sleep=lost)
        self.assertEqual(tv.keys, ['ENTER'])
        self.assertEqual(result['samples'][0]['ok_to_popup_ms'], 180)

    async def test_transport_error_is_redacted(self):
        tv = FakeTV()

        async def broken(*args):
            raise OSError('private.address')

        tv.request = broken
        result = await preview.run(tv)
        self.assertEqual(result['reason'], 'transport-error')
        self.assertNotIn('private.address', json.dumps(result))
        self.assertTrue(tv.disconnected)
