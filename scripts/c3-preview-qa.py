#!/usr/bin/env python3
"""Measure Root Preview popup registration on the paired project C3 (#1189)."""
import asyncio
from importlib import import_module
import json
import logging
from pathlib import Path
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
qa = import_module('tv-qa')
from cytv.package_identity import ROOT_HOME, SCREENSAVER

POLL = 0.1
GAPS = (250, 1000, 6000)
CARD = '_WEBOS_WINDOW_TYPE_CARD'
POPUP = '_WEBOS_WINDOW_TYPE_POPUP'
BACKGROUNDS = {
    frozenset({(ROOT_HOME, CARD)}): 'root-card',
    frozenset({(qa.MEDIA_PLAYER, CARD), (ROOT_HOME, POPUP)}): 'media-player-root-popup',
}
SAVER = (SCREENSAVER, POPUP)


async def read_layers(client):
    reply = await client.request('com.webos.applicationManager/getForegroundAppInfo',
                                 {'extraInfo': True})
    layers = reply.get('foregroundAppInfo')
    if reply.get('returnValue') is False or not isinstance(layers, list):
        raise qa.Blocked('layers-unavailable')
    seen = set()
    for layer in layers:
        if not isinstance(layer, dict):
            raise qa.Blocked('layers-incomplete')
        if layer.get('hidden') or layer.get('visible') is False:
            continue
        pair = layer.get('appId'), layer.get('windowType')
        if not all(isinstance(value, str) for value in pair):
            raise qa.Blocked('layers-incomplete')
        if (pair in seen or layer.get('displayId', 0) != 0 or layer.get('pip')
                or layer.get('multiview') or layer.get('viewType', 'normal') != 'normal'):
            raise qa.Blocked('unexpected-layers')
        seen.add(pair)
    present = SAVER in seen
    seen.discard(SAVER)
    background = BACKGROUNDS.get(frozenset(seen))
    if background is None:
        raise qa.Blocked('unexpected-layers')
    return background, present


async def measure(client, result, gaps=GAPS, now=time.monotonic, sleep=asyncio.sleep):
    def elapsed(start):
        return round((now() - start) * 1000)

    async def popup():
        background, present = await read_layers(client)
        if result.setdefault('background', background) != background:
            raise qa.Blocked('background-changed')
        return present

    async def require(expected):
        async with asyncio.timeout(qa.WINDOW):
            if await popup() != expected:
                raise qa.Blocked('unexpected-popup-state')

    async def transition(key, opening, row):
        result['phase'] = 'open' if opening else 'close'
        field = 'ok_to_popup_ms' if opening else 'dismiss_to_absent_ms'
        async with asyncio.timeout(qa.WINDOW):
            started = now()
            await client.button('ENTER' if key == 'OK' else key)
            row[field] = None
            while True:
                requested = now()
                if await popup() == opening:
                    row[field] = elapsed(started)
                    return now()
                if opening:
                    row['last_absent_request_ms'] = round((requested - started) * 1000)
                await sleep(POLL)

    # Each dismissal defines the conditions for the *following* OK.
    plan = [(key, gap) for gap in gaps for key in ('BACK', 'OK')]
    previous = None
    for index, (dismiss, _) in enumerate(plan + [('BACK', None)]):
        row = {'attempt': index + 1, 'dismiss': dismiss}
        result['phase'] = 'preflight'
        if previous is not None:
            key, gap = plan[index - 1]
            row.update(after=key, requested_gap_ms=gap)
            await sleep(max(0, previous + gap / 1000 - now()))
        await require(False)
        if previous is not None:
            row['actual_gap_ms'] = elapsed(previous)
        result['samples'].append(row)
        await transition('OK', True, row)
        result['phase'] = 'settle'
        await sleep(qa.STABLE_FOR)
        await require(True)
        previous = await transition(dismiss, False, row)
    result.update(status='complete', phase='done')


async def run(client):
    result = {'status': 'blocked', 'phase': 'connect', 'samples': [],
              'input': 'SSAP', 'poll_ms': round(POLL * 1000)}
    asyncio.get_running_loop().set_exception_handler(lambda *_: None)
    try:
        async with asyncio.timeout(qa.WINDOW):
            await client.connect()
        await measure(client, result)
    except qa.Blocked as error:
        result['reason'] = str(error)
    except TimeoutError:
        result['reason'] = result['phase'] + '-timeout'
    except Exception:
        result['reason'] = 'transport-error'
    finally:
        try:
            async with asyncio.timeout(qa.WINDOW):
                await client.disconnect()
        except Exception:
            result.update(status='blocked', cleanup='disconnect-failed')
    return result


async def paired_run(host, key):
    return await run(qa.paired_client(host, key))


def main():
    parser = qa.Parser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--preview-focused', action='store_true', required=True,
                        help='confirm Clock only Preview is focused on the project C3; sends keys')
    parser.parse_args()
    logging.disable(logging.CRITICAL)
    try:
        if sys.platform != 'darwin':
            raise qa.Blocked('requires-macos-neighbor-check')
        host, mac, key = qa.saved_profile(qa.PROFILE.expanduser())
        if qa.neighbor_mac(host) != mac:
            host = qa.discover_matching_host(mac)
        result = asyncio.run(paired_run(host, key))
    except qa.Blocked as error:
        result = {'status': 'blocked', 'reason': str(error)}
    except (Exception, KeyboardInterrupt):
        result = {'status': 'blocked', 'reason': 'setup-failed-or-interrupted'}
    print(json.dumps(result))
    return 0 if result['status'] == 'complete' else 2


if __name__ == '__main__':
    sys.exit(main())
