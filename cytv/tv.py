"""SSAP pairing and fresh inventory, with icons embedded as local data URLs."""
import base64
from http.client import IncompleteRead
from io import BytesIO
import json
import logging
import re
from pathlib import Path
import shlex
import ssl
import time
import threading
from concurrent.futures import Future, TimeoutError as FutureTimeout
import urllib.error
import urllib.parse
import urllib.request

from .state import private_write
from .transport import NoRedirect
from .errors import UserError, TVConnectionError, TVNotReady


MAX_EMBEDDED_ICON = 256 * 1024
MAX_ICON_DOWNLOAD = 8 * 1024 * 1024
ICON_DOWNLOAD_SECONDS = 30
ICON_DOWNLOAD_BUDGET = 24 * 1024 * 1024
RESIZED_ICON_BUDGET = 512 * 1024
MAX_ICON_DIMENSION = 2048
RESIZED_ICON_DIMENSION = 192
LIVE_TV = 'com.webos.app.livetv'
STOCK_LIVE_TV_DIR = '/usr/palm/applications/' + LIVE_TV


def connection_closed(error):
    frame = error.rcvd
    if frame and frame.code == 1008 and frame.reason == 'Try Again Later (EWS)':
        return TVNotReady()
    return TVConnectionError('TV remote-control connection closed. Keep the TV on and check its pairing request.',
                             close_code=frame.code if frame else None)


def tv_context(compatible=False):
    # Same LG self-signed local control endpoint used by the existing lgtv.py.
    context = ssl.create_default_context()
    context.check_hostname, context.verify_mode = False, ssl.CERT_NONE
    if compatible:
        # Older TVs offer static RSA with AES-GCM instead of ECDHE/DHE.
        # Keep the default suites first, TLS 1.2 minimum and security level.
        suites = ':'.join(cipher['name'] for cipher in context.get_ciphers())
        context.set_ciphers(suites + ':AES128-GCM-SHA256:AES256-GCM-SHA384')
    return context


def fetch_icon(url, limit):
    # Icon resources use the same legacy TLS endpoint as SSAP pairing.
    for compatible in (False, True):
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect(),
                                           urllib.request.HTTPSHandler(context=tv_context(compatible)))
        try:
            with opener.open(url, timeout=5) as response:
                return response.read(limit + 1)
        except urllib.error.URLError as error:
            if (compatible or urllib.parse.urlsplit(url).scheme != 'https'
                    or not isinstance(error.reason, ssl.SSLError)):
                raise


def check_icon_dimensions(width, height):
    if not (0 < width <= MAX_ICON_DIMENSION and 0 < height <= MAX_ICON_DIMENSION):
        raise ValueError('Invalid icon dimensions')


def resize_android_icon(data):
    from java import jclass

    factory = jclass('android.graphics.BitmapFactory')
    options = jclass('android.graphics.BitmapFactory$Options')()
    options.inJustDecodeBounds = True
    factory.decodeByteArray(data, 0, len(data), options)
    width, height = options.outWidth, options.outHeight
    check_icon_dimensions(width, height)
    ratio = min(1, RESIZED_ICON_DIMENSION / max(width, height))
    bitmap = factory.decodeByteArray(data, 0, len(data))
    if bitmap is None:
        raise ValueError('Invalid icon image')
    try:
        scaled = jclass('android.graphics.Bitmap').createScaledBitmap(
            bitmap, max(1, round(width * ratio)), max(1, round(height * ratio)), True)
        try:
            output = jclass('java.io.ByteArrayOutputStream')()
            png = jclass('android.graphics.Bitmap$CompressFormat').PNG
            if not scaled.compress(png, 100, output):
                raise ValueError('Unable to resize icon')
            return bytes(output.toByteArray())
        finally:
            if scaled != bitmap:
                scaled.recycle()
    finally:
        bitmap.recycle()


def resize_icon(data):
    try:
        from PIL import Image
    except ImportError:
        return resize_android_icon(data)
    try:
        with Image.open(BytesIO(data), formats=('PNG', 'JPEG', 'WEBP')) as source:
            check_icon_dimensions(*source.size)
            image = source.convert('RGBA')
            image.thumbnail((RESIZED_ICON_DIMENSION, RESIZED_ICON_DIMENSION))
            output = BytesIO()
            image.save(output, 'PNG')
            return output.getvalue()
    except Image.DecompressionBombError as exc:
        raise ValueError('Invalid icon dimensions') from exc


