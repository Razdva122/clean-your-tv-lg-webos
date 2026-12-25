"""Copy a generation-2 Home profile through its existing LG web-app inspector.

All communications use the installer's authenticated SSH transport. Renderer operations use fixed installer functions. Arguments are CDP data values.
"""
import hashlib
import http.client
import json
import logging
import re
import time
from urllib.parse import urlsplit

from . import package
from .errors import UserError
from .operations import HOME

_VARIANTS = {'1920x1080': 'launcher.ipk', '1280x720': 'launcher-720p.ipk'}
_VERSION = re.compile(r'(?:0|[1-9][0-9]{0,3})(?:\.(?:0|[1-9][0-9]{0,3})){2}')
_MIB = 1024 * 1024
_LOCAL = {'tvhome.' + name for name in (
    'clockFormat', 'columns.v1', 'inputs.preview.v1', 'installer.settings.v1', 'language', 'layout',
    'name', 'no-root-connection.v1', 'order', 'theme.choice.v1', 'usage.v1',
    'wallpaper.preferences.v1', 'weather.v1')}
# Pin the reviewed profile readers and writers across the migration.
_COMMON = {'browser-profile.js': '7c7545102c50451c70c317f7aab383d0c96bad7a33060685e386a97fb78da78b',
           'screensaver-config.js': 'b43c38c5014e8ed78a84801f964783ed5d0fe20e3dddb5ae980de8110bdc9ad9',
           'user-data.js': 'c591af019c7f9e93045827daf240eebf27cdfbc3ba5d5d6ac1d285b7f2436d39',
           'wallpaper-library.js': '674f64079b574aec02a15560029f65d0ac98c120357f6937d7c1260019db3226'}
# Keep the previous pair for archived packages. Admit the updated readers
# together so a mixed set cannot pass as a reviewed migration target.
_CURRENT = dict(_COMMON, **{
    'browser-profile.js': '87fb9954f55ddcf12fbc778f72d85eb013dc63a5f18558772239679a940925c6',
    'user-data.js': 'b90116a492451f7e0d6dd2b4670d8e09190a9ea432ace81ee92c5f2fc59d428e',
})
# The bundled video selectors now also support 1080p-only media. Profile
# serialization is unchanged. Accept the new selectors only as a reviewed pair.
_MEDIA_READERS = dict(_CURRENT, **{
    'screensaver-config.js': '54186a6c92d66fe199e7dd90a5f7435147287b7fb97669d6056e2f79a220b401',
    'wallpaper-library.js': '20a5866a8422e30ef2931f1685796c6ecfcdb9fe06457f3e2a4ec63ad4a3358d',
})
# Hungarian adds one language to the preference list. Keep the rest of the
# reviewed media reader set intact, including for previously shipped packages.
_HUNGARIAN_READERS = dict(_MEDIA_READERS, **{
    'user-data.js': '02052870c2e4679e8a530c83295b6d19fe6c6952b41b071f32cc57991da1febd',
})
# The later build changes quota error reporting for installing a theme.
# Both use the same IndexedDB schema, readProfileRecords and replaceProfileRecords.
_THEME_STORES = {'8eac2cf2d38eb2beae515aa4309d93cde10559e0148edd1be02dd2fd1dc5e2a2',
                 'f47bdc3c981e978cec0257bf39268e573faec4e394215b5c25186d4f4b2e7300'}
# The bundled appearance reader changed; the profile envelope and its checks did not.
_THEME_DATA = {'532c53e090b4a901997cc65bc026fa7d27d71c19041491f76f322b86b2d1aaba',
               'b9add7d29e3c71b6370e89aabbbb8e8e27a57e520bc126c36c8187bc81247359'}
_PROFILE_BOOTSTRAPS = {'110fde1ae4fc57b3f2b5741a2ea9585bc3944ea547d983c1efbc119ca494977a',
                       'c3d8ac6db1b4f1c698165e82be1cf5b15002fb180d34bc6c275e0f0cbd3c09fa',
                       '9e5026fee2ea227793759e5c58adad28f8d37332a5b06ff73e2a6194e00054d5'}
_PERSONAL_WALLPAPERS = {'0a9ccd8589da952be6fd3d92ef815aec06cc7c1c27362443c650e00212cb56c2',
                        '3aec08716c64e97a9453e6f7a8303e5657dff586936261a25fa746f56efed4a1'}
# Personal wallpapers now use ThemeData.decodedImageMatches. Pin the compiled
# scripts together for the current reader set. The stored profile is unchanged.
_REDUCED_POSTER_READERS = (
    'd8038e073308ae1932cacd4bf72618cc5b26984238a5dea2bd6fe08dd434941d',
    'd350009c727ae1f02af0ab88df7fe60ddffb4a27cd92d2bcad586c8520cd41e3',
)

