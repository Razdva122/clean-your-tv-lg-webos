#!/usr/bin/env python3
"""Readiness, network Home and private capture for an authorized, paired test TV."""
import argparse
import asyncio
from contextlib import closing, suppress
from importlib import import_module
from importlib.metadata import PackageNotFoundError, version
import io
import json
import logging
import os
from pathlib import Path
import re
import secrets
import shlex
import stat
import subprocess
import sys
import time
from urllib.parse import urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cytv.discovery import find_tvs, local_address
from scripts import live_tv_trace as live

PROFILE = Path('~/.config/clean-your-tv/webos-qa')
AIOWEBOSTV = '2.0.1'
WINDOW = 12
POLL_INTERVAL = 0.25
STABLE_FOR = 1
MEDIA_PLAYER = 'com.webos.app.mediadiscovery'
STOCK_HOME = 'com.webos.app.home'
HDMI_APPS = {f'com.webos.app.hdmi{port}': str(port) for port in range(1, 10)}
HDMI_INPUTS = {f'HDMI_{port}': port for port in HDMI_APPS.values()}
PUBLIC_IDS = {MEDIA_PLAYER, STOCK_HOME, *HDMI_APPS}


class Blocked(Exception):
    """Fixed diagnostic codes safe to include in a QA record."""


class Parser(argparse.ArgumentParser):
    def error(self, message):
        self.print_usage(sys.stderr)
        self.exit(2, 'Invalid QA arguments. See --help.\n')


def parse_args(argv):
    parser = Parser(prog='tv-qa.py', description=__doc__, allow_abbrev=False)
    parser.add_argument('mode', nargs='?', choices=('readiness', 'home', 'capture'), default='readiness',
                        help='readiness is the default and does not change the foreground')
    parser.add_argument('--hdmi', choices=tuple(HDMI_APPS.values()),
                        help='readiness only: check the connection flag for this HDMI port')
    parser.add_argument('--start-app', help=f'Home only: starting app ID, defaults to {MEDIA_PLAYER}')
    target = parser.add_mutually_exclusive_group()
    target.add_argument('--stock', action='store_true', help=f'Home only: expect {STOCK_HOME}')
    target.add_argument('--expect-app', help='Home only: expected foreground app ID from the QA case')
    target.add_argument('--expect-card', choices=('click.cytv.home', 'click.cytv.root.home'),
                        help='Home only: require a visible foreground Home CARD')
    target.add_argument('--expect-overlay', choices=('click.cytv.overlay', 'click.cytv.root.overlay'),
                        help='Home only: require a visible Ribbon Overlay above the starting CARD')
    parser.add_argument('--output', type=Path, help='capture only: new PNG in a private directory outside Git')
    parser.add_argument('--display', action='store_true',
                        help='capture only: request DISPLAY, which may include video (default GRAPHIC)')
    parser.add_argument('--trace-live-tv', action='store_true',
                        help='Home only: sample an already tuned No-root Live TV case for 12 seconds')
    parser.add_argument('--correlate', nargs=2, type=Path, metavar=('TRACE', 'REPORT'),
                        help='offline only: align a saved trace with a Live TV Helper recording')
    parser.add_argument('--tv-offset-ms', type=int, help='measured TV clock minus host clock')
    args = parser.parse_args(argv)
    if args.correlate or args.tv_offset_ms is not None:
        if (not args.correlate or args.tv_offset_ms is None or args.mode != 'readiness' or
                args.trace_live_tv or args.start_app is not None or args.stock or args.expect_app or
                args.expect_card or args.expect_overlay or args.hdmi or args.display or args.output):
            parser.error('Offline correlation requires only two files and a measured clock offset')
        return args
    if args.trace_live_tv:
        if (args.mode != 'home' or args.start_app is not None or
                (args.expect_card or args.expect_overlay) not in ('click.cytv.home', 'click.cytv.overlay')):
            parser.error('Live TV trace requires a No-root CARD or Overlay target')
        args.start_app = live.TUNER
    args.surface = 'card' if args.expect_card else 'overlay' if args.expect_overlay else None
    if args.surface:
        args.expect_app = args.expect_card or args.expect_overlay
    if args.mode == 'capture':
        if (not args.output or args.hdmi or args.start_app is not None or
                args.stock or args.expect_app is not None):
            parser.error('Capture requires a private output and sends no remote commands')
        return args
    if args.output or args.display:
        parser.error('Capture options require capture mode')
    if args.mode == 'readiness':
        if args.start_app is not None or args.stock or args.expect_app is not None:
            parser.error('Home arguments require Home mode')
        return args

    args.start_app = MEDIA_PLAYER if args.start_app is None else args.start_app
    args.expect_app = STOCK_HOME if args.stock else args.expect_app
    valid = r'[A-Za-z0-9][A-Za-z0-9._-]{0,127}'
    if (args.hdmi or args.start_app == args.expect_app or
            not all(value and re.fullmatch(valid, value) for value in (args.start_app, args.expect_app))):
        parser.error('Home mode requires distinct start and expected app IDs')
    args.hdmi = HDMI_APPS.get(args.start_app)
    return args


