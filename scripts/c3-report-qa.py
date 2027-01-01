#!/usr/bin/env python3
"""Compare the visible project C3 Report QR to the expected draft without opening any URL."""
import argparse
import io
import json
from pathlib import Path
import runpy
import sys
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parents[1]
TV = runpy.run_path(str(ROOT / 'scripts/tv-qa.py'))
TARGET = 'https://github.com/Razdva122/clean-your-tv-lg-webos/issues/new?body='


def compare(url, expected):
    if not url.startswith(TARGET) or any(c in url[len(TARGET):] for c in '&#?'):
        return ['destination']
    lines = unquote(url[len(TARGET):]).split('\n')
    if lines[:4] != ['Expected / actual:', '', 'Steps to reproduce:', ''] or len(lines) != 4 + len(expected):
        return ['structure']
    return [key for (key, value), line in zip(expected.items(), lines[4:]) if line != f'- {key}: {value}']


def inspect(args):
    from PIL import Image
    import zxingcpp
    host, mac, _ = TV['saved_profile'](TV['PROFILE'].expanduser())
    if TV['neighbor_mac'](host) != mac:
        host = TV['discover_matching_host'](mac)
    with Image.open(io.BytesIO(TV['capture_from_profile'](host, 'GRAPHIC'))) as image:
        codes = zxingcpp.read_barcodes(image, formats=zxingcpp.BarcodeFormat.QRCode)
        if len(codes) != 1:
            raise ValueError()
        url = codes[0].text
    versions = json.loads((ROOT / 'release-versions.json').read_text())
    root = args.edition == 'root'
    expected = {'TV': 'OLED55C3RLA', 'Firmware': args.firmware, 'webOS SDK': args.sdk,
                'Edition': 'Root' if root else 'No-root', 'Home': versions['root' if root else 'home'],
                'Helper': 'N/A' if root else versions['helper'], 'Theme': args.theme, 'UI': args.language}
    return compare(url, expected)


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('edition', choices=('root', 'no-root'))
    for option in ('firmware', 'sdk', 'language', 'theme'):
        parser.add_argument('--' + option, required=True)
    args = parser.parse_args()
    result = dict(status='blocked', phone_scan=False, browser_verified=False, release_acceptance=False)
    try:
        if sys.platform != 'darwin':
            raise ValueError()
        errors = inspect(args)
        result.update(status='mismatch' if errors else 'match', mismatched_fields=errors)
    except Exception:
        result['reason'] = 'check-dependencies-profile-and-visible-report-tab'
    print(json.dumps(result))
    return int(result['status'] != 'match')


if __name__ == '__main__':
    sys.exit(main())
