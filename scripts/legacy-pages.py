"""Generate compatibility routes for the original project Pages address."""
import argparse
from html import escape
import json
from pathlib import Path
import shutil
from urllib.parse import quote

ORIGIN = 'https://cytv.click/'


def redirect(path):
    canonical = escape(ORIGIN + quote(path.removesuffix('index.html')))
    return f"""<!doctype html>
<html lang="en"><head>
<meta charset="utf-8">
<meta name="referrer" content="no-referrer">
<title>Clean Your TV</title>
<link rel="canonical" href="{canonical}">
<script>
var prefix = '/clean-your-tv-lg-webos';
var path = location.pathname;
var target = new URL('{ORIGIN}');
if (path.indexOf(prefix + '/') === 0) target.pathname = path.slice(prefix.length);
target.search = location.search;
target.hash = location.hash;
location.replace(target.href);
</script>
<noscript><meta http-equiv="refresh" content="0;url={canonical}"></noscript>
</head><body><a href="{canonical}">Continue to Clean Your TV</a></body></html>
"""


def verify_catalogs(site):
    for directory, short, slugs in [('installers', 'get', ['root', 'no-root']),
                                    ('components', 'ipk', ['home', 'helper'])]:
        legacy = site / 'homebrew' / directory
        index = json.loads((legacy / 'apps.json').read_bytes())
        for card, slug in zip(index['packages'], slugs, strict=True):
            base = ORIGIN + short + '/' + slug
            manifest = json.loads((legacy / (slug + '.json')).read_bytes())
            if (card['manifestUrl'] != base + '.json' or card['iconUri'] != base + '.png'
                    or manifest['id'] != card['id'] or manifest['iconUri'] != card['iconUri']):
                raise ValueError(f'Unexpected Homebrew entry for {slug}')
            for name in ('apps.json', slug + '.json', slug + '.png'):
                if (legacy / name).read_bytes() != (site / short / name).read_bytes():
                    raise ValueError(f'Inconsistent Homebrew alias for {name}')


def build(site, output):
    verify_catalogs(site)
    output.mkdir(parents=True)
    for source in site.rglob('*'):
        path = source.relative_to(site)
        if any(part.startswith('.') for part in path.parts):
            continue
        if source.is_symlink():
            raise ValueError(f'Unexpected symlink: {path}')
        if not source.is_file():
            continue
        dest = output / path
        if source.name in ('index.html', '404.html') or (
                source.suffix == '.html' and len(path.parts) > 1):
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_text(redirect('' if path.as_posix() == '404.html' else path.as_posix()))
        elif (path.parts[0] in ('assets', 'demo', 'homebrew', 'ipk', 'get')
              or source.name in ('robots.txt', 'sitemap.xml')):
            # JSON clients cannot execute a redirect. Keep relative dependencies too.
            if source.suffix == '.json':
                json.loads(source.read_bytes())
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, dest)
    for name in ('index.html', '404.html', 'demo/index.html', 'support/homebrew/index.html',
                 'demo/preview/themes.json', 'sitemap.xml'):
        if not (output / name).is_file():
            raise ValueError(f'Missing legacy route: {name}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('site', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    build(args.site, args.output)
