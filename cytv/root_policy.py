"""Root runtime policy. Serialized identifiers survive installer upgrades."""
import re

LEGACY_VARIANT = 'node012-beta'


def runtime_for(version):
    """Classify normalized --version output. The executable probe is still required."""
    part = r'(?:0|[1-9][0-9]{0,4})'
    if not isinstance(version, str) or not re.fullmatch(rf'{part}\.{part}\.{part}', version):
        return 'unknown'
    if version == '0.12.2':
        return 'legacy'
    return 'modern' if int(version.split('.')[0]) >= 8 else 'unsupported'


def may_check_updates(variant, backend, schema=None):
    """Upper bound only. The supervisor must still verify the installed source."""
    return (variant, backend, schema) == (None, 'system-profile', None)


def verify_root_build(read, manifest, version, *, variant, canonical=False):
    """Validate Root graphics and routing variants and return the shared updater versions."""
    import hashlib
    import json
    from . import package, package_identity as ids

    root_app = ids.ROOT_HOME if canonical else package.ROOT_APP
    if canonical and (variant is not None or manifest.get('canonical_root') is not True):
        raise ValueError('Incorrect canonical Root policy')

    def member(name):
        raw = read(name)
        if hashlib.sha256(raw).hexdigest() != manifest['files'].get(name):
            raise ValueError('Unverified Root member')
        return raw

    if variant not in (None, LEGACY_VARIANT) or manifest.get('runtime_variant') != variant:
        raise ValueError('Incorrect Root runtime')
    legacy = variant == LEGACY_VARIANT
    marker = ('LEGACY_NODE_BETA = ' + str(legacy)).encode()
    updater_versions = {}
    for folder, drivers in {
        'root-updater': ('updater/cli.py', 'system_updater/device.py', 'system_setup.py', 'provision.py', 'deploy.py'),
        'system-updater': ('system_updater/cli.py', 'system_updater/device.py', 'system_updater/bootstrap.py',
                           'setup-system-updater.py'),
    }.items():
        bundle = json.loads(member(folder + '/bundle.json'))
        required = (*drivers, 'package.json', folder + '.ipk')
        if folder == 'system-updater':
            required += ('system_updater/policy.js',)
        for name in required:
            path = folder + '/' + name
            if not bundle['files'].get(name) or bundle['files'][name] != manifest['files'].get(path):
                raise ValueError('Root updater inventory mismatch')
            raw = member(path)
            if name in drivers and marker not in raw.splitlines():
                raise ValueError('Root updater runtime mismatch')
            if name.endswith('.ipk'):
                files = package.data_files(raw)
                if root_app == ids.ROOT_HOME and not legacy:
                    app_id = {'root-updater': ids.ROOT_UPDATER, 'system-updater': ids.SYSTEM_UPDATER}[folder]
                else:
                    app_id = 'com.cleanyourtv.' + folder.replace('-', '.')
                service_id = app_id + '.service'
                app = json.loads(files['usr/palm/applications/' + app_id + '/appinfo.json'])
                service = files['usr/palm/services/' + service_id + '/package.json']
                info = json.loads(service)
                if (app.get('id') != app_id or info.get('name') != service_id
                        or not app.get('version') or app['version'] != info.get('version')
                        or service != member(folder + '/package.json')):
                    raise ValueError('Root updater application/service version mismatch')
                updater_versions[folder] = app['version']
            if name.endswith('.js'):
                policy = b'var ROOT_NODE012 = ' + str(legacy).lower().encode() + b';'
                if policy not in raw.splitlines():
                    raise ValueError('Root verifier runtime mismatch')
    native = manifest['root_backends']['c1-native-gate']['graphics']
    native_split = manifest.get('root_native_overlay') is True
    if 'root_native_overlay' in manifest and (not native_split or manifest.get('root_chooser') is not True):
        raise ValueError('Unexpected native Root Overlay declaration')
    for resolution, suffix in (('1920x1080', ''), ('1280x720', '-720p')):
        variants = ['root', 'root-c1']
        if manifest.get('root_chooser') is True:
            if legacy or root_app != ids.ROOT_HOME or not manifest.get('canonical_root'):
                raise ValueError('Unexpected Root Chooser variant')
            variants.append('root-chooser')
        for layout in variants:
            compositor = layout == 'root-c1'
            chooser = layout == 'root-chooser'
            split = chooser or native_split
            folder = layout + suffix
            selected = native[resolution] if compositor else manifest['graphics'][resolution]['root']
            if chooser:
                selected = selected.replace('root', 'root-chooser')
            if selected != folder:
                raise ValueError('Incorrect Root graphics')
            release = json.loads(member(folder + '/release.json'))
            if (release.get('application_id') != root_app or release.get('version') != version
                    or release.get('runtime_variant') != variant
                    or (legacy and release.get('automatic_updates') is not False)
                    or release.get('home_backend') != ('c1-native-gate' if compositor else None)):
                raise ValueError('Root release version or policy mismatch')
            bundle = json.loads(member(folder + '/bundle.json'))
            ipk = package.safe_name(bundle['package'])
            for name in ('release.json', ipk, 'deploy.py'):
                if not bundle['files'].get(name) or bundle['files'][name] != manifest['files'].get(folder + '/' + name):
                    raise ValueError('Root bundle inventory mismatch')
            driver = member(folder + '/deploy.py')
            if marker not in driver.splitlines():
                raise ValueError('Root driver runtime mismatch')
            files = package.data_files(member(folder + '/' + ipk))
            if release['files'] != {name: hashlib.sha256(raw).hexdigest() for name, raw in files.items()}:
                raise ValueError('Root application integrity mismatch')
            app = json.loads(files['usr/palm/applications/' + root_app + '/appinfo.json'])
            service = json.loads(files['usr/palm/services/' + root_app + '.service/package.json'])
            if (app.get('id') != root_app or app.get('version') != version
                    or app.get('resolution') != resolution or service.get('version') != version):
                raise ValueError('Root application/service version or resolution mismatch')
            prefix = 'usr/palm/applications/' + root_app + '/'
            recovery_only = b'window.CYTVRootRecoveryOnly=true;' in files[prefix + 'index.html']
            if split and (app.get('cytvSplitDesktop') is not True or 'cytvProductGeneration' in app
                    or app.get('defaultWindowType') != 'card' or app.get('visible') is not True
                    or release.get('home_chooser_required') is not (True if chooser else None)
                    or release.get('native_overlay') is not (None if chooser else True)
                    or app.get('cytvNativeOverlay') is not (None if chooser else True)
                    or service.get('nativeSplitOverlay') is not (None if chooser else True)
                    or app.get('requiredPermissions', []) != (['org.webosbrew.homechooser.applications'] if chooser else [])
                    or not {'application.launcher', 'application.query'} <= set(app.get('requiredACG', []))
                    or (prefix + 'chooser-catalog.js' in files) != chooser
                    or release.get('companion') != ids.ROOT_OVERLAY or release.get('split_desktop') is not True
                    or release.get('automatic_updates') is not False
                    or package.companion_protocol(files, root_app) != 4):
                raise ValueError('Invalid Desktop Root CARD and Overlay')
            if (recovery_only != (legacy or compositor or split)
                    or service.get('name') != root_app + '.service'
                    or app.get('supportQuickStart') is not (True if compositor else None)
                    or service.get('screensaverProtocol') != (None if compositor else 1)
                    or ('screensaver-v1' in release['capabilities']) != (not compositor)
                    or (prefix + 'overlay-companion/manifest.json' in files) != split
                    or (prefix + 'ribbon-companion/manifest.json' in files) != (not compositor and not split)
                    or (prefix + 'screensaver-companion/manifest.json' in files) != (not compositor)):
                raise ValueError('Root Home feature mismatch')
    return updater_versions