_CAPTURE_ERROR = ('The installer could not verify a complete Home and screensaver backup for this migration.')
_DATA_ERROR = 'The saved Home and screensaver profile could not be verified. Keep the original installation and recovery data.'
_RESTORE_ERROR = 'The restored Home and screensaver settings could not be verified. Keep the recovery data and resume the migration.'


def _require(condition):
    if not condition:
        raise ValueError('Unverified Home profile')


def _verify_poster_readers(readers, theme_data, wallpaper):
    if (theme_data, wallpaper) == _REDUCED_POSTER_READERS:
        _require(readers == _HUNGARIAN_READERS)
        return
    _require(theme_data in _THEME_DATA)
    if readers != _COMMON:
        _require(wallpaper == '00981de7a00f6808400b7baf6546f53005c7d396d22edf9593e6b2e73c534f4a')
    else:
        _require(wallpaper in _PERSONAL_WALLPAPERS)


def _target(installer, resolution):
    _require(installer.profile['edition'] == 'no-root')
    name = _VARIANTS[resolution]
    path = installer.payload / name
    _require(path.is_file() and not path.is_symlink())
    raw = path.read_bytes()
    _require(hashlib.sha256(raw).hexdigest() == installer.manifest['files'][name])
    files = package.data_files(raw)
    prefix = 'usr/palm/applications/' + HOME + '/'
    info = json.loads(files[prefix + 'appinfo.json'])
    _require(info['id'] == HOME and info['main'] == 'index.html' and info['type'] == 'web'
             and info['cytvProductGeneration'] == 2 and info['resolution'] == resolution)
    readers = {name: hashlib.sha256(files[prefix + name]).hexdigest() for name in _COMMON}
    _require(readers in (_COMMON, _CURRENT, _MEDIA_READERS, _HUNGARIAN_READERS))
    _require(hashlib.sha256(files[prefix + 'theme-store.js']).hexdigest() in _THEME_STORES)
    _require(hashlib.sha256(files[prefix + 'profile-bootstrap.js']).hexdigest() in _PROFILE_BOOTSTRAPS)
    theme_data = hashlib.sha256(files[prefix + 'theme-data.js']).hexdigest()
    wallpaper = hashlib.sha256(files[prefix + 'personal-wallpaper.js']).hexdigest()
    _verify_poster_readers(readers, theme_data, wallpaper)
    engine = info.get('themeEngineVersion', info['version'])
    _require(_VERSION.fullmatch(info['version']) and _VERSION.fullmatch(engine))
    return info['version'], engine


def _installed(installer):
    app = HOME
    _require(installer.profile['edition'] == 'no-root')
    response = installer.remote.luna('com.webos.applicationManager/getAppInfo', {'id': app}, timeout=5)
    info = response['appInfo']
    folder = '/media/developer/apps/usr/palm/applications/' + app
    _require(response.get('returnValue') is True and response.get('appId', app) == app and
             info.get('id') == app and info.get('folderPath') in (folder, folder + '/') and
             _VERSION.fullmatch(info['version']))
    return info['version']


class _CaptureLimit(ValueError):
    pass


class _PageMissing(ValueError):
    pass


class _PageChanging(ValueError):
    pass


def _page(entries, app):
    _require(app in (HOME, package.ROOT_APP) and isinstance(entries, list))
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


