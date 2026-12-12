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


def verify_root_build(read, manifest, version, *, variant):
    """Check the four packages for one runtime against the release and backend."""
    import hashlib
    import json
    from . import package

    def member(name):
        raw = read(name)
        if hashlib.sha256(raw).hexdigest() != manifest['files'].get(name):
            raise ValueError('Unverified Root member')
        return raw

    if variant not in (None, LEGACY_VARIANT) or manifest.get('runtime_variant') != variant:
        raise ValueError('Incorrect Root runtime')
    legacy = variant == LEGACY_VARIANT
    native = manifest['root_backends']['c1-native-gate']['graphics']
    for resolution, suffix in (('1920x1080', ''), ('1280x720', '-720p')):
        for compositor in (False, True):
            folder = ('root-c1' if compositor else 'root') + suffix
            selected = native[resolution] if compositor else manifest['graphics'][resolution]['root']
            if selected != folder:
                raise ValueError('Incorrect Root graphics')
            release = json.loads(member(folder + '/release.json'))
            if (release.get('application_id') != package.ROOT_APP or release.get('version') != version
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
            if ('LEGACY_NODE_BETA = ' + str(legacy)).encode() not in driver.splitlines():
                raise ValueError('Root driver runtime mismatch')
            files = package.data_files(member(folder + '/' + ipk))
            if release['files'] != {name: hashlib.sha256(raw).hexdigest() for name, raw in files.items()}:
                raise ValueError('Root application integrity mismatch')
            app = json.loads(files['usr/palm/applications/' + package.ROOT_APP + '/appinfo.json'])
            service = json.loads(files['usr/palm/services/' + package.ROOT_APP + '.service/package.json'])
            if (app.get('id') != package.ROOT_APP or app.get('version') != version
                    or app.get('resolution') != resolution or service.get('version') != version):
                raise ValueError('Root application/service version or resolution mismatch')
            prefix = 'usr/palm/applications/' + package.ROOT_APP + '/'
            recovery_only = b'window.CYTVRootRecoveryOnly=true;' in files[prefix + 'index.html']
            if (recovery_only != (legacy or compositor)
                    or service.get('name') != package.ROOT_APP + '.service'
                    or app.get('supportQuickStart') is not (True if compositor else None)
                    or service.get('screensaverProtocol') != (None if compositor else 1)
                    or ('screensaver-v1' in release['capabilities']) != (not compositor)
                    or any((prefix + slug + '-companion/manifest.json' in files) != (not compositor)
                           for slug in ('ribbon', 'screensaver'))):
                raise ValueError('Root Home feature mismatch')