def normalize_mac(value):
    if re.fullmatch(r'[0-9a-f]{12}', value, re.I):
        return value.lower()
    if re.fullmatch(r'[0-9a-f]{1,2}(?:[:-][0-9a-f]{1,2}){5}', value, re.I):
        return ''.join(part.zfill(2) for part in re.split('[:-]', value.lower()))


def saved_profile(path):
    def private(info):
        return info.st_uid == os.getuid() and not info.st_mode & 0o077

    try:
        folder = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            if not private(os.fstat(folder)):
                raise Blocked('profile-permissions')
            fields = []
            for name in ('host', 'mac', 'client-key'):
                fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=folder)
                with os.fdopen(fd, 'rb') as stream:
                    info = os.fstat(stream.fileno())
                    if not private(info) or not stat.S_ISREG(info.st_mode):
                        raise Blocked('profile-permissions')
                    raw = stream.read(1025)
                    if len(raw) > 1024:
                        raise Blocked('profile-invalid')
                    fields.append(raw.decode('ascii').strip())
        finally:
            os.close(folder)
        host, mac, key = fields
        mac = normalize_mac(mac)
        if not local_address(host) or not mac or not re.fullmatch(r'[!-~]+', key):
            raise Blocked('profile-invalid')
        return host, mac, key
    except FileNotFoundError:
        raise Blocked('profile-missing') from None
    except (ValueError, UnicodeError):
        raise Blocked('profile-invalid') from None
    except OSError:
        raise Blocked('profile-unreadable') from None


def neighbor_mac(host):
    """Use the maintainer Mac's IPv4 neighbor table without sending a key."""
    result = subprocess.run(['/usr/sbin/arp', '-n', host], capture_output=True,
                            text=True, timeout=0.5, check=False)
    if result.returncode == 0:
        pattern = rf'\({re.escape(host)}\)\s+at\s+([0-9a-f:]+)\s+on\s+\S+'
        matches = re.findall(pattern, result.stdout, re.I)
        if len(matches) == 1:
            return normalize_mac(matches[0])


def discover_matching_host(mac):
    try:
        hosts = {candidate['host'] for candidate in find_tvs()}
        matches = [host for host in hosts if neighbor_mac(host) == mac]
    except (OSError, ImportError, subprocess.SubprocessError):
        raise Blocked('discovery-failed') from None
    if len(matches) > 1:
        raise Blocked('identity-ambiguous')
    if not matches:
        raise Blocked('identity-unverified')
    return matches[0]