# No user-provided code, method names, service addresses, storage keys or paths.
_FUNCTION = r"""async function(operation, table, saved) {
  'use strict';
  function requireValue(ok) { if (!ok) throw Error('Profile unavailable'); }

  requireValue(location.href === table.origin && window.top === window && table.app === 'com.gathin.tvhome');
  if (operation === 'ready' && window.RootLauncherRendered !== true) return false;
  requireValue(window.RootLauncherRendered === true &&
    window.CYTVProductGeneration === 2 && !window.ROOT_VERSION);
  var info = JSON.parse(ThemeData.decode(await ThemeData.request('appinfo.json', 65536, true)));
  requireValue(info.id === table.app && info.version === table.version && info.type === 'web' &&
    info.main === 'index.html' && info.cytvProductGeneration === 2 && info.resolution === table.resolution);
  var data = window.HomeData;
  requireValue(data && typeof data.validate === 'function' && window.HomeBrowserProfile &&
    typeof HomeBrowserProfile.restore === 'function' && typeof HomeBrowserProfile.capture === 'function' &&
    data.key === 'tvhome.profile.v1');
  var navigation = window.performance && window.performance.timing && window.performance.timing.navigationStart;
  requireValue(typeof navigation === 'number' && navigation > 0);
  if (operation === 'ready') return navigation;
  function samePreferences(a, b) {
    if (a === b) return true;
    if (!a || !b || typeof a !== 'object' || typeof b !== 'object' || Array.isArray(a) || Array.isArray(b))
      return false;
    var keys = Object.keys(a);
    return keys.length === Object.keys(b).length && keys.every(function(key) {
      return Object.prototype.hasOwnProperty.call(b, key) && samePreferences(a[key], b[key]);
    });
  }
  function saver(write) {
    var address = 'luna://com.gathin.tvhome.renewal/';
    return new Promise(function(resolve, reject) {
      var bridge = new PalmServiceBridge();
      var timer = setTimeout(function(){bridge.cancel(); reject(Error('Screensaver unavailable'));}, 5000);
      bridge.onservicecallback = function(raw) {
        clearTimeout(timer);
        try {
          requireValue(typeof raw === 'string' && raw.length <= 16384);
          var reply = JSON.parse(raw);
          // available describes playback on this TV. The service reports the
          // saved preferences and the result of the write independently.
          requireValue(reply.returnValue === true && typeof reply.available === 'boolean' &&
            reply.state && typeof reply.state === 'object' && !Array.isArray(reply.state));
          if (write) requireValue(samePreferences(write, reply.state));
          resolve(reply.state);
        } catch (error) {reject(error);}
        finally {bridge.cancel();}
      };
      bridge.call(address + (write ? 'screensaverConfigure' : 'screensaverStatus'), JSON.stringify(write || {}));
    });
  }
  if (operation === 'restore') {
    var home = data.validate(saved.home);
    await HomeBrowserProfile.restore(saved.browser);
    var raw = JSON.stringify(home);
    localStorage.setItem(data.key, raw);
    requireValue(localStorage.getItem(data.key) === raw);
    await saver(saved.screensaver);
    // Force startup to read persisted inventory, config and browser stores.
    setTimeout(function(){location.reload();}, 100);
    return navigation;
  }
  requireValue(operation === 'capture');
  var state = await HomeBrowserProfile.capture();
  state.themes.forEach(function(item){
    var pack = ThemeData.unpackEnvelope({schemaVersion:1, descriptor:item.descriptor, files:item.files}, table.theme);
    requireValue(pack.digest === item.digest);
  });
  var owner = await new Promise(function(resolve,reject){
    HomeProfile.capture(function(err,value){if(err)reject(err);else resolve(value);});
  });
  // Renewal history and credentials belong to the service, outside this capsule.
  delete owner.renewal;
  function only(value, names) {
    return !!value && typeof value === 'object' && !Array.isArray(value) &&
      Object.keys(value).every(function(key){return names.indexOf(key) >= 0;});
  }
  requireValue(only(owner, ['schema','inventory','config','settings']) &&
    only(owner.config, ['columns','dockApps','hiddenApps','liveTvApp']) &&
    only(owner.settings, ['tvhome.order','tvhome.language','tvhome.layout']) &&
    only(owner.inventory, ['apps','inputs']) &&
    owner.inventory.apps.every(function(row){return only(row, ['id','icon','title','iconColor']);}) &&
    owner.inventory.inputs.every(function(row){return only(row, ['appId','label']);}));
  var settings = await saver(null);
  requireValue(only(settings, ['enabled','scope','mode','assetId','clockOverlay','clock','quality','idleTimeoutMs']) &&
    (!settings.clock || only(settings.clock, ['hour12','locale'])));
  requireValue(settings.assetId !== 'personal-photo' && settings.assetId !== 'personal-video' ||
    state.wallpapers.some(function(record){return record.key === 'library:' + settings.mode;}));
  return {home:data.validate(owner), browser:state, screensaver:settings};
}"""


def _home_operation(installer, operation, version, resolution, theme_version, saved=None):
    _require(installer.profile['edition'] == 'no-root')
    _require(operation in ('ready', 'capture', 'restore') and (saved is None) == (operation != 'restore'))
    table = {'app': HOME, 'version': version, 'resolution': resolution, 'theme': theme_version}
    return _call_home_function(installer, HOME, _FUNCTION, [operation, table, saved], context_index=1)


