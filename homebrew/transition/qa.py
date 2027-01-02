"""Generate clean identity bindings in a separate trusted checkout before QA."""
import argparse
from pathlib import Path
import subprocess

from homebrew.transition.components import bind_text
from homebrew.transition.root import ROOT


def bind_tools(target, revision):
    """Use only the signing workflow checkout. Never read a candidate artifact here."""
    target = target.absolute()
    if target.exists() or target.is_symlink() or ROOT in target.parents:
        raise ValueError('Choose an unused sibling checkout')
    head = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip()
    if head != revision:
        raise ValueError('Trusted QA tools revision mismatch')
    subprocess.run(['git', 'worktree', 'add', '--detach', str(target), head], cwd=ROOT, check=True)
    from homebrew.transition.desktop import bind_host
    bind_host(target)
    (target / 'system-updater/original-policy.js').write_bytes(
        (target / 'system-updater/policy.js').read_bytes())
    for name in ('cytv/package.py', 'system-updater/build.py', 'system-updater/setup.py',
                 'system-updater/policy.js'):
        path = target / name
        raw = path.read_bytes()
        bound = bind_text(name, raw.decode()).encode()
        if path.is_symlink() or raw == bound or b'click.cytv.home' not in bound:
            raise ValueError('Unexpected QA identity input: ' + name)
        path.write_bytes(bound)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('target', type=Path)
    parser.add_argument('revision')
    args = parser.parse_args()
    bind_tools(args.target, args.revision)