def paired_client(host, key):
    # These hooks are from the pinned maintainer-only release. The normal client
    # advertises PROMPT and subscribes to app inventory during connect().
    try:
        if version('aiowebostv') != AIOWEBOSTV:
            raise Blocked('unsupported-qa-client')
        from aiowebostv import WebOsClient
        from aiowebostv.exceptions import WebOsTvRegistrationError
    except (ImportError, PackageNotFoundError):
        raise Blocked('qa-client-missing') from None

    class PairedClient(WebOsClient):
        def registration_msg(self):
            message = super().registration_msg()
            message['payload'].pop('pairingType', None)
            return message

        async def _send_registration(self, ws):
            response = await super()._send_registration(ws)
            payload = response['payload']
            if (payload.get('pairingType') or
                    response['type'] == 'registered' and payload.get('client-key', key) != key):
                raise WebOsTvRegistrationError('Saved pairing required')
            if response['type'] not in ('registered', 'error'):
                raise WebOsTvRegistrationError('Saved pairing required')
            return response

        async def _get_states_and_subscribe_state_updates(self):
            # One-shot commands read the foreground and (optionally) HDMI on demand.
            pass

        async def _ws_connect(self, uri, max_msg_size):
            endpoint = urlsplit(uri)
            if endpoint.hostname != host or endpoint.scheme not in ('ws', 'wss'):
                raise Blocked('unexpected-socket-peer')
            socket = await super()._ws_connect(uri, max_msg_size)
            peer = socket.get_extra_info('peername')
            if not peer or peer[0] != host:
                await socket.close()
                raise Blocked('unexpected-socket-peer')
            return socket

    return PairedClient(host, key)


async def input_connection(client, port):
    devices = None
    with suppress(Exception):
        devices = await asyncio.wait_for(client.get_inputs(), WINDOW)
    if not isinstance(devices, list):
        return 'unknown'
    matches = []
    for item in devices:
        if not isinstance(item, dict):
            continue
        app_id, input_id = item.get('appId'), item.get('id')
        app_port = HDMI_APPS.get(app_id) if isinstance(app_id, str) else None
        input_port = HDMI_INPUTS.get(input_id) if isinstance(input_id, str) else None
        if port not in (app_port, input_port):
            continue
        if app_port and input_port and app_port != input_port:
            return 'unknown'
        matches.append(item.get('connected'))
    if len(matches) == 1 and isinstance(matches[0], bool):
        return 'connected' if matches[0] else 'disconnected'
    return 'unknown'