def _call_home_function(installer, app, function, arguments, *, context_index=0):
    from websockets.client import ClientProtocol
    from websockets.sync.client import ClientConnection
    from websockets.uri import parse_uri

    transport = installer.remote.client.get_transport()
    _require(transport and transport.is_active() and transport.is_authenticated())

    def channel():
        return transport.open_channel('direct-tcpip', ('127.0.0.1', 9998), ('127.0.0.1', 0), timeout=5)

    with channel() as catalog:
        catalog.settimeout(5)
        catalog.sendall(b'GET /json/list HTTP/1.1\r\nHost: localhost:9998\r\nConnection: close\r\n\r\n')
        with http.client.HTTPResponse(catalog) as reply:
            reply.begin()
            _require(reply.status == 200)
            raw = reply.read(_MIB + 1)
        _require(len(raw) <= _MIB)
        origin, path = _page(json.loads(raw), app)
    with channel() as connection:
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
                            # Translate only the two bounded, known CYTV capture refusals.
                            error = result['exceptionDetails'].get('exception', {}).get('description', '')
                            first = error.splitlines()[0] if isinstance(error, str) and error else ''
                            if first == 'Error: Finish or cancel your theme preview before updating.':
                                raise _CaptureLimit('Finish or cancel the theme preview in Home and try again.')
                            if first.startswith('Error: The backup is too large.'):
                                raise _CaptureLimit('The Home theme and wallpaper backup exceeds its size limit. The original installation was kept.')
                            raise ValueError('Home profile operation refused')
                        _require('result' in result)
                        return result['result']
                raise TimeoutError()

            # Bind a specific main-world window so navigation invalidates the call.
            window = answer({'id': 1, 'method': 'Runtime.evaluate', 'params': {'expression': 'window'}})
            _require(window.get('className') == 'Window' and isinstance(window.get('objectId'), str))
            arguments = list(arguments)
            arguments[context_index] = {**arguments[context_index], 'origin': origin}
            result = answer({'id': 2, 'method': 'Runtime.callFunctionOn', 'params': {
                'objectId': window['objectId'], 'functionDeclaration': function, 'returnByValue': True,
                'awaitPromise': True, 'arguments': [{'value': value} for value in arguments]}})
            return result['value']


def _bounded(value, maximum):
    return len(json.dumps(value, allow_nan=False, ensure_ascii=False, separators=(',', ':')).encode()) <= maximum


def _state(backup):
    home, browser, saver = (backup[k] for k in ('home', 'browser', 'screensaver'))
    _require(set(home) == {'schema','inventory','config','settings'} and type(home['schema']) is int and home['schema'] == 1
             and _bounded(home, 4 * _MIB))
    _require(set(home['inventory']) == {'apps','inputs'} and isinstance(home['inventory']['apps'],list)
             and len(home['inventory']['apps']) <= 200 and isinstance(home['inventory']['inputs'],list)
             and len(home['inventory']['inputs']) <= 100)
    for row in home['inventory']['apps']:
        _require({'id','icon','title'} <= set(row) <= {'id','icon','title','iconColor'})
    for row in home['inventory']['inputs']:
        _require(set(row) == {'appId','label'})
    _require({'columns','dockApps','hiddenApps'} <= set(home['config']) <= {'columns','dockApps','hiddenApps','liveTvApp'})
    _require(set(home['settings']) <= {'tvhome.layout','tvhome.order','tvhome.language'})
    _require(set(browser) == {'schema','local','themes','wallpapers'} and type(browser['schema']) is int and browser['schema'] == 1
             and _bounded(dict(browser, themes=[]), 3 * _MIB)
             and _bounded(browser['themes'], 6 * _MIB) and set(browser['local']) <= _LOCAL
             and all(isinstance(v,str) for v in browser['local'].values()))
    for name, key in [('themes','digest'),('wallpapers','key')]:
        records = browser[name]
        _require(isinstance(records,list) and len(records) <= 8)
        ids = [r[key] for r in records]
        _require(all(isinstance(i,str) for i in ids) and ids == sorted(set(ids)))
    _require(all(set(t) == {'digest','descriptor','files'} for t in browser['themes']))
    _require(all(set(w) == {'key','value'} for w in browser['wallpapers']))
    fields = {'assetId','enabled','idleTimeoutMs','mode','scope','clockOverlay','quality'}
    _require(set(saver) in (fields, fields | {'clock'}) and saver['scope'] in ('cytv','global')
             and type(saver['enabled']) is bool and type(saver['clockOverlay']) is bool
             and saver['mode'] in ('ambient','clock','photo','video') and type(saver['idleTimeoutMs']) is int
             and 30000 <= saver['idleTimeoutMs'] <= 1800000 and saver['quality'] in ('auto','4k','1080p','image')
             and isinstance(saver['assetId'],str) and re.fullmatch('[A-Za-z0-9_-]{0,128}', saver['assetId']))
    for key in ('tvhome.layout', 'tvhome.language', 'tvhome.order'):
        _require(home['settings'].get(key) == browser['local'].get(key))
    if saver['assetId'] in ('personal-photo', 'personal-video'):
        records = {r['key']: r['value'] for r in browser['wallpapers']}
        media = records.get('library:' + saver['mode'])
        _require(isinstance(media, str) and media.startswith('media:') and media in records)
    if 'clock' in saver:
        clock = saver['clock']
        _require(set(clock) == {'hour12','locale'} and type(clock['hour12']) is bool
                 and re.fullmatch('[a-z]{2,3}(?:-[A-Z][a-z]{3}|-[A-Z]{2})?', clock['locale']))


