"""Stamp only the reviewed feedback ZIP, leaving release packaging untouched."""
import os
from pathlib import Path
import plistlib
import re
import subprocess
import tempfile


def identity(version, source):
    if not re.fullmatch(r'[1-9][0-9]?\.(?:0|[1-9][0-9]?)\.(?:0|[1-9][0-9]{0,3})', version):
        raise ValueError('Unsupported feedback version')
    if not re.fullmatch('[0-9a-f]{40}', source):
        raise ValueError('Invalid source')
    major, minor, patch = map(int, version.split('.'))
    # CFBundleVersion allows 4/2/2 digits. Encode the label without truncation.
    return dict(CFBundleShortVersionString=version, CFBundleVersion=f'{major * 100 + minor}.{patch // 100}.{patch % 100}',
                CYTVFeedbackSource=source)


def stamp(bundle, fields):
    path = bundle / 'Contents/Info.plist'
    info = plistlib.loads(path.read_bytes())
    component = info['CFBundleShortVersionString']
    if not component or component != info['CFBundleVersion'] or 'CYTVFeedbackSource' in info:
        raise ValueError('Expected an original installer bundle')
    info.update(fields, CYTVInstallerVersion=component)
    path.write_bytes(plistlib.dumps(info))
    return component


def check(bundle, fields, component):
    info = plistlib.loads((bundle / 'Contents/Info.plist').read_bytes())
    for key, value in dict(fields, CYTVInstallerVersion=component).items():
        if info.get(key) != value:
            raise ValueError('Wrong packaged identity: ' + key)


def verify_arm64(executable):
    subprocess.run(['lipo', executable, '-verify_arch', 'arm64'], check=True)


def package(version, source):
    fields = identity(version, source)
    archive = Path('dist/cytv-macos-arm64.zip')
    with tempfile.TemporaryDirectory(dir='dist') as directory:
        work = Path(directory)
        bundle = work / 'original/cytv.app'
        subprocess.run(['ditto', '-x', '-k', archive, bundle.parent], check=True)
        component = stamp(bundle, fields)
        subprocess.run(['codesign', '--force', '--sign', '-', bundle], check=True)
        staged = work / archive.name
        subprocess.run(['ditto', '-c', '-k', '--sequesterRsrc', '--keepParent', bundle, staged], check=True)
        final = work / 'verified/cytv.app'
        subprocess.run(['ditto', '-x', '-k', staged, final.parent], check=True)
        check(final, fields, component)
        subprocess.run(['codesign', '--verify', '--deep', '--strict', final], check=True)
        executable = final / 'Contents/MacOS/cytv'
        verify_arm64(executable)
        for flag in ('--check-payload', '--check-runtime', '--smoke-test'):
            subprocess.run([executable.resolve(), flag], check=True,
                           env=dict(os.environ, QT_QPA_PLATFORM='offscreen'))
        staged.replace(archive)


if __name__ == '__main__':
    package(os.environ['VERSION'], os.environ['SOURCE'])
