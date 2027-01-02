"""Public schema 2 preparation. Only the protected release job invokes the signer."""
import json
from pathlib import Path
import re
import subprocess
import tempfile

from homebrew.transition import archives


GRAPHICS = {'1920x1080': {'launcher': 'launcher.ipk', 'root': 'root'},
            '1280x720': {'launcher': 'launcher-720p.ipk', 'root': 'root-720p'}}
VARIANTS = {'root', 'root-720p', 'no-root', 'no-root-720p'}
SIGNING_ENV = ('UPDATE_SIGNING_PRIVATE_KEY', 'BOOTSTRAP_SIGNING_PRIVATE_KEY', 'BOOTSTRAP_SIGNING_KEY_CHAIN')


def feed_name(variant):
    return 'system-update-v2-' + variant + '.json'


def check_assets(meta, build, files):
    """Match the publication inventory before signing. Permit retries of v2 only."""
    from homebrew.transition.release import packages
    expected = {
        'BUILD-INFO.json', 'SHA256SUMS', 'RELEASE-INVENTORY.json', 'RELEASE-NOTES.md',
        'cytv-windows-x64.exe', 'cytv-windows-x64-desktop.zip', 'cytv-linux-x64',
        'cytv-linux-x64.deb', 'cytv-android-arm64.apk', 'cytv-android-arm64.build.json',
        'cytv-macos-arm64', 'cytv-macos-arm64.zip', 'cytv-macos-x64', 'cytv-macos-x64.zip',
        *files, *archives.archive_names(build['versions']), *packages(build.get('homebrew_catalogs'))}
    signed = {'system-bootstrap-v2.json', *map(feed_name, VARIANTS)}
    if 'original_engine' in build:
        from .original import SIGNED
        signed.update(SIGNED)
    names = set()
    for asset in meta['assets']:
        name = asset['name']
        if (name in names or not re.fullmatch('sha256:[a-f0-9]{64}', asset['digest'])
                or type(asset['size']) is not int or asset['size'] <= 0):
            raise ValueError('Invalid release asset metadata')
        names.add(name)
    if not expected <= names or names - expected - signed:
        raise ValueError('Unexpected public schema 2 inventory')


def check_transition(build, prior, system, version):
    """The first v2 release has no interchangeable v1 rollback or package identities."""
    if (version(build['versions']['release']) <= version(prior['versions']['release'])
            or prior['tag'] != 'v' + prior['versions']['release']):
        raise ValueError('Previous stable release mismatch')
    schema = prior.get('product_schema', 1)
    if type(schema) is not int or schema not in (1, 2):
        raise ValueError('Unknown prior generation')
    if schema == 1:
        if (prior.get('system_engine') or {}).get('bootstrap', 1) != 1:
            raise ValueError('Previous release mixes generation 1 and 2')
        return
    if (set(prior['system_ota']) != VARIANTS or prior['system_engine']['bootstrap'] != 2
            or prior['graphics'] != GRAPHICS):
        raise ValueError('Incomplete prior generation 2 inventory')
    check_components(prior['system_ota'], prior['tag'], system, version, allow_overlay=True)


def check_components(previous_ota, tag, system, version, *, allow_overlay=False):
    for key, entry in system.items():
        previous = previous_ota[key]
        # A pair may acquire one service-free Overlay. Every pre-existing
        # component must still advance under the original identity.
        components = entry['components']
        if (allow_overlay and entry.get('supervisor') == 4 and key.startswith('no-root')
                and [c['name'] for c in previous['components']] == ['home', 'helper']):
            if ([c['name'] for c in components] != ['overlay', 'home', 'helper']
                    or components[0].get('application') != 'click.cytv.overlay'
                    or components[0]['kind'] != 'ipk' or components[0]['version'] != components[1]['version']
                    or any(version(new['version']) <= version(old['version'])
                           for old, new in zip(previous['components'], components[1:]))):
                raise ValueError('Incompatible first Overlay release')
            components = components[1:]
        if (previous['release'] != tag or not re.fullmatch('[a-f0-9]{64}', previous['feed_sha256'])
                or [c['name'] for c in previous['components']] != [c['name'] for c in components]):
            raise ValueError('Prior OTA identity mismatch')
        for old, new in zip(previous['components'], components):
            if old.get('application') != new.get('application') or old['kind'] != new['kind']:
                raise ValueError('Prior package identity mismatch')
            before, after = version(old['version']), version(new['version'])
            if after < before or (after == before and old['sha256'] != new['sha256']):
                raise ValueError('Package regression or changed bytes without version bump: ' + new['name'])


