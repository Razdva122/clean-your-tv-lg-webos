"""Host-only checks for the service-free companions in direct Root QA packages."""
import hashlib
import json
from pathlib import PurePosixPath
import re

PARENT = 'usr/palm/applications/com.cleanyourtv.root.preview/'
RIBBON_ID = 'com.cleanyourtv.root.ribbon.popup'
RIBBON_PERMISSIONS = ['application.launcher', 'network.query']
APP_FIELDS = frozenset('id version vendor type main title icon largeIcon bgColor iconColor resolution '
                       'disableBackHistoryAPI defaultWindowType transparent noSplashOnLaunch spinnerOnLaunch '
                       'requiredACG supportGIP needNetworkToLaunchOnBoot titleVisible systemUpdateProtocol '
                       'themeEngineVersion visible handlesRelaunch keepAlive'.split())
LEGACY_ROUTING_FILES = {'ribbon-card.js', 'ribbon-home-entry.js'}
ROUTING_FILES = LEGACY_ROUTING_FILES | {'root-window.js'}
# The previous wire-3 projection and the exact projection with the shared
# Page Visibility adapter, before and after the catalogue's Minimal moved back to
# its original repository. The IPK binds the contents of every inventory.
RIBBON_NAMES_SHA256 = {
    152: {'c772ea5202fc7c2389fcf362c1f5f374fb2ac4d8be0dc3f0cd99fe820c4f6c58'},
    153: {'2eeb7c775930f2433230e84c83b0e9bea22a34b12c1421017d8eaa51fef7d686',
          'f4be8a01dcd61c7dcbe7aefb7981579965663c95897dc81e7064d4ca3164c892'},
}
RIBBON_OWN_FILES = {'app.js', 'appinfo.json', 'builtin-theme-files.json', 'builtin-themes.json',
                    'index.html', 'ribbon-popup.js', 'themes/ribbon/cytv-theme.json'}
CLOSED_RIBBON_PAGE = (b'<!DOCTYPE html><html><head>'
                      b'<meta charset="utf-8"><title>Ribbon</title>'
                      b'<script src="ribbon-popup.js"></script></head><body>\n</body></html>')


def known_names(mapping, screensaver_names):
    if screensaver_names is not None:
        return set(mapping) == screensaver_names
    expected = RIBBON_NAMES_SHA256.get(len(mapping))
    if not expected or any(not re.fullmatch(r'[A-Za-z0-9_./-]+', name) for name in mapping):
        return False
    return hashlib.sha256('\n'.join(sorted(mapping)).encode('ascii')).hexdigest() in expected


def object_from(raw):
    def unique(pairs):
        result = dict(pairs)
        if len(result) != len(pairs):
            raise ValueError('Duplicate direct QA JSON field')
        return result

    if len(raw) > 65536:
        raise ValueError('Oversized direct QA metadata')
    value = json.loads(raw, object_pairs_hook=unique)
    if not isinstance(value, dict):
        raise ValueError('Invalid direct QA JSON object')
    return value


def inspect_recipe(data, slug, names):
    directory = PARENT + slug + '-companion/'
    manifest = directory + 'manifest.json'
    owned = {path for path in data if path.startswith(directory)}
    if not owned:
        return None
    if manifest not in owned:
        raise ValueError('Orphan companion resources')
    spec = object_from(data[manifest])
    mapping = spec.get('files')
    if (set(spec) != {'schema', 'version', 'files'} or type(spec['schema']) is not int
            or spec['schema'] != 1 or not isinstance(spec['version'], str)
            or not re.fullmatch(r'[0-9]{1,4}\.[0-9]{1,4}\.[0-9]{1,4}', spec['version'])
            or not isinstance(mapping, dict) or not known_names(mapping, names)):
        raise ValueError('Incomplete or unexpected companion inventory')
    for name, source in mapping.items():
        if not isinstance(source, str) or not source.startswith(PARENT) or not data.get(source):
            raise ValueError('Missing or foreign companion resource')
        local = source[len(PARENT):]
        if (PurePosixPath(local).parts[0].endswith('-companion')
                and source != directory + 'files/' + name):
            raise ValueError('Unexpected private companion resource')
        if slug == 'screensaver' and source != directory + 'files/' + name:
            # The builder deduplicates common polyfills, settings and theme media.
            # An unrelated Root script cannot stand in for a projected script.
            shared = local == name or (name == 'settings.js' and local == 'screensaver-config.js')
            media = (name.startswith('backgrounds/') and local.startswith(('themes/', 'theme-catalog/'))
                     and PurePosixPath(name).suffix == PurePosixPath(local).suffix)
            if not (shared or media):
                raise ValueError('Unexpected Screensaver source alias')
        if slug == 'ribbon':
            expected = (directory + 'files/' if name in RIBBON_OWN_FILES else PARENT) + name
            if source != expected:
                raise ValueError('Ribbon resource does not match the Root application path')
    if owned - {manifest} != {source for source in mapping.values() if source.startswith(directory)}:
        raise ValueError('Unmapped companion resources')
    return spec, object_from(data[mapping['appinfo.json']])


