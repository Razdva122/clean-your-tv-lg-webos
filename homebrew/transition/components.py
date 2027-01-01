"""Fresh Root component build. Never transform a release, a backup or a feed."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import tempfile

from cytv import package, package_identity as ids
from homebrew.build import verify_no_root_control
from homebrew.transition.root import isolated, run_tree
from homebrew.transition.identity import bind_current

# The isolated source copy already has the single recovery caller bound.
# Only these product inputs participate. Exclude archives, host recovery,
# observer programs, historical feeds, signing material and legacy guards.
SOURCES = {
    'root-edition': '''activity.py build.py build_updater.py cancel_install.py clean_removal.py
        cleanup_tail.js deploy.py doctor.py install_device.py install_driver.py installation.py
        installer_status.py metadata.py package_data.py package_identity.py personalize.py
        preview.py provision.py startup_guard.py startup_hook.py system_permissions.py''',
    'root-edition/runtime': '''c1_gate.py cli.py compositor_home.py helper_bridge.py
        intent_runtime.py profile_plan.py''',
    'root-edition/service': '''activity.json app-inventory.js package.json presentation-context.js
        screensaver-register.js screensaver.js service.js services.json''',
    'root-edition/ribbon': 'card.js no-root-entry.js package_home.py popup.js root-window.js',
    'root-edition/ui': 'root-audio.js root-post-install.js root-settings.js root-updates.js',
    'root-edition/updater': 'bootstrap.py bridge.js fetch.js luna.py package.py service.js',
    'system-updater': 'build.py core.py device.py local-data.js policy.js service.js setup.py supervisor_io.py',
    'launcher': '''app-library.js appinfo.json config.js helper-control.js input-sources.js
        no-root-window.js profile-bootstrap.js renewal-panel.js screensaver-settings.js
        system-updates.js theme-receiver.js update-panel.js wallpaper-media-cache.js weather-transport.js''',
    'screensaver': 'appinfo.json controller.js',
    'scripts': 'screensaver_package.py tv_web_build.py',
    'homebrew': 'build.py runtime.js app/tile.js',
    'cytv': '''package.py no_root_cleanup.py root_updater_remove.py system_updater_remove.py
        app_permissions_remove.py root_archive.py''',
}


# Preserve old ownership checks word-for-word, including the shared receipt
# read by the removal tool. No source on disk or signed data is rewritten.
PROTECTED = {
    'system-updater/setup.py': ('def require_legacy_idle(', 'def installed_data('),
    'cytv/system_updater_remove.py': ('def lockdown(', 'def root_removal_repair('),
    'root-edition/deploy.py': ('def migration_source(', 'def homebrew_migration('),
    'root-edition/install_device.py': ('    def legacy_status(', '    def apps('),
}


def replace_once(text, before, after):
    if text.count(before) != 1:
        raise ValueError('Fresh build source contract changed: ' + before)
    return text.replace(before, after)


def bind_text(path, text):
    if path in PROTECTED:
        first, last = PROTECTED[path]
        protected = text[text.index(first):text.index(last, text.index(first))]
        text = replace_once(text, protected, '@ORIGINAL@')
    text = bind_current(text.encode()).decode()
    if path in PROTECTED:
        text = replace_once(text, '@ORIGINAL@', protected)
    if path == 'root-edition/clean_removal.py':
        # Bind after the rewrite so the old receipt keys survive verbatim.
        text = replace_once(text, 'PREVIOUS_COMPONENTS = {}',
                            f'PREVIOUS_COMPONENTS = {ids.CURRENT_COMPONENTS!r}')
    if path == 'root-edition/runtime/compositor_home.py':
        text = replace_once(text, "not app.startswith('com.cleanyourtv.')",
                            "not app.startswith(('com.cleanyourtv.', 'click.cytv.'))")
    if path == 'system-updater/setup.py':
        # No clean build authorizes the retired Home-only updater.
        text = replace_once(text,
            "homes + ('com.cleanyourtv.updater','click.cytv.root.updater')",
            "homes + ('click.cytv.root.updater',)")
    if path == 'system-updater/service.js':
        text = replace_once(text, "  'com.cleanyourtv.updater',\n", '')
    if path == 'root-edition/deploy.py':
        # No discovery, reads or import of a previous installation's profile.
        text = replace_once(text, '    prepared = migration_source(homebrew=True)', '    prepared = None')
    if path == 'root-edition/install_device.py':
        # Recovery can resume the same generation. Never take ownership of an
        # old installation or permit a second active edition.
        conflicts = (*ids.CURRENT_COMPONENTS, 'com.cleanyourtv.updater',
                     'io.github.razdva122.cytvhome', 'io.github.razdva122.cytvhelper',
                     'io.github.razdva122.cytvinstaller', 'io.github.razdva122.cytvdesktopsetup',
                     ids.HOME, ids.HELPER, ids.NO_ROOT_SETUP, ids.HOME_RIBBON, ids.HOME_OVERLAY)
        before = '            if TV_INSTALLER not in apps or '
        text = replace_once(text, before, f"            if apps.intersection({conflicts!r}):\n"
                            "                raise ValueError('Remove the previous installation first')\n" + before)
    return text


def bind_sources(tree):
    for folder, names in SOURCES.items():
        for name in names.split():
            path = tree / folder / name
            path.write_bytes(bind_text(folder + '/' + name, path.read_bytes().decode('utf-8')).encode('utf-8'))


def verify_ipk(raw, app, service=None, resolution=None, *, split=False, compositor=False):
    files = package.data_files(raw)
    prefix = 'usr/palm/applications/' + app + '/'
    info = json.loads(files[prefix + 'appinfo.json'])
    meta = json.loads(files['usr/palm/packages/' + app + '/packageinfo.json'])
    version = info['version']
    verify_no_root_control(raw, app, version, 'all')
    services = [service] if service else []
    if (info['id'] != app or meta['id'] != app or meta['app'] != app
            or meta['version'] != version or meta['services'] != services
            or resolution and info['resolution'] != resolution):
        raise ValueError('Component identity mismatch: ' + app)
    allowed = [prefix, 'usr/palm/packages/' + app + '/']
    if service:
        sp = 'usr/palm/services/' + service + '/'
        allowed.append(sp)
        registration = json.loads(files[sp + 'services.json'])
        node = json.loads(files[sp + 'package.json'])
        if (registration['id'] != service or registration['services'] != [{'name': service}]
                or node['name'] != service or node['version'] != version or sp + node['main'] not in files):
            raise ValueError('Service identity mismatch: ' + app)
    if any(not key.startswith(tuple(allowed)) for key in files):
        raise ValueError('Foreign package owner')
    if app == ids.ROOT_HOME:
        strip = ('overlay', ids.ROOT_OVERLAY) if split else ('ribbon', ids.ROOT_RIBBON)
        if split and (info.get('defaultWindowType') != 'card' or
                      package.companion_protocol(files, app) != 4):
            raise ValueError('Wrong split Home window')
        if compositor and (not split or info.get('cytvNativeOverlay') is not True
                           or info.get('supportQuickStart') is not True
                           or prefix + 'screensaver-companion/manifest.json' in files):
            raise ValueError('Unexpected compositor companion layout')
        companions = [strip] if compositor else [('screensaver', ids.SCREENSAVER), strip]
        for directory, expected in companions:
            companion = json.loads(files[prefix + directory + '-companion/manifest.json'])
            info = json.loads(files[companion['files']['appinfo.json']])
            if info['id'] != expected or info['version'] != companion['version']:
                raise ValueError('Wrong companion identity')
    return version


def build_components(tree):
    bind_sources(tree)
    output = tree / 'build/components'
    output.mkdir()
    versions = json.loads((tree / 'release-versions.json').read_bytes())
    for resolution, name in [('1920x1080', 'root'), ('1280x720', 'root-720p')]:
        run_tree(tree, 'root-edition/build.py', '--version', versions['root'], '--resolution',
                 resolution, '--single-tile', '--home-chooser', '--split-overlay', '--output', str(output / name))
        ipk, = (output / name).glob('*.ipk')
        verify_ipk(ipk.read_bytes(), ids.ROOT_HOME, ids.ROOT_HOME + '.service', resolution, split=True)
    for name, script, app, args in (
            ('root-updater', 'root-edition/build_updater.py', ids.ROOT_UPDATER, []),
            ('system-updater', 'system-updater/build.py', ids.SYSTEM_UPDATER, ['--single-tile'])):
        run_tree(tree, script, '--output', str(output / name), *args)
        verify_ipk((output / name / (name + '.ipk')).read_bytes(), app, app + '.service')
    run_tree(tree, '-c', """from pathlib import Path
