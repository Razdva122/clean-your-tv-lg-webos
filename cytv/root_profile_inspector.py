"""Read the running Root Home profile over the existing installer connection."""
import http.client
import json
import logging
import re
import time
from urllib.parse import urlsplit

from . import package

_MIB = 1024 * 1024


def _require(condition):
    if not condition:
        raise ValueError('Unverified Home profile')


class _PageMissing(ValueError):
    pass


class _PageChanging(ValueError):
    pass


def _page(entries, app, *, no_root=False, previous=False):
    from .package_identity import HOME
    from .previous_root import HOME as previous_home
    _require(not (no_root and previous))
    expected = HOME if no_root else previous_home if previous else package.ROOT_APP
    _require(app == expected and isinstance(entries, list))
    path = '/media/developer/apps/usr/palm/applications/' + app + '/index.html'
    origins = {'file://' + path, 'file://' + app + '-webos' + path, 'file://' + app + '-webos/index.html'}
    pages = [e for e in entries if isinstance(e, dict) and e.get('type') == 'page' and e.get('url') in origins]
    if not pages:
        raise _PageMissing()
    _require(len(pages) == 1)
    page = pages[0]
    url = urlsplit(page['webSocketDebuggerUrl'])
    _require(url.scheme == 'ws' and url.port in (None, 9998) and not (url.query or url.fragment or url.username or url.password)
             and re.fullmatch(r'/devtools/page/[A-Za-z0-9_-]{1,128}', url.path))
    # The advertised hostname is never dialed. Both channels terminate at TV loopback.
    return page['url'], url.path


def _channel(installer):
    transport = installer.remote.client.get_transport()
    _require(transport and transport.is_active() and transport.is_authenticated())

    return transport.open_channel('direct-tcpip', ('127.0.0.1', 9998), ('127.0.0.1', 0), timeout=5)


def _target(installer, app, *, no_root=False):
    with _channel(installer) as catalog:
        catalog.settimeout(5)
        catalog.sendall(b'GET /json/list HTTP/1.1\r\nHost: localhost:9998\r\nConnection: close\r\n\r\n')
        with http.client.HTTPResponse(catalog) as reply:
            reply.begin()
            _require(reply.status == 200)
            raw = reply.read(_MIB + 1)
        _require(len(raw) <= _MIB)
        return _page(json.loads(raw), app, no_root=no_root,
                     previous=getattr(installer, '_previous_root_update', False) is True)


def _call_home_function(installer, app, function, arguments, *, no_root=False):
    from websockets.client import ClientProtocol
    from websockets.sync.client import ClientConnection
    from websockets.uri import parse_uri

    origin, path = _target(installer, app, no_root=no_root)
    with _channel(installer) as connection:
        # Debug-level WebSocket frame logging would include private profile bytes.
        private_logger = logging.Logger('cytv.private-profile', level=logging.CRITICAL + 1)
        protocol = ClientProtocol(parse_uri('ws://127.0.0.1:9998' + path), max_size=16 * _MIB,
                                  logger=private_logger)
        ws = ClientConnection(connection, protocol, ping_interval=None, close_timeout=1, max_queue=4)
        ws.handshake(timeout=5)
        with ws:
            def answer(request):
                ws.send(json.dumps(request, ensure_ascii=False, separators=(',', ':')))
                deadline = time.monotonic() + 30
                while time.monotonic() < deadline:
                    msg = json.loads(ws.recv(timeout=max(.01, deadline - time.monotonic())))
                    if msg.get('id') == request['id']:
                        error = msg.get('error', {})
                        if isinstance(error, dict) and error.get('message') in (
                            'Cannot find context with specified id', 'Could not find object with given id',
                            'Inspected target navigated or closed', 'Execution context was destroyed.'):
                            raise _PageChanging()
                        result = msg.get('result', {})
                        if 'exceptionDetails' in result:
                            raise ValueError('Home profile operation refused')
                        _require('result' in result)
                        return result['result']
                raise TimeoutError()

            # Bind a specific main-world window so navigation invalidates the call.
            window = answer({'id': 1, 'method': 'Runtime.evaluate', 'params': {'expression': 'window'}})
            _require(window.get('className') == 'Window' and isinstance(window.get('objectId'), str))
            arguments = list(arguments)
            arguments[0] = {**arguments[0], 'origin': origin}
            result = answer({'id': 2, 'method': 'Runtime.callFunctionOn', 'params': {
                'objectId': window['objectId'], 'functionDeclaration': function, 'returnByValue': True,
                'awaitPromise': True, 'arguments': [{'value': value} for value in arguments]}})
            return result['value']