def read_live_tv_icon(remote, limit):
    """Read only a bounded PNG inside the stock tuner's application directory."""
    try:
        reply = remote.luna('com.webos.applicationManager/getAppInfo', {'id': LIVE_TV}, timeout=5)
    except (OSError, ValueError, UserError):
        return None
    info = reply.get('appInfo', reply) if isinstance(reply, dict) and reply.get('returnValue') is True else None
    if not isinstance(info, dict) or info.get('id') != LIVE_TV or reply.get('appId', LIVE_TV) != LIVE_TV:
        return None
    for field in ('largeIcon', 'icon'):
        asset = info.get(field)
        if not isinstance(asset, str) or len(asset) > 256 or not re.fullmatch(
                r'(?:[A-Za-z0-9_-][A-Za-z0-9_.-]*/)*[A-Za-z0-9_-][A-Za-z0-9_.-]*\.png', asset, re.IGNORECASE):
            continue
        path = shlex.quote(STOCK_LIVE_TV_DIR + '/' + asset)
        base = shlex.quote(STOCK_LIVE_TV_DIR)
        try:
            raw = remote.run(
                f'file=$(readlink -f {path}) || exit 1; '
                f'case "$file" in {base}/*) ;; *) exit 1 ;; esac; '
                f'[ -f "$file" ] || exit 1; head -c {limit + 1} "$file" | base64',
                timeout=5)
            data = base64.b64decode(''.join(raw.split()), validate=True)
            if (not 45 <= len(data) <= limit or not data.startswith(b'\x89PNG\r\n\x1a\n\0\0\0\rIHDR')
                    or not data.endswith(b'\0\0\0\0IEND\xaeB\x60\x82')):
                continue
            resize_icon(data)  # Decode within existing image bounds, then keep the original PNG.
        except (OSError, ValueError, SyntaxError, UserError):
            continue
        return data
    return None


def include_tuner(launchpoints, installed):
    """Supplement launch points only with the tuner the TV reports installed."""
    if not isinstance(launchpoints, list) or len(launchpoints) > 300 or not isinstance(installed, list) or len(installed) > 300:
        return launchpoints
    for app in installed:
        if (isinstance(app, dict) and app.get('id') == LIVE_TV
                and isinstance(app.get('title'), str) and 0 < len(app['title']) <= 256):
            return [dict(app, hidden=False)] + [a for a in launchpoints
                                               if not isinstance(a, dict) or a.get('id') != app['id']][:299]
    return launchpoints


def _bounded_icon_fetch(url, limit, deadline, skip, fetch):
    # urllib's socket timeout is per read. An endpoint trickling bytes
    # must not hold setup past the shared deadline. The worker only reads
    # artwork and cannot mutate installer state after it has been skipped.
    result = Future()

    def download():
        try:
            result.set_result(fetch(url) if fetch else fetch_icon(url, limit))
        except Exception as error:
            result.set_exception(error)

    threading.Thread(target=download, name='cytv-icon', daemon=True).start()
    while not result.done():
        remaining = deadline - time.monotonic()
        if remaining <= 0 or skip.is_set():
            raise TimeoutError('Icon download stopped')
        try:
            return result.result(timeout=min(.1, remaining))
        except FutureTimeout:
            continue
    return result.result()


