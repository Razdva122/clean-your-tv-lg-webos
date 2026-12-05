#!/usr/bin/env python3
"""Check the frozen candidate README against the policy on origin/main."""
import argparse
import json
from pathlib import Path
import runpy
import subprocess
import tempfile


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('candidate', help='Frozen candidate commit SHA')
    candidate = parser.parse_args().candidate
    root = Path.cwd()
    trusted = subprocess.check_output(
        ['git', 'rev-parse', '--verify', 'refs/remotes/origin/main^{commit}'],
        cwd=root, text=True,
    ).strip()
    with tempfile.TemporaryDirectory(prefix='cytv-readme-preflight-') as directory:
        export = Path(directory)
        for name in ('release-flow.py', 'release-inputs.py'):
            (export / name).write_bytes(subprocess.check_output(
                ['git', 'show', f'{trusted}:scripts/{name}'], cwd=root,
            ))
        policy = runpy.run_path(str(export / 'release-flow.py'))
        read_at = policy['read_at']
        policy['validate_readme'](
            read_at(candidate, 'README.md', root),
            json.loads(read_at(candidate, 'release-versions.json', root)),
        )
    print(f'Candidate README at {candidate} matches release policy at {trusted}.')


if __name__ == '__main__':
    main()