def verify_backup(installer, backup):
    try:
        _require(set(backup) == {'schema','edition','source','target','resolution','home','browser','screensaver'}
                 and type(backup['schema']) is int and backup['schema'] == 1 and
                 installer.profile['edition'] == backup['edition'] == 'no-root' and _VERSION.fullmatch(backup['source']))
        _require(_target(installer, backup['resolution'])[0] == backup['target'])
        _state(backup)
    except (ValueError, TypeError, KeyError, OSError, AttributeError, RecursionError):
        raise UserError(_DATA_ERROR, reason_code='unsupported-operation') from None


def _capture(installer, source, resolution, target, engine):
    data = _home_operation(installer, 'capture', source, resolution, engine)
    _require(set(data) == {'home','browser','screensaver'})
    data['browser']['themes'].sort(key=lambda t: t['digest'])
    data['browser']['wallpapers'].sort(key=lambda w: w['key'])
    result = dict(data, schema=1, edition=installer.profile['edition'], source=source, target=target, resolution=resolution)
    _state(result)
    return result


def _ready(installer, version, resolution, engine, *, previous_navigation=None):
    """Open exactly the verified Home if it has no running page, then await startup."""
    launched = False
    deadline = time.monotonic() + 15
    while time.monotonic() < deadline:
        try:
            navigation = _home_operation(installer, 'ready', version, resolution, engine)
            if type(navigation) is int and navigation > 0 and navigation != previous_navigation:
                return
        except _PageChanging:
            pass
        except (_PageMissing, OSError):
            if not launched and previous_navigation is None:
                _require(_installed(installer) == version)
                reply = installer.remote.luna('com.webos.applicationManager/launch', {'id': HOME}, timeout=5)
                _require(reply.get('returnValue') is True)
                launched = True
        time.sleep(.4)
    raise ValueError('Home did not become ready')


def capture(installer):
    try:
        installer.select_graphics()
        resolution = installer.tv_info['graphics_resolution']
        target, engine = _target(installer, resolution)
        source = _installed(installer)
        _ready(installer, source, resolution, engine)
        return _capture(installer, source, resolution, target, engine)
    except _CaptureLimit as error:
        raise UserError(str(error), reason_code='unsupported-operation') from None
    except Exception:
        # Never propagate inspector replies, addresses, profile or credential text.
        raise UserError(_CAPTURE_ERROR, reason_code='unsupported-operation') from None


def matches(installer, backup):
    verify_backup(installer, backup)
    try:
        version = _installed(installer)
        _require(version in (backup['source'], backup['target']))
        target, engine = _target(installer, backup['resolution'])
        _ready(installer, version, backup['resolution'], engine)
        current = _capture(installer, version, backup['resolution'], target, engine)
        return all(current[k] == backup[k] for k in ('home','browser','screensaver'))
    except Exception:
        raise UserError(_CAPTURE_ERROR, reason_code='unsupported-operation') from None


def restore(installer, backup):
    verify_backup(installer, backup)
    try:
        resolution = backup['resolution']
        target, engine = _target(installer, resolution)
        _require(_installed(installer) == target)
        _ready(installer, target, resolution, engine)
        # A previous interrupted restore may leave references temporarily missing.
        # Reapply only to this authenticated fresh target, using the original capsule.
        try:
            if matches(installer, backup):
                return
        except UserError:
            pass
        saved = {key: backup[key] for key in ('home', 'browser', 'screensaver')}
        navigation = _home_operation(installer, 'restore', target, resolution, engine, saved)
        _require(type(navigation) is int and navigation > 0)
        _ready(installer, target, resolution, engine, previous_navigation=navigation)
        if matches(installer, backup):
            return
    except Exception:
        pass
    raise UserError(_RESTORE_ERROR, reason_code='pending-operation') from None
