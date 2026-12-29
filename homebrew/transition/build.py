"""Private clean-install No-root catalog. Never rewrite a published feed."""
import argparse
from pathlib import Path
import runpy

HERE = Path(__file__).parent


def main():
    from homebrew.two_package import build

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--base-url', required=True)
    parser.add_argument('--resolution', default='1920x1080', choices=['1920x1080', '1280x720'])
    opts = parser.parse_args()
    catalog = runpy.run_path(str(HERE.parents[1] / 'single-home/build.py'))
    catalog['write_catalog'](opts.output, opts.base_url, build(opts.resolution, clean=True),
                             setup_version='1.0.8', resolution=opts.resolution, pair_setup=True, clean=True)


if __name__ == '__main__':
    main()