async def check(client, args):
    result = {'status': 'blocked', 'path': 'SSAP foreground readback',
              'actual': 'unknown', 'transitions': []}
    private_ids = {}
    if args.mode == 'home':
        result.update(path='network HOME', home_sent=False, home_attempted=False,
                      start_confirmed=False,
                      start=args.start_app if args.start_app in PUBLIC_IDS else 'requested start',
                      expected=args.expect_app if args.expect_app in PUBLIC_IDS else 'requested destination')
    if args.hdmi:
        result['hdmi'] = {'port': f'HDMI_{args.hdmi}', 'connection': 'unknown'}

    async def observe():
        current = await client.get_current_app()
        if args.surface and phase != 'connect':
            reply = await client.request('com.webos.applicationManager/getForegroundAppInfo',
                                         {'extraInfo': True})
            layers = reply.get('foregroundAppInfo')
            if not isinstance(layers, list) or not layers:
                raise Blocked('layers-unavailable')
            if any(not isinstance(x, dict) for x in layers):
                raise Blocked('layers-incomplete')
            visible = [x for x in layers if x.get('visible') is not False and not x.get('hidden')
                       and not x.get('obscured') and x.get('displayId', 0) == 0]
            if not visible or any(not x.get('appId') or not x.get('windowType') for x in visible):
                raise Blocked('layers-incomplete')
            if args.trace_live_tv:
                if (reply.get('returnValue') is False or not isinstance(current, str) or
                        any(not isinstance(x['appId'], str) or not isinstance(x['windowType'], str)
                            for x in visible)):
                    raise Blocked('layers-incomplete')
                row = live.sample(current, visible)
                result['actual'] = row['foreground']
                if result['transitions'][-1:] != [row['foreground']]:
                    result['transitions'].append(row['foreground'])
                return row
            if phase == 'start':
                if len(visible) != 1 or visible[0]['appId'] != current or not visible[0]['windowType'].endswith('_CARD'):
                    current = None
            else:
                matches = [x for x in visible if x['appId'] == args.expect_app]
                if len(matches) > 1:
                    raise Blocked('duplicate-surface')
                kind = '_WEBOS_WINDOW_TYPE_' + args.surface.upper()
                if not matches or matches[0]['windowType'] != kind:
                    current = None
                elif args.expect_overlay:
                    base = [x for x in visible if x['windowType'] == '_WEBOS_WINDOW_TYPE_CARD']
                    current = (args.expect_app if len(base) == 1 and base[0]['appId'] == args.start_app
                               and len(visible) == 2 else None)
                elif len(visible) != 1:
                    current = None
        label = 'unknown'
        if isinstance(current, str) and current:
            if current in PUBLIC_IDS:
                label = current
            elif current == args.start_app:
                label = 'requested start'
            elif current == args.expect_app:
                label = 'requested destination'
            else:
                number = private_ids.setdefault(current, len(private_ids) + 1)
                label = f'other foreground {number}'
        transitions = result['transitions']
        if not transitions or label != transitions[-1]:
            transitions.append(label)
        result['actual'] = label
        return current

    async def foreground_samples():
        loop = asyncio.get_running_loop()
        while True:
            sampled_at = loop.time()
            yield await observe()
            await asyncio.sleep(max(0, sampled_at + POLL_INTERVAL - loop.time()))

    def stop(status, reason):
        result.update(status=status, reason=reason)
        return result

    if args.surface:
        result['surface'] = args.surface
    phase = 'connect'
    try:
        if await asyncio.wait_for(client.connect(), WINDOW) is False:
            return stop('blocked', 'connect-failed')
        foreground_problem = None
        try:
            await asyncio.wait_for(observe(), WINDOW)
        except TimeoutError:
            foreground_problem = 'foreground-timeout'
        except Exception:
            foreground_problem = 'foreground-failed'
        if args.hdmi:
            connection = await input_connection(client, args.hdmi)
            result['hdmi']['connection'] = connection
            if connection != 'connected':
                if foreground_problem:
                    result['foreground_problem'] = foreground_problem
                return stop('blocked', f'hdmi-{connection}')
        if result['actual'] == 'unknown':
            return stop('blocked', foreground_problem or 'foreground-unavailable')
        if args.mode == 'readiness':
            result['status'] = 'ready'
            return result

        phase = 'start'
        if args.trace_live_tv:
            loop = asyncio.get_running_loop()
            async with asyncio.timeout(WINDOW + 2):
                first = previous = None
                async for row in foreground_samples():
                    now = loop.time()
                    if (row['foreground'] != 'tuner' or row['layers'] != ['tuner/card'] or
                            previous is not None and now - previous > 2 * POLL_INTERVAL):
                        return stop('blocked', 'live-tv-not-stable')
                    previous = now
                    if first is None:
                        first = now
                    if now - first >= WINDOW:
                        break
            result.update(start_confirmed=True, home_attempted=True, samples=[],
                          start='tuner', expected='home' if args.expect_card else 'ribbon')
            phase = 'home-send'
            result['home_epoch_ms'] = time.time_ns() // 1_000_000
            started = loop.time()
            await asyncio.wait_for(client.button('HOME'), WINDOW)
            result['home_sent'] = True
            phase = 'destination'
            while (tick := loop.time()) - started < WINDOW:
                row = await asyncio.wait_for(observe(), WINDOW - (tick - started))
                row['ms'] = round((loop.time() - started) * 1000)
                result['samples'].append(row)
                await asyncio.sleep(max(0, min(started + WINDOW, tick + POLL_INTERVAL) - loop.time()))
            return stop(*live.verdict(result['samples'], args.surface))
        async with asyncio.timeout(WINDOW):
            await client.launch_app(args.start_app)
            async for current in foreground_samples():
                if current == args.start_app:
                    break
        result['start_confirmed'] = True

        phase = 'home-send'
        async with asyncio.timeout(WINDOW):
            loop = asyncio.get_running_loop()
            result['home_attempted'] = True
            home_started = loop.time()
            await client.button('HOME')
            result['home_sent'] = True
            phase = 'destination'
            matched_at = None
            async for current in foreground_samples():
                if current == args.expect_app:
                    now = loop.time()
                    if matched_at is None:
                        matched_at = now
                        result['first_expected_foreground_ms'] = round((now - home_started) * 1000)
                    elif now - matched_at >= STABLE_FOR:
                        result['stable_foreground_ms'] = round((now - home_started) * 1000)
                        result['status'] = 'pass'
                        return result
                elif matched_at is not None:
                    return stop('fail', 'destination-unstable')
    except Blocked as error:
        return stop('fail' if str(error) == 'duplicate-surface' else 'blocked', str(error))
    except TimeoutError:
        return stop('fail' if result.get('home_sent') and not args.trace_live_tv else 'blocked', f'{phase}-timeout')
    except Exception as error:
        # Keep upstream exceptions, including SSAP payloads, outside the record.
        if phase == 'connect':
            if isinstance(error.__cause__, Blocked):
                return stop('blocked', str(error.__cause__))
            with suppress(ImportError):
                errors = import_module('aiowebostv.exceptions')
                if isinstance(error, (errors.WebOsTvPairError, errors.WebOsTvRegistrationError)):
                    return stop('blocked', 'saved-pairing-rejected')
        return stop('blocked', f'{phase}-failed')
    finally:
        try:
            await asyncio.wait_for(client.disconnect(), 3)
        except Exception:
            result['cleanup'] = 'disconnect-unconfirmed'