from scripts.screensaver_package import build
from homebrew.build import build_tile
import json
out = Path('build/components')
(out / 'screensaver.ipk').write_bytes(build())
build_tile(out / 'tile-root.ipk', json.loads(Path('release-versions.json').read_bytes())['release'], 'root')
""")
    verify_ipk((output / 'screensaver.ipk').read_bytes(), ids.SCREENSAVER)
    verify_ipk((output / 'tile-root.ipk').read_bytes(), ids.ROOT_INSTALLER)
    return output


def prepare_ota(tree, source):
    """Regenerate only unsigned generation 2 data, using the release assembler's note limit."""
    import subprocess
    if (source / 'ota').exists():
        raise ValueError('Choose an unused OTA directory')
    run_tree(tree, '-c', """import json, runpy, sys
from pathlib import Path
out = Path(sys.argv[1])
release = json.loads(Path('release-versions.json').read_bytes())['release']
notes = Path('docs/RELEASE-' + release + '.md').read_text(encoding='utf-8')[:3800]
if not notes.strip():
    raise ValueError('Release notes are required')
runpy.run_path('system-updater/build.py')['prepare_release'](
    out, out / 'ota', 'v' + release, notes, single_tile=True)
""", str(source.resolve()))
    # Run only checkout code, never JS from an archived reference.
    subprocess.run(['node', '-e', """
const catalog = JSON.parse(require('fs').readFileSync(process.argv[1], 'utf8'));
require('./system-updater/engine-policy.js').validate(catalog, 2);
""", str((source / 'ota/system-bootstrap-manifest.json').resolve())], cwd=tree, check=True)


