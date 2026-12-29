"""Build standalone Setup IPKs with LG's CLI and normalize its host-dependent output."""
import io
import json
from pathlib import Path
import re
import subprocess
import tarfile
import tempfile

from cytv import package

CLI = Path(__file__).resolve().parents[1] / 'node_modules/@webos-tools/cli/bin/ares-package.js'


def _payload(data, staged, files, metadata):
    """Read only the expected regular files from the actual CLI archive."""
    result = {}
    seen = set()
    with tarfile.open(fileobj=io.BytesIO(data), mode='r:gz') as archive:
        for entry in archive:
            name = package.safe_name(entry.name)
            if name in seen:
                raise ValueError('Duplicate ares-package member: ' + name)
            seen.add(name)
            if entry.isdir():
                continue
            target = staged.get(name)
            if target is None or not entry.isfile():
                raise ValueError('Unexpected ares-package member: ' + name)
            expected = files[target]
            if entry.size > (65536 if target == metadata else len(expected)):
                raise ValueError('Oversized ares-package member: ' + name)
            content = archive.extractfile(entry).read()
            if target == metadata:
                # The CLI omits the empty service list and uses its own JSON spacing.
                actual = json.loads(content)
                original = json.loads(expected)
                if original.get('services') == []:
                    actual.setdefault('services', [])
                if actual != original:
                    raise ValueError('Unexpected ares-package packageinfo')
                content = expected
            if content != expected:
                raise ValueError('ares-package changed ' + name)
            result[target] = content
    if result.keys() != files.keys():
        raise ValueError('Incomplete ares-package payload')
    return result


def setup_ipk(app, version, files):
    from homebrew.build import ipk_control_lines
    prefix = f'usr/palm/applications/{app}/'
    metadata = f'usr/palm/packages/{app}/packageinfo.json'
    info = json.loads(files[prefix + 'appinfo.json'])
    if (info['id'] != app or info['version'] != version
            or not re.fullmatch(r'\d+\.\d+\.\d+', version)):
        raise ValueError('Setup identity mismatch')
    staged = {metadata: metadata}
    with tempfile.TemporaryDirectory() as tmp:
        source = Path(tmp) / 'app'
        for name, content in files.items():
            if name == metadata:
                continue
            if not name.startswith(prefix):
                raise ValueError('Foreign Setup file: ' + name)
            relative = package.safe_name(name[len(prefix):])
            # LG otherwise drops nested IPKs and registers bundled services as
            # Setup's own. They are opaque offline assets until installation.
            if relative.startswith('payload/') and (relative.endswith('.ipk') or relative.endswith('/services.json')):
                relative += '.bin'
            if prefix + relative in staged:
                raise ValueError('Ambiguous Setup asset: ' + relative)
            staged[prefix + relative] = name
            path = source / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content)
        subprocess.run(['node', str(CLI), '--no-minify', '-o', tmp, str(source)], check=True)
        raw = (Path(tmp) / f'{app}_{version}_all.ipk').read_bytes()

    lines = ipk_control_lines(raw)
    for key, value in [('Package', app), ('Version', version), ('Architecture', 'all'),
                       ('webOS-Package-Format-Version', '2')]:
        if [line for line in lines if line.startswith(key + ':')] != [f'{key}: {value}']:
            raise ValueError('Unexpected ares-package field: ' + key)
    # LG counts filesystem directory sizes, which depend on the build host.
    sizes = [i for i, line in enumerate(lines) if line.startswith('Installed-Size:')]
    if len(sizes) != 1 or not re.fullmatch(r'Installed-Size: [1-9]\d*', lines[sizes[0]]):
        raise ValueError('Invalid ares-package Installed-Size')
    parts = package.read_ar(raw)
    payload = _payload(parts['data.tar.gz'], staged, files, metadata)
    lines[sizes[0]] = f'Installed-Size: {sum(map(len, payload.values()))}'
    # Normalize timestamps, owner, modes, ordering and compression before hashing.
    parts['control.tar.gz'] = package.tgz({'control': ('\n'.join(lines) + '\n').encode()})
    parts['data.tar.gz'] = package.tgz(payload)
    return package.ar(parts)