class Inventory:
    def __init__(self, host, fallback, fetch=None):
        self.host, self.fallback, self.fetch = host, fallback, fetch
        self.skip_icons = threading.Event()
        self.icon_deadline = time.monotonic() + ICON_DOWNLOAD_SECONDS
        self.download_remaining = ICON_DOWNLOAD_BUDGET
        self.resize_remaining = RESIZED_ICON_BUDGET
        self._embedded_stock_tuner = False
        self.icon_diagnostics = {'schema': 1, 'status': 'reading', **dict.fromkeys(
            ('apps', 'embedded', 'fallback', 'missing_uri', 'rejected_uri', 'fetch_failed', 'invalid_image',
             'skipped_apps'), 0)}

    def icon(self, app, alternatives=(), *, live_tv_remote=None):
        data, kind = self.icon_data(app, alternatives, live_tv_remote=live_tv_remote)
        return 'data:image/' + kind + ';base64,' + base64.b64encode(data).decode()

    def icon_data(self, app, alternatives=(), *, live_tv_remote=None):
        if self.skip_icons.is_set() or time.monotonic() >= self.icon_deadline:
            self.icon_diagnostics['fallback'] += 1
            return self.fallback, 'png'
        limit = min(self.download_remaining, MAX_EMBEDDED_ICON)
        if live_tv_remote is not None and app.get('id') == LIVE_TV and limit > 0:
            stock = read_live_tv_icon(live_tv_remote, limit)
            if stock is not None:
                self.download_remaining -= len(stock)
                self.icon_diagnostics['embedded'] += 1
                self._embedded_stock_tuner = True
                return stock, 'png'
        fields = ('extraLargeIcon', 'largeIcon', 'mediumLargeIcon', 'icon', 'miniicon', 'favicon')
        candidates = []
        for source in (app, *alternatives):
            for field in fields:
                candidate = source.get(field)
                if isinstance(candidate, str) and re.fullmatch(
                        r'/resources/[a-fA-F0-9]{16,128}/[A-Za-z0-9][A-Za-z0-9_.-]*', candidate):
                    urls = ('https://' + self.host + ':3001' + candidate,
                            'http://' + self.host + ':3000' + candidate)
                else:
                    urls = (candidate,)
                for url in urls:
                    if url not in candidates:
                        candidates.append(url)
        data, kind, has_uri = self.fallback, 'png', False
        counts = self.icon_diagnostics
        for candidate in candidates:
            if candidate is None or candidate == '':
                continue
            has_uri = True
            try:
                if not isinstance(candidate, str):
                    raise ValueError('Invalid icon URI')
                url = urllib.parse.urlsplit(candidate)
                if url.scheme not in ('http', 'https') or url.hostname != self.host or url.username or url.password:
                    raise ValueError('Invalid icon URI')
                if url.port not in (None, 80, 443, 3000, 3001):
                    raise ValueError('Invalid icon port')
            except ValueError:
                counts['rejected_uri'] += 1
                continue
            limit = min(self.download_remaining, MAX_ICON_DOWNLOAD)
            try:
                if limit <= 0:
                    raise ValueError('Icon download budget exceeded')
                if self.skip_icons.is_set() or time.monotonic() >= self.icon_deadline:
                    break
                fetched = _bounded_icon_fetch(url.geturl(), limit, self.icon_deadline, self.skip_icons, self.fetch)
                self.download_remaining -= min(len(fetched), limit)
                if not fetched or len(fetched) > limit:
                    raise ValueError('Invalid icon size')
            except (OSError, ValueError, IncompleteRead) as error:
                if isinstance(error, IncompleteRead):
                    self.download_remaining -= min(len(error.partial), limit)
                counts['fetch_failed'] += 1
                continue
            if fetched.startswith(b'\xff\xd8'):
                format_name = 'jpeg'
            elif fetched[:4] == b'RIFF' and fetched[8:12] == b'WEBP':
                format_name = 'webp'
            elif fetched.startswith(b'\x89PNG\r\n\x1a\n'):
                format_name = 'png'
            else:
                counts['invalid_image'] += 1
                continue
            if len(fetched) > MAX_EMBEDDED_ICON:
                resize_limit = min(self.resize_remaining, MAX_EMBEDDED_ICON)
                if resize_limit <= 0:
                    continue
                try:
                    fetched = resize_icon(fetched)
                    if not fetched or len(fetched) > resize_limit:
                        raise ValueError('Invalid resized icon size')
                except Exception:
                    # An optional icon decoder can fail on malformed TV artwork.
                    counts['invalid_image'] += 1
                    continue
                format_name = 'png'
                self.resize_remaining -= len(fetched)
            counts['embedded'] += 1
            return fetched, format_name
        counts['fallback'] += 1
        if not has_uri:
            counts['missing_uri'] += 1
        return data, kind

    def build(self, launchpoints, inputs, installed=None, *, live_tv_remote=None):
        self.icon_deadline = time.monotonic() + ICON_DOWNLOAD_SECONDS
        self.download_remaining = ICON_DOWNLOAD_BUDGET
        self.resize_remaining = RESIZED_ICON_BUDGET
        self._embedded_stock_tuner = False
        self.icon_diagnostics.update({key: 0 for key in self.icon_diagnostics if key not in ('schema', 'status')},
                                     status='reading')
        if not isinstance(launchpoints, list) or not isinstance(inputs, list) or len(launchpoints) > 300 or len(inputs) > 100:
            raise ValueError('Unexpected TV inventory')
        alternatives = {}
        if isinstance(installed, list) and len(installed) <= 300:
            for catalog in (launchpoints, installed):
                seen_sources = set()
                for source in catalog:
                    if not isinstance(source, dict):
                        continue
                    appid = source.get('id')
                    if isinstance(appid, str) and appid not in seen_sources:
                        seen_sources.add(appid)
                        alternatives.setdefault(appid, []).append(source)
            launchpoints = include_tuner(launchpoints, installed)
        apps, seen = [], set()
        for app in launchpoints:
            if not isinstance(app, dict):
                self.icon_diagnostics['skipped_apps'] += 1
                continue
            if app.get('hidden'):
                continue
            appid, title = app.get('id'), app.get('title')
            if not isinstance(appid, str) or not 0 < len(appid) <= 256:
                raise ValueError('Invalid TV application metadata')
            if not isinstance(title, str) or len(title) > 256:
                # The launch point still supplies the ID used by the Helper for routing.
                # Recover the display title only from a matching, bounded source.
                titles = (source.get('title') for source in alternatives.get(appid, ()))
                title = next((candidate for candidate in titles
                              if isinstance(candidate, str) and 0 < len(candidate) <= 256), None)
                if title is None:
                    raise ValueError('Invalid TV application metadata')
                self.icon_diagnostics['skipped_apps'] += 1
            if appid in seen:
                continue
            seen.add(appid)
            self.icon_diagnostics['apps'] += 1
            icon = self.icon(app, alternatives.get(appid, ()), live_tv_remote=live_tv_remote)
            apps.append({'id': appid, 'title': title, 'icon': icon,
                         'iconColor': str(app.get('iconColor') or app.get('bgColor') or '')[:64]})
        if not apps:
            raise ValueError('No usable apps were read from the TV. Installation stopped.')
        devices = []
        for device in inputs:
            if not isinstance(device, dict) or not isinstance(device.get('appId'), str):
                continue
            label = device.get('label') or device.get('id') or device['appId']
            devices.append({'appId': device['appId'][:256], 'label': str(label)[:256]})
        from .package import MAX_INVENTORY_BYTES, connection_marker, inventory_script
        result = {'apps': apps, 'inputs': devices}
        fallback = 'data:image/png;base64,' + base64.b64encode(self.fallback).decode()
        if self._embedded_stock_tuner or self.resize_remaining < RESIZED_ICON_BUDGET:
            result['fallbackIcon'] = fallback
        # The icon strings are ASCII data URLs, without JSON escapes. Count
        # the serialized metadata once, then replace only as many large icons
        # as necessary. Keep all app IDs and leave room for the longer marker.
        metadata = dict(result, apps=[dict(app, icon='') for app in apps])
        size = len(inventory_script(metadata)) + len(connection_marker('developer-mode'))
        size += sum(len(app['icon']) for app in apps)
        for app in sorted(apps, key=lambda row: len(row['icon']), reverse=True):
            if size <= MAX_INVENTORY_BYTES:
                break
            savings = len(app['icon']) - len(fallback)
            if savings <= 0:
                raise ValueError('TV inventory exceeds the 16 MiB package limit')
            size -= savings
            app['icon'] = fallback
            self.icon_diagnostics['embedded'] -= 1
            self.icon_diagnostics['fallback'] += 1
        self.icon_diagnostics['status'] = 'complete'
        return result


