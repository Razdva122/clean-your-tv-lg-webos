#!/usr/bin/env python3
"""Prepare the archived No-root C3 baseline after a newer shared cleanup (QA only)."""
import argparse
import hashlib
import io
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
SOURCE = '24599b87e63c2bdb32bad3ba53e90a6a31d75e53'
MANIFEST = '5c1c8edce04e8607cf8251ac5dc0a924a5e17fbcf00a85e9a22c177a9d51aac9'
TAIL = '5d5c40cfd3b1ca7444ea58a7af9c3fd0236141b46c890c6700ae3e967a9b6cc3'
GATE = 'c943cd280ffb6a1972d7235520aa237c9bd4efcc96ed88fa397b6601247cd275'


def pinned(path, digest):
    if any(p.is_symlink() for p in (path, *path.parents)):
        raise ValueError('Indirect QA resource')
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError('QA resource differs from its pinned build')
    return raw


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--payload', required=True, type=Path, help='Extracted original 24599b87 payload')
    parser.add_argument('--handoff-tail', required=True, type=Path, help='Built 3286ef3a root-updater/cleanup_tail.js')
    parser.add_argument('--install', action='store_true', help='Run original installer on the selected QA TV')
    parser.add_argument('--host')
    parser.add_argument('--data-dir', type=Path)
    args = parser.parse_args()
    if args.install != bool(args.host and args.data_dir) or bool(args.host) != bool(args.data_dir):
        parser.error('Select --install, --host and --data-dir together, or omit all three for local checks')
    payload = args.payload.resolve()
    pinned(payload/'payload.json', MANIFEST)
    tail = pinned(args.handoff_tail.absolute(), TAIL).decode('utf8')
    gate = pinned(payload/'installer-support/lifecycle-gate', GATE)
    paths = ['cytv', 'lgtv.py', 'native/app/state-permissions.js', 'native/app/contract-events.js', 'native/contracts/boot-proof.js']
    raw = subprocess.check_output(['git', 'archive', SOURCE, *paths], cwd=ROOT)
    with tempfile.TemporaryDirectory(prefix='cytv-gen2-qa-') as directory:
        with tarfile.open(fileobj=io.BytesIO(raw)) as source:
            source.extractall(directory, filter='data')
        sys.path.insert(0, directory)
        from cytv import cli, package, root_no_root_handoff, state
        import lgtv
        if (not lgtv.PERMISSIONS or any(not Path(module.__file__).resolve().is_relative_to(Path(directory).resolve())
                                        for module in (cli, lgtv))):
            raise ValueError('The archived CLI is required')
        manifest = package.verify_payload(payload)
        if len(manifest['files']) != 638:
            raise ValueError('Incomplete archived payload')

        def handoff_support(installer):
            if (installer.profile.get('edition') != 'no-root' or installer.profile.get('connection') != 'root-ssh'
                    or installer.payload.resolve() != payload or not installer.remote.root):
                raise ValueError('The original root SSH No-root QA profile is required')
            return tail, gate

        # Only temporary host-supplied cleanup support changes. All install
        # requests, personalization and the persistent System bundle use the
        # archived installer and its verified product payload.
        with patch.object(root_no_root_handoff, 'support', handoff_support):
            if not args.install:
                return cli.main(['--check-payload'], payload_root=payload)
            store = state.Store(args.data_dir.resolve())
            profile = store.saved_profile(state.target(args.host, 'no-root', connection='root-ssh'))
            if not profile or profile.get('connection') != 'root-ssh':
                raise ValueError('Missing saved QA profile')
            state.require_original_ssh_identity(store.device_path(profile))
            command = ['install', '--non-interactive', '--yes', '--use-bundled-version',
                       '--edition', 'no-root', '--connection', 'root-ssh', '--host', profile['host'],
                       '--port', str(profile['port']), '--data-dir', str(store.root)]
            if profile.get('identity'):
                command.extend(['--identity', profile['identity']])
            return cli.main(command, payload_root=payload)


if __name__ == '__main__':
    sys.exit(main())
