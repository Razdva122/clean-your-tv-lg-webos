"""Assemble the two short Homebrew feeds and their reviewed-build inputs without publishing."""
import argparse
import html
import json
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

from cytv import package
from homebrew import pages
from homebrew.build import ipk_control_lines, verify_no_root_control
from homebrew.component_catalog import SOURCE, encode, setup_script
from homebrew.pair_identity import CLEAN_SETUP, CLEAN_HOME, CLEAN_HELPER, CLEAN_WEBOS
from homebrew.transition.root import INSTALLER, ROOT, VERSION

SITE = 'https://cytv.click'
ROUTES = {'get': (INSTALLER, CLEAN_SETUP), 'ipk': (CLEAN_HOME, CLEAN_HELPER)}


SETUP_SUMMARIES = {
    'root': 'Set up a custom Home screen on an already rooted LG TV (webOS 5+).',
    'no-root': 'Set up Home without root. Keep LG Developer Mode active (webOS 4+).',
}


def descriptions(legacy, slug, release):
    # Reproduce the approved feeds through v1.39.0. Components keep their
    # installation steps and never link to the launcher gallery.
    if slug not in SETUP_SUMMARIES or tuple(map(int, release.split('.'))) <= (1, 39, 0):
        return {'shortDescription': pages.card_description(legacy)}
    return {
        'shortDescription': '<p>' + html.escape(SETUP_SUMMARIES[slug]) + '</p>',
        'fullDescriptionUrl': ('https://raw.githubusercontent.com/Razdva122/'
                               f'clean-your-tv-lg-webos/v{release}/homebrew/catalog/{slug}.html'),
    }


def stage(root, pair, output, release):
    pages.require(re.fullmatch(r'\d+\.\d+\.\d+', release), 'Invalid release')
    base = pages.RELEASES + 'v' + release + '/'
    output.mkdir()
    packages = output / 'packages'
    packages.mkdir()
    components = []
    for route, group in [('ipk', 'components'), ('get', 'installers')]:
        folder = output / route
        folder.mkdir()
        cards = []
        for app, (legacy, slug, title) in zip(ROUTES[route], pages.ROUTES[group], strict=True):
            is_root = app == INSTALLER
            arch = 'arm' if app == CLEAN_HELPER else 'all'
            if is_root:
                ipk = root / f'{app}_{VERSION}_all.ipk'
                meta = json.loads((root / 'homebrew-manifest.json').read_bytes())
                icon = (ROOT / 'assets/icons/setup-root.png').read_bytes()
                pages.require(meta['ipkUrl'] == base + ipk.name, 'Root release mismatch')
            else:
                ipk, = pair.glob(f'*/{app}_*_{arch}.ipk')
                meta = json.loads((ipk.parent / 'manifest.json').read_bytes())
                pages.require(ipk.parent.name == meta['ipkHash']['sha256'], 'Invalid staged digest')
            raw = ipk.read_bytes()
            version = meta['version']
            pages.require(re.fullmatch(r'\d+\.\d+\.\d+', version) and version != '0.0.0'
                          and ipk.name == f'{app}_{version}_{arch}.ipk'
                          and meta['id'] == app and meta['title'] == title
                          and meta['rootRequired'] is is_root and meta['sourceUrl'] == SOURCE
                          and meta['ipkSize'] == len(raw) and meta['ipkHash'] == {'sha256': pages.digest(raw)}
                          and meta['appDescription'].strip(), 'Mismatched package: ' + app)
            verify_no_root_control(raw, app, version, arch)
            if not is_root:
                files = package.data_files(raw)
                prefix = 'usr/palm/applications/' + app + '/'
                info = json.loads(files[prefix + 'appinfo.json'])
                pages.require(all(info[k] == meta[k] for k in ('id', 'type', 'version'))
                              and meta['installedSize'] == sum(map(len, files.values())), 'Invalid app metadata')
                icon = files[prefix + info['icon']]
                if app == CLEAN_SETUP:
                    pages.require(files[prefix + 'components.js'] ==
                                  setup_script(SITE, components, pair_setup=True, short=True),
                                  'Setup must open the packaged component catalog')
                else:
                    components.append({key: meta[key] for key in ('id', 'title', 'version')})
            if route == 'get':
                sizes = [s for s in ipk_control_lines(raw) if s.startswith('Installed-Size:')]
                pages.require(sizes == [f"Installed-Size: {meta['installedSize']}"], 'Wrong Setup size')
            url = f'{SITE}/{route}/{slug}'
            meta.update(iconUri=url + '.png', ipkUrl=base + ipk.name)
            cards.append(dict(id=app, title=title, iconUri=meta['iconUri'], manifestUrl=url + '.json',
                              **descriptions(legacy, slug, release),
                              requirements={'webosRelease': '>=5.0' if is_root else CLEAN_WEBOS}))
            (folder / (slug + '.png')).write_bytes(icon)
            (folder / (slug + '.json')).write_bytes(encode(meta))
            shutil.copyfile(ipk, packages / ipk.name)
        (folder / 'apps.json').write_bytes(encode({'packages': cards}))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('root', 'pair', 'output'):
        parser.add_argument('--' + name, type=Path, required=True)
    args = parser.parse_args()
    release = json.loads((ROOT / 'release-versions.json').read_bytes())['release']
    commit = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip()
    if args.output.exists():
        raise ValueError('Choose an unused output directory')
    args.output.parent.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory(dir=args.output.parent) as tmp:
        bundle = Path(tmp) / 'bundle'
        stage(args.root, args.pair, bundle, release)
        (bundle / 'build.json').write_bytes(encode(dict(release=release, source=commit)))
        sums = ''.join(f'{pages.digest(p.read_bytes())}  {p.relative_to(bundle).as_posix()}\n'
                       for p in sorted(bundle.rglob('*')) if p.is_file())
        (bundle / 'SHA256SUMS').write_text(sums)
        bundle.rename(args.output)


if __name__ == '__main__':
    main()