def prepare(meta, build, prior, folder, download, *, version, verify_engine_transition):
    """Download only expected data, then reproduce all nine unsigned assets from the archives."""
    if (type(build.get('product_schema')) is not int or build['product_schema'] != 2
            or build['graphics'] != GRAPHICS or build.get('homebrew') is not None
            or build.get('legacy_update_notice') or any(build.get(k) is not None
                for k in ('root_ota', 'no_root_ota', 'no_root_ota_720p'))):
        raise ValueError('Mixed release generations')
    for name in archives.archive_names(build['versions']):
        download(name)
    files = archives.verify_archives(folder, build)
    check_assets(meta, build, files)
    for name, raw in files.items():
        if download(name) != raw:
            raise ValueError('Unsigned release asset differs from the verified archives: ' + name)
    system = json.loads(files['system-manifests.json'])
    bootstrap = json.loads(files['system-bootstrap-manifest.json'])
    engine = bootstrap['engine']
    if (set(system) != VARIANTS or bootstrap['schema'] != 2 or bootstrap['releases'] != system
            or engine != build['system_engine'] or engine['bootstrap'] != 2):
        raise ValueError('Incomplete clean System catalog')
    # verify_archives runs verify_system_assets(single_tile=True, clean_pair=True)
    # with the canonical companion identities in the trusted checkout.
    check_transition(build, prior, system, version)
    if 'original_engine' in build:
        from .original import CATALOG
        original = json.loads(files[CATALOG])
        first = original['engine']
        if first['bootstrap'] != 1 or first != build['original_engine'] or original['schema'] != 1:
            raise ValueError('Incorrect original engine identity')
        if 'original_engine' in prior:
            if set(prior.get('original_ota', {})) != VARIANTS:
                raise ValueError('Incomplete prior original System channel')
            check_components(prior['original_ota'], prior['tag'], original['releases'], version)
        raw = files['system-engine_' + first['version'] + '.tar.gz']
        verify_engine_transition(first, raw, raw, prior.get('original_engine'))
    name = 'system-engine_' + engine['version'] + '.tar.gz'
    previous = prior['system_engine'] if prior.get('product_schema') == 2 else None
    verify_engine_transition(engine, (folder / name).read_bytes(), files[name], previous)
    from homebrew.transition.compatibility import verify_approval
    verify_approval(build, files)
    return {'productSchema': 2, 'graphics': GRAPHICS, 'bootstrap': bootstrap, 'system': system}


def sign(manifests, output, signing):
    """Invoke the unchanged release signer from a bound, trusted checkout only."""
    if (manifests.get('productSchema') != 2 or set(manifests['system']) != VARIANTS
            or set(manifests) != {'productSchema', 'graphics', 'system', 'bootstrap'}):
        raise ValueError('Expected only schema 2 System feeds')
    with tempfile.TemporaryDirectory() as tmp, archives.trusted_tools() as tools:
        source = Path(tmp).resolve() / 'manifests.json'
        source.write_bytes(json.dumps(manifests).encode())
        env = archives.tool_env()
        env.update({k: signing[k] for k in SIGNING_ENV if k in signing})
        subprocess.run(['node', str(tools / 'scripts/sign-release-feeds.cjs'), str(source), str(output.resolve())],
                       cwd=tools, env=env, check=True)
    if {p.name for p in output.iterdir()} != {'system-bootstrap-v2.json', *map(feed_name, VARIANTS)}:
        raise ValueError('Unexpected signed generation 2 inventory')


def record(build, manifests, output):
    build['system_ota'] = {
        key: {'release': build['tag'], 'components': item['components'],
              'feed_sha256': archives.digest((output / feed_name(key)).read_bytes())}
        for key, item in manifests['system'].items()}
    build['root_ota'] = build['no_root_ota'] = build['no_root_ota_720p'] = None
    build.pop('legacy_update_notice', None)
    build['automatic_update_feeds'] = (
        'Signed generation 2 System feeds cover the shared No-root components and Homebrew Root '
        'in both resolutions. Desktop generation 1 Root is excluded.')
