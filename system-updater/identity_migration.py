"""Offline rehearsal for changing webOS app IDs. Excluded from TV bundles.

Input is an already authorized snapshot from the old Home origin. A matching
inventory alone cannot establish ownership or authorize installation.
"""
from dataclasses import dataclass, field
import json

from .core import IDENTITIES, validate_profile
from .support.store import encode
from homebrew import pair_identity as pair
from cytv import package_identity as ids
from homebrew.transition.root import INSTALLER, ORIGINAL


# A source family is exclusive. Never combine two profiles or overlay a
# desktop-managed package on an existing standalone Home with the same ID.
DESKTOP = {pair.OLD_HOME: pair.CLEAN_HOME, pair.OLD_HELPER: pair.CLEAN_HELPER}
STANDALONE = {pair.HOME: pair.CLEAN_HOME, pair.HELPER: pair.CLEAN_HELPER}
ROOT = {IDENTITIES['root']: ids.ROOT_HOME}
COMPANIONS = {
    'desktop': {'com.gathin.tvhome.ribbon': ids.HOME_RIBBON,
                'com.cleanyourtv.screensaver': ids.SCREENSAVER,
                ORIGINAL: INSTALLER},
    'standalone': {'io.github.razdva122.cytvdesktopsetup': pair.CLEAN_SETUP},
    'root': {ORIGINAL: INSTALLER, 'com.cleanyourtv.screensaver': ids.SCREENSAVER},
}
FAMILIES = {'desktop': DESKTOP, 'standalone': STANDALONE, 'root': ROOT}
RESERVED = ('click.cytv.', 'io.github.razdva122.cytv', 'com.cleanyourtv.',
            pair.OLD_HOME + '.', pair.OLD_HELPER + '.')


def _mapping(family, installed):
    required = FAMILIES.get(family)
    if not required or not isinstance(installed, (tuple, list)):
        raise ValueError('Expected source family and package inventory')
    if any(not isinstance(item, str) or not item or item.strip() != item for item in installed):
        raise ValueError('Invalid package identity')
    present = set(installed)
    if len(present) != len(installed) or not required.keys() <= present:
        raise ValueError('Incomplete or ambiguous source')
    allowed = {**required, **COMPANIONS[family]}
    for item in present - allowed.keys():
        if item.startswith(RESERVED) or item in DESKTOP:
            raise ValueError('Conflicting or unsupported package ownership')
    return {old: new for old, new in allowed.items() if old in present}


def _unique(values):
    if any(not isinstance(key, str) or not key for key in values) or len(set(values)) != len(values):
        raise ValueError('Ambiguous profile identities')
    return values


def _object(pairs):
    _unique([key for key, _ in pairs])
    return dict(pairs)


def _rewrite_local(state, rename):
    # These are JSON strings within the profile. Never rewrite titles, icon
    # bytes, user text, media or arbitrary substrings inside a stored value.
    for key in ('tvhome.order', 'tvhome.layout', 'tvhome.usage.v1'):
        if key not in state:
            continue
        data = json.loads(state[key], object_pairs_hook=_object)
        if not isinstance(data, dict):
            raise ValueError('Invalid stored settings')
        before = encode(data)
        if key == 'tvhome.usage.v1':
            counts = data.get('counts')
            if (not isinstance(counts, dict) or type(data.get('enabled')) is not bool
                    or any(type(n) is not int or not 0 <= n < 2**53 for n in counts.values())):
                raise ValueError('Invalid usage settings')
            data['counts'] = dict(zip(_unique([rename(k) for k in counts]), counts.values()))
        else:
            if not isinstance(data.get('ids'), list):
                raise ValueError('Missing app order')
            data['ids'] = _unique([rename(k) for k in data['ids']])
            if key == 'tvhome.order':
                if not isinstance(data.get('dock'), str):
                    raise ValueError('Missing dock order')
                if data['dock']:
                    data['dock'] = ','.join(_unique([rename(k) for k in data['dock'].split(',')]))
            else:
                if (type(data.get('version')) is not int or data['version'] != 1
                        or not isinstance(data.get('hidden'), list)
                        or not isinstance(data.get('catalog'), list)):
                    raise ValueError('Unsupported layout')
                data['hidden'] = _unique([rename(k) for k in data['hidden']])
                for app in data['catalog']:
                    if not isinstance(app, dict) or 'id' not in app:
                        raise ValueError('Invalid catalog')
                    app['id'] = rename(app['id'])
                _unique([app['id'] for app in data['catalog']])
        if encode(data) != before:
            state[key] = encode(data).decode()


@dataclass(frozen=True)
class Rehearsal:
    family: str
    packages: tuple
    # Keep both snapshots private. Rollback uses original bytes, never a
    # reverse substitution that might swallow edits made in the new origin.
    _original: bytes = field(repr=False)
    _target: bytes = field(repr=False)

    def preview(self):
        return json.loads(self._target)

    def rollback(self, observed):
        if encode(observed) != self._target:
            raise ValueError('Target changed, preserve both profiles')
        return json.loads(self._original)


def rehearse(family, installed, profile):
    """Return an immutable, data-only pair of profiles. No device I/O."""
    mapping = _mapping(family, installed)
    edition = 'root' if family == 'root' else 'no-root'
    data = validate_profile(profile, edition)
    original = encode(profile)
    if encode(data) != original:
        raise ValueError('Lossy source normalization')

    def rename(item):
        if not isinstance(item, str) or not item:
            raise ValueError('Invalid profile app ID')
        if item.startswith('input:'):
            prefix, item = 'input:', item[6:]
        else:
            prefix = ''
        if not item or (item not in mapping and (item.startswith(RESERVED) or item in DESKTOP)):
            raise ValueError('Conflicting or unresolved profile reference')
        return prefix + mapping.get(item, item)

    for app in data['inventory']['apps']:
        app['id'] = rename(app['id'])
    for item in data['inventory']['inputs']:
        item['appId'] = rename(item['appId'])
    config = data['config']
    for key in ('dockApps', 'hiddenApps'):
        config[key] = _unique([rename(item) for item in config[key]])
    if config.get('liveTvApp'):
        config['liveTvApp'] = rename(config['liveTvApp'])
    _rewrite_local(data['settings'], rename)
    if 'browserState' in data:
        local = data['browserState']['local']
        # A new owner selects its own connection mode and obtains fresh LG
        # approval. Only the original snapshot retains the connection hint.
        local.pop('tvhome.no-root-connection.v1', None)
        _rewrite_local(local, rename)
    target = validate_profile(data, edition)
    return Rehearsal(family, tuple(sorted(mapping.items())), original, encode(target))