def stage_ota(tree, source):
    """Prepare unsigned release inputs from the exact two shared IPKs and gen2 Root."""
    for name in (*ids.GRAPHICS.values(), *ids.OVERLAY_GRAPHICS.values(), 'helper.ipk'):
        shutil.copyfile(tree / 'build/unified-no-root' / name, source / name)
    prepare_ota(tree, source)


def write_inventory(stage):
    hashes = {p.relative_to(stage).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
              for p in sorted(stage.rglob('*')) if p.is_file()}
    data = json.dumps({'schema': 1, 'files': hashes}, indent=2) + '\n'
    (stage / 'manifest.json').write_bytes(data.encode('utf-8'))


def refresh_ota(reference, output):
    """Rebuild catalog metadata without recompiling or mutating verified TV packages."""
    from homebrew.payload import inventory, read_file, checked_bundle
    reference = Path(reference).absolute()
    output = Path(output).absolute()
    if output.exists() or reference in output.parents:
        raise ValueError('Choose a separate unused directory')
    actual = inventory(reference)
    del actual['manifest.json']
    expected = {name: entry['sha256'] for name, entry in actual.items()}
    if json.loads(read_file(reference / 'manifest.json')) != {'schema': 1, 'files': expected}:
        raise ValueError('Independent reference inventory mismatch')
    for folder in ('root', 'root-720p', 'root-updater', 'system-updater'):
        checked_bundle(reference / folder)
        if folder in ('root', 'root-720p'):
            meta = json.loads(read_file(reference / folder / 'bundle.json'))
            if meta['package'] not in meta['files']:
                raise ValueError('Missing Root package in bundle inventory')
    output.parent.mkdir(exist_ok=True, parents=True)
    with isolated() as tree, tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        bind_sources(tree)
        stage = Path(tmp) / 'components'
        for name, sha in expected.items():
            if name.startswith('ota/'):
                continue
            raw = read_file(reference / name)
            if hashlib.sha256(raw).hexdigest() != sha:
                raise ValueError('Reference changed during catalog generation')
            target = stage / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(raw)
        prepare_ota(tree, stage)
        metadata = {'ota/system-manifests.json', 'ota/system-bootstrap-manifest.json'}
        for name, sha in expected.items():
            if name.startswith('ota/') and name not in metadata and hashlib.sha256(
                    read_file(stage / name)).hexdigest() != sha:
                raise ValueError('OTA binary changed during metadata refresh: ' + name)
        write_inventory(stage)
        stage.rename(output)


def build(output, *, with_installer=False, with_ota=False):
    output = output.resolve()
    if output.exists():
        raise ValueError('Choose an unused directory')
    output.parent.mkdir(parents=True, exist_ok=True)
    with isolated() as tree, tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        if with_ota:
            import runpy
            from homebrew.transition.root import ROOT
            runpy.run_path(str(ROOT / 'scripts/build-cytv.py'))['stage_unified_no_root_packages'](tree / 'build', split=True)
        source = build_components(tree)
        if with_ota:
            stage_ota(tree, source)
        if with_installer:
            from cytv.python_runtime import prime_cache
            from homebrew.transition.root import ROOT, package_installer
            runtime = prime_cache(ROOT / 'build/homebrew-python', print)
            package_installer(tree, runtime, fresh=True)
            (tree / 'build/installer').rename(source / 'installer')
        stage = Path(tmp) / 'components'
        shutil.copytree(source, stage)
        write_inventory(stage)
        stage.rename(output)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--with-installer', action='store_true')
    parser.add_argument('--with-ota', action='store_true')
    parser.add_argument('--refresh-ota-from', type=Path, help='Recreate unsigned OTA from an independent reference')
    args = parser.parse_args()
    if args.refresh_ota_from:
        if args.with_installer or args.with_ota:
            parser.error('Use --refresh-ota-from independently of new component builds')
        refresh_ota(args.refresh_ota_from, args.output)
    else:
        build(args.output, with_installer=args.with_installer, with_ota=args.with_ota)
