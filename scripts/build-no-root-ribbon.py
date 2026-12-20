"""Build the canonical No-root Home and wire-compatible companion for focused testing."""
import argparse
import hashlib
from pathlib import Path
import re
import runpy

PROJECT = Path(__file__).resolve().parents[1]


def build(output, version, resolution, *, fullscreen_card=False):
    if not re.fullmatch(r'(?:0|[1-9][0-9]{0,3})(?:\.(?:0|[1-9][0-9]{0,3})){2}', version):
        raise ValueError('Expected a numeric webOS version')
    builder = runpy.run_path(str(PROJECT / 'scripts/build-cytv.py'))
    home, popup = builder['build_no_root_home'](*builder['no_root_home_sources'](), resolution,
                                                single_tile=True, version=version, fullscreen_card=fullscreen_card)
    archives = {'launcher.ipk': home, 'ribbon.ipk': popup}
    output.mkdir(parents=True, exist_ok=False)
    for name, raw in archives.items():
        (output / name).write_bytes(raw)
    (output / 'SHA256SUMS').write_text(''.join(hashlib.sha256(raw).hexdigest() + '  ' + name + '\n' for name, raw in archives.items()))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--version', required=True)
    parser.add_argument('--resolution', choices=['1920x1080', '1280x720'], default='1920x1080')
    parser.add_argument('--fullscreen-card', action='store_true',
                        help='Experimental #1136 CARD with a full background, no player overlay or popup preload')
    args = parser.parse_args()
    build(args.output, args.version, args.resolution, fullscreen_card=args.fullscreen_card)