def request_capture(remote, path, method):
    from cytv.transport import JsonReplies, command_output, terminal_reply

    payload = {'method': method, 'format': 'PNG', 'path': path}
    modern = 'com.webos.service.capture'
    legacy = 'com.webos.service.tv.capture'

    def request(service):
        # SSH.luna discards raw error fields. Inspect them only here for the
        # two firmware exceptions and never include them in the QA record.
        command = shlex.join(['/usr/bin/luna-send', '-n', '1',
                              f'luna://{service}/executeOneShot', json.dumps(payload)])
        parser = JsonReplies()
        with command_output(remote, command, 15) as chunks:
            for chunk in chunks:
                replies = parser.feed(chunk)
                if replies:
                    return replies[0]
        raise Blocked('capture-unconfirmed')

    reply = request(modern)
    if (reply.get('returnValue') is False and type(reply.get('errorCode')) is int and reply['errorCode'] == -1 and
            reply.get('errorText') in (f'Service does not exist: {modern}.', f'Service does not exist: {modern}')):
        remote.run(f'rm -f {path}')
        reply = request(legacy)
        if reply.get('returnValue') is False and (
                reply.get('errorCode') == 'CAPTURE_ERROR_03' or
                re.search(r'\b(?:CAPTURE_ERROR_03|size is out of range)\b', reply.get('errorText') or '', re.I)):
            remote.run(f'rm -f {path}')
            payload.update(width=1920, height=1080)
            reply = request(legacy)
    if reply.get('returnValue') is not True or not terminal_reply(reply):
        raise Blocked('capture-rejected')


def read_capture(remote, method):
    from PIL import Image
    from cytv.transport import command_output

    directory = '/tmp/cytv-qa-' + secrets.token_hex(16)
    path = directory + '/frame.png'
    remote.run(f'umask 077 && mkdir {directory}')
    try:
        request_capture(remote, path, method)
        # SSH.chunks limits the entire binary response to 8 MiB.
        with command_output(remote, f'test -f {path} && test ! -L {path} && cat {path}', 30) as chunks:
            raw = b''.join(chunks)
    finally:
        try:
            remote.run(f'test ! -L {directory} && rm -f {path} && rmdir {directory}')
        except Exception:
            raise Blocked('capture-cleanup-unconfirmed') from None

    try:
        if len(raw) > 8 * 1024 * 1024 or not raw.endswith(b'\x00\x00\x00\x00IEND\xae\x42\x60\x82'):
            raise ValueError()
        with Image.open(io.BytesIO(raw), formats=['PNG']) as image:
            if image.width > 4096 or image.height > 2160 or image.n_frames != 1:
                raise ValueError()
            image.verify()
        with Image.open(io.BytesIO(raw), formats=['PNG']) as image:
            image.load()
    except Exception:
        raise Blocked('capture-invalid-png') from None
    return raw


