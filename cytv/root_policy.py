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


def verify_compatibility_build(read, manifest, version):
    """Check all four compatibility packages against the one release version."""
    import hashlib
    import json
    from . import package

    def member(name):
        raw = read(name)
        if hashlib.sha256(raw).hexdigest() != manifest['files'].get(name):
            raise ValueError('Unverified Root compatibility member')
        return raw

    if manifest.get('runtime_variant') != LEGACY_VARIANT:
        raise ValueError('Incorrect Root compatibility runtime')
    native = manifest['root_backends']['c1-native-gate']['graphics']
    for resolution, suffix in (('1920x1080', ''), ('1280x720', '-720p')):
        for compositor in (False, True):
            folder = ('root-c1' if compositor else 'root') + suffix
            selected = native[resolution] if compositor else manifest['graphics'][resolution]['root']
            if selected != folder:
                raise ValueError('Incorrect Root compatibility graphics')
            release = json.loads(member(folder + '/release.json'))
            if (release.get('application_id') != package.ROOT_APP or release.get('version') != version
                    or release.get('runtime_variant') != LEGACY_VARIANT
                    or release.get('automatic_updates') is not False
                    or release.get('home_backend') != ('c1-native-gate' if compositor else None)):
                raise ValueError('Root compatibility release version or policy mismatch')
            bundle = json.loads(member(folder + '/bundle.json'))
            files = package.data_files(member(folder + '/' + package.safe_name(bundle['package'])))
            app = json.loads(files['usr/palm/applications/' + package.ROOT_APP + '/appinfo.json'])
            service = json.loads(files['usr/palm/services/' + package.ROOT_APP + '.service/package.json'])
            if (app.get('id') != package.ROOT_APP or app.get('version') != version
                    or app.get('resolution') != resolution or service.get('version') != version):
                raise ValueError('Root compatibility application/service version or resolution mismatch')