def validate(data, wire, screensaver_names):
    assets = {name[len(PARENT):] for name in data if name.startswith(PARENT)}
    if wire != 3:
        # Keep the existing Screensaver projection for earlier protocols. Its
        # authenticated resource aliases may differ from the wire-3 recipe.
        saver = 'screensaver-companion/manifest.json' in assets
        if (saver != (wire == 2) or assets & ROUTING_FILES
                or any(n.startswith('ribbon-companion/') for n in assets)
                or (not saver and any(n.startswith('screensaver-companion/') for n in assets))):
            raise ValueError('Direct Root companion protocol mismatch')
        if saver:
            directory = PARENT + 'screensaver-companion/'
            manifest = directory + 'manifest.json'
            mapped = set(object_from(data[manifest])['files'].values())
            if any(path not in mapped for path in data if path.startswith(directory) and path != manifest):
                raise ValueError('Unmapped Screensaver resources')
        return
    screensaver = inspect_recipe(data, 'screensaver', screensaver_names)
    ribbon = inspect_recipe(data, 'ribbon', None)
    if screensaver is None or ribbon is None:
        raise ValueError('Direct Root wire 3 requires both companions')
    root = object_from(data[PARENT + 'appinfo.json'])
    root_route = assets & ROUTING_FILES
    legacy = root.get('defaultWindowType') == 'card' and root_route == LEGACY_ROUTING_FILES
    single = (root.get('defaultWindowType') == 'popup' and root.get('transparent') is True
              and root.get('keepAlive') is True and root_route == {'root-window.js'}
              and b'<script src="root-window.js">' in data.get(PARENT + 'index.html', b''))
    if (type(root.get('cytvProductGeneration', 1)) is not int or root.get('cytvProductGeneration', 1) != 1
            or not (legacy or single) or root.get('handlesRelaunch') is not True):
        raise ValueError('Unexpected wire-3 Root parent')
    for item in (screensaver, ribbon):
        spec, info = item
        # The existing Root reader checks Screensaver's fixed identity and ACG;
        # also close its appinfo shape before accepting the new protocol.
        if (set(info) - APP_FIELDS or info.get('version') != spec['version']
                or info.get('resolution') != '1920x1080' or info.get('visible') is not False
                or info.get('type') != 'web' or info.get('main') != 'index.html'
                or info.get('defaultWindowType') != 'popup' or not isinstance(info.get('icon'), str)
                or info['icon'] not in spec['files']):
            raise ValueError('Unexpected companion application metadata')
    saver_info = screensaver[1]
    if saver_info.get('icon') != 'icon.png' or saver_info.get('requiredACG', []) != []:
        raise ValueError('Unexpected Screensaver permissions or icon')
    spec, info = ribbon
    # The on-TV projector overlays every parent icons/ file after reading the
    # recipe. A generic direct artifact must retain the reviewed projection.
    for name in assets:
        if name.startswith('icons/') and spec['files'].get(name) != PARENT + name:
            raise ValueError('Unapproved projected Ribbon icon')
    if (info.get('id') != RIBBON_ID or info.get('version') != root['version']
            or info.get('resolution') != root.get('resolution') or info.get('transparent') is not True
            or info.get('handlesRelaunch') is not True or info.get('keepAlive') is not True
            or info.get('requiredACG') != RIBBON_PERMISSIONS or info.get('icon') != 'home-root-icon.png'
            or info.get('largeIcon') != 'home-root-largeIcon.png'
            or not all(data.get(PARENT + name) for name in root_route)):
        raise ValueError('Ribbon does not match its authenticated Root Home')
    if single:
        page = data[spec['files']['index.html']]
        script = data[spec['files']['ribbon-popup.js']]
        if page != CLOSED_RIBBON_PAGE or script != b'window.close();\n':
            raise ValueError('Single-window Root requires an inert Ribbon companion')