class _SSAPDataUnavailable(UserError):
    """A matched method refusal or a response with an unusable payload."""


class SSAP:
    # Keep the complete Helper manifest: older TVs store the last registration's
    # permissions for the key shared by inventory and screen-state clients.
    _HELPER_PERMISSIONS = (
        'READ_APP_STATUS', 'READ_RUNNING_APPS', 'READ_POWER_STATE', 'CONTROL_POWER',
        'READ_INSTALLED_APPS', 'READ_INPUT_DEVICE_LIST', 'CONTROL_INPUT_MEDIA_PLAYBACK',
    )

    def __init__(self, host, directory, progress=print, *, settings_write=False, reuse_only=False,
                 first_pair=False):
        if first_pair and (directory is not None or settings_write or reuse_only):
            raise ValueError('First TV pairing requires a separate registration')
        self.settings_write = settings_write
        self.host, self.directory, self.progress = host, None if first_pair else Path(directory), progress
        self.reuse_only, self.first_pair = reuse_only, first_pair
        self.counter, self.ws, self.key = 0, None, None

    def __enter__(self):
        from websockets.sync.client import connect
        from websockets.exceptions import ConnectionClosed
        if self.first_pair:
            keyfile, key, permissions = None, None, self._HELPER_PERMISSIONS
        else:
            from lgtv import PERMISSIONS
            keyfile = self.directory / ('ssap-settings.json' if self.settings_write else 'ssap.json')
            permissions = ['READ_SETTINGS', 'WRITE_SETTINGS'] if self.settings_write else PERMISSIONS
            saved = json.loads(keyfile.read_text()) if keyfile.exists() else {}
            key = saved.get('key') if isinstance(saved, dict) else None
        if self.reuse_only and not (isinstance(key, str) and 0 < len(key) <= 1024):
            raise UserError('No saved TV remote-control pairing is available.', reason_code='pairing-required')
        payload = {'forcePairing': False,
                   'manifest': {'manifestVersion': 1, 'appVersion': '1.1', 'permissions': permissions}}
        if not self.reuse_only:
            payload['pairingType'] = 'PROMPT'
        if key:
            payload['client-key'] = key
        url = f'wss://{self.host}:3001'
        connect_options = dict(open_timeout=5 if self.reuse_only else 10,
                               max_size=8 * 1024 * 1024, proxy=None)
        if self.first_pair:
            # The on-device caller supplies an address owned by this TV.
            logger = logging.Logger('cytv.local-ssap')
            logger.disabled = True  # WebSocket frame logs would include the issued key and inventory.
            connect_options.update(source_address=(self.host, 0), compression=None, close_timeout=2,
                                   logger=logger)
        try:
            self.ws = connect(url, ssl=tv_context(), **connect_options)
        except (ssl.SSLError, ConnectionResetError):
            # Retry only the TLS connection, before sending any pairing data.
            self.ws = connect(url, ssl=tv_context(compatible=True), **connect_options)
        try:
            self.progress('Checking TV remote-control access…' if self.reuse_only
                          else 'Accept the remote-control pairing request on the TV if shown…')
            registration = 'register_0'
            self.ws.send(json.dumps({'id': registration, 'type': 'register', 'payload': payload}))
            deadline = time.monotonic() + (5 if self.reuse_only else 65)
            prompt_seen = False
            while time.monotonic() < deadline:
                reply = json.loads(self.ws.recv(timeout=max(0.1, deadline - time.monotonic())))
                if not isinstance(reply, dict) or not isinstance(reply.get('payload', {}), dict):
                    raise ValueError('Invalid TV pairing response')
                if self.first_pair and reply.get('id') != registration:
                    continue
                response = reply.get('payload', {})
                if reply.get('type') == 'error' or (self.first_pair and response.get('returnValue') is False):
                    raise TVConnectionError('TV pairing was rejected. Check the on-screen request and local network access.',
                                            reason_code='pairing-rejected')
                if self.reuse_only and response.get('pairingType'):
                    raise UserError('The TV did not accept the saved remote-control pairing.', reason_code='pairing-required')
                if self.first_pair and reply.get('type') == 'response' and response.get('pairingType') == 'PROMPT':
                    prompt_seen = True
                if reply.get('type') == 'registered':
                    registered = response.get('client-key')
                    if (not isinstance(registered, str) or not 0 < len(registered) <= 1024
                            or (self.first_pair and (not prompt_seen or len(registered.encode()) > 1024))):
                        raise ValueError('Invalid TV pairing response')
                    if self.reuse_only:
                        if reply.get('id') != registration or registered != key:
                            raise UserError('The TV did not accept the saved remote-control pairing.', reason_code='pairing-required')
                    elif keyfile is not None:
                        private_write(keyfile, json.dumps({'key': registered}).encode())
                    self.key = registered
                    return self
            raise TVConnectionError('Timed out waiting for the TV pairing request. Keep the TV on and accept it with the remote.',
                                    reason_code='pairing-timeout')
        except ConnectionClosed as exc:
            self.ws.close()
            raise connection_closed(exc) from exc
        except TimeoutError as exc:
            self.ws.close()
            raise TVConnectionError('Timed out waiting for the TV pairing request. Keep the TV on and accept it with the remote.',
                                    reason_code='pairing-timeout') from exc
        except BaseException:
            self.ws.close()
            raise

    def __exit__(self, *args):
        self.ws.close()

    def call(self, uri, payload=None, *, timeout=20):
        from websockets.exceptions import ConnectionClosed
        self.counter += 1
        request = 'cytv_' + str(self.counter)
        try:
            self.ws.send(json.dumps({'id': request, 'type': 'request', 'uri': uri, 'payload': {} if payload is None else payload}))
            deadline = time.monotonic() + timeout
            while time.monotonic() < deadline:
                reply = json.loads(self.ws.recv(timeout=max(0.1, deadline - time.monotonic())))
                if not isinstance(reply, dict):
                    raise UserError('Invalid TV remote-control reply')
                if reply.get('id') != request:
                    continue
                payload = reply.get('payload', {})
                if (reply.get('type') == 'error' or isinstance(payload, dict)
                        and (payload.get('returnValue') is False or payload.get('pairingType'))):
                    error_type = UserError
                    if reply.get('type') == 'error' and payload == {} and reply.get('error') in (
                            '401 insufficient permissions', '404 no such service or method'):
                        error_type = _SSAPDataUnavailable
                    raise error_type('TV permission was denied. Check pairing and run cytv doctor.',
                                     reason_code='ssap-request-rejected' if self.settings_write else 'user-error')
                if reply.get('type', 'response') != 'response':
                    raise UserError('Invalid TV remote-control reply')
                if not isinstance(payload, dict):
                    raise _SSAPDataUnavailable('Invalid TV remote-control reply')
                return payload
            raise UserError('Reading TV applications timed out. Keep the TV on and check the connection.')
        except ConnectionClosed as exc:
            raise connection_closed(exc) from exc
        except TimeoutError as exc:
            raise UserError('Reading TV applications timed out. Keep the TV on and check the connection.') from exc

    def inventory(self, fallback, *, allow_missing_inputs=None, live_tv_remote=None):
        self.icon_diagnostics = {'schema': 1, 'status': 'unavailable'}
        self.inputs_available = None
        launch_points = 'ssap://com.webos.applicationManager/listLaunchPoints'
        points = self.call(launch_points).get('launchPoints')
        input_error = None
        try:
            inputs = self.call('ssap://tv/getExternalInputList').get('devices')
        except _SSAPDataUnavailable as error:
            input_error, inputs = error, None
        inputs_available = isinstance(inputs, list) and len(inputs) <= 100 and (
            not inputs or any(isinstance(item, dict) and isinstance(item.get('appId'), str)
                              and item['appId'] for item in inputs))
        if not inputs_available:
            if not isinstance(points, list) or len(points) > 300:
                raise ValueError('Unexpected TV inventory')
            if allow_missing_inputs is None or not self.key or allow_missing_inputs() is not True:
                if input_error is not None:
                    raise input_error
                raise ValueError('Unexpected TV inventory')
            inputs = []
        # listLaunchPoints can omit the installed broadcast tuner entirely.
        # Unsupported optional discovery must not break the normal inventory.
        try:
            installed = self.call('ssap://com.webos.applicationManager/listApps')
        except (UserError, json.JSONDecodeError, AttributeError) as error:
            # An optional catalog may be unreadable, but the partial inventory
            # requires a session without an unresolved connection/pairing error.
            if (not inputs_available and isinstance(error, UserError)
                    and not isinstance(error, _SSAPDataUnavailable)):
                raise
            installed = None
        apps = installed.get('apps') if isinstance(installed, dict) and installed.get('returnValue') is not False else None
        # Retain only a decision. Hidden entries disappear from the UI inventory.
        from .lightweight import clear_catalog
        self.clear_media_catalogs = clear_catalog(points) and clear_catalog(apps)
        if not inputs_available:
            # A second required read confirms pairing and transport still work
            # after the optional queries. Use the latest application list.
            points = self.call(launch_points).get('launchPoints')
        inventory = Inventory(self.host, fallback)
        self.icon_diagnostics = inventory.icon_diagnostics
        notify = getattr(getattr(self, 'progress', None), 'icon_downloads', None)
        if notify:
            notify(inventory.skip_icons)
        try:
            result = inventory.build(points, inputs, apps, live_tv_remote=live_tv_remote)
        finally:
            if notify:
                notify(None)
        self.inputs_available = inputs_available
        return result