def capture_from_profile(host, method):
    from cytv.errors import UserError
    from cytv.state import Store
    from cytv.transport import SSH

    def refuse_secret(_):
        raise Blocked('capture-saved-ssh-key-required')

    store = Store()
    with store.lock({'host': host}):
        try:
            profiles = [p for p in store.profiles(require_operation_profiles=True) if p['host'] == host]
        except UserError:
            raise Blocked('capture-installer-profiles-unavailable') from None
        if any(store.pending(p) for p in profiles):
            raise Blocked('capture-installer-operation-pending')
        matches = [p for p in profiles if p['edition'] == 'root']
        if len(matches) != 1:
            raise Blocked('capture-saved-root-profile-required')
        profile = matches[0]
        with closing(SSH.connect(profile, store.device_dir(profile), refuse_secret,
                                 lambda *_: False, persist=False)) as remote:
            try:
                return read_capture(remote, method)
            except Blocked:
                raise
            except Exception:
                raise Blocked('capture-failed') from None


def capture(host, args):
    method = 'DISPLAY' if args.display else 'GRAPHIC'
    phase = 'capture-output-unsafe'
    try:
        output = args.output.expanduser()
        parent = output.parent.resolve(strict=True)
        if (output.suffix.lower() != '.png' or
                parent.is_relative_to(Path(__file__).resolve().parents[1]) or
                any((p / '.git').exists() for p in (parent, *parent.parents))):
            raise Blocked(phase)
        folder = os.open(parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            info = os.fstat(folder)
            if info.st_uid != os.getuid() or info.st_mode & 0o077:
                raise Blocked(phase)
            fd = os.open(output.name, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600, dir_fd=folder)
            try:
                with os.fdopen(fd, 'wb') as stream:
                    phase = 'capture-ssh-unavailable'
                    raw = capture_from_profile(host, method)
                    phase = 'capture-write-failed'
                    stream.write(raw)
            except BaseException:
                os.unlink(output.name, dir_fd=folder)
                raise
        finally:
            os.close(folder)
    except Blocked:
        raise
    except Exception:
        raise Blocked(phase) from None
    return {'mode': 'capture', 'method': method, 'status': 'captured'}


async def run(args):
    # Late reports from background WebSocket tasks can contain raw replies.
    asyncio.get_running_loop().set_exception_handler(lambda loop, context: None)
    saved_host, mac, key = saved_profile(PROFILE.expanduser())
    try:
        saved_matches = neighbor_mac(saved_host) == mac
    except (OSError, subprocess.SubprocessError):
        raise Blocked('identity-check-unavailable') from None
    if args.mode == 'capture':
        host = saved_host if saved_matches else discover_matching_host(mac)
        return capture(host, args)
    if not saved_matches:
        host = discover_matching_host(mac)
        result = await check(paired_client(host, key), args)
        result['profile_address'] = 'discovered-and-matched'
        return result

    result = await check(paired_client(saved_host, key), args)
    result['profile_address'] = 'saved-and-matched'
    if result.get('reason') in ('connect-failed', 'connect-timeout') and 'cleanup' not in result:
        try:
            host = discover_matching_host(mac)
        except Blocked as error:
            result['discovery'] = str(error)
        else:
            if host != saved_host:
                result = await check(paired_client(host, key), args)
                result['profile_address'] = 'discovered-and-matched'
            else:
                result['discovery'] = 'saved-host-only'
    return result


def main(argv=None):
    args = parse_args(argv)
    if args.correlate:
        result = live.read_correlation(args.correlate, args.tv_offset_ms)
        print(json.dumps(result, indent=2))
        return 0 if result['status'] == 'pass' else 1
    # Dependency debug logs can contain credentials and arbitrary TV fields.
    previous = logging.root.manager.disable
    logging.disable(logging.CRITICAL)
    try:
        if sys.platform != 'darwin':
            raise Blocked('requires-macos-neighbor-check')
        result = asyncio.run(run(args))
    except Blocked as error:
        result = {'mode': args.mode, 'status': 'blocked', 'reason': str(error)}
        if args.hdmi:
            result['hdmi'] = {'port': f'HDMI_{args.hdmi}', 'connection': 'unknown'}
    except KeyboardInterrupt:
        result = {'mode': args.mode, 'status': 'blocked', 'reason': 'interrupted'}
    finally:
        logging.disable(previous)
    print(json.dumps(result, indent=2))
    return 0 if result['status'] in ('ready', 'pass', 'captured') and 'cleanup' not in result else 1


if __name__ == '__main__':
    sys.exit(main())
