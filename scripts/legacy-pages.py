"""Generate compatibility routes for the original project Pages address."""
import argparse
from html import escape
from pathlib import Path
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


# Browser paths published before the website moved to cytv.click.
LOCALES = 'cs de en es fr hi it ko pl pt-BR ru zh-Hans zh-Hant'.split()
SECTIONS = (
    '', 'compatibility/', 'editions/', 'help/', 'install/', 'themes/', 'articles/',
    'articles/change-lg-webos-home-screen/', 'articles/lg-developer-mode/',
    'articles/lg-tv-home-screen-ads/', 'articles/root-vs-no-root/',
)


def build(output):
    output.mkdir(parents=True)
    routes = ['', 'demo/', 'demo/launcher/', 'demo/root-launcher/', 'support/homebrew/']
    routes.extend(f'{locale}/{section}' for locale in LOCALES for section in SECTIONS)
    for route in routes:
        dest = output / route / 'index.html'
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(redirect(route), encoding='utf-8')
    (output / '404.html').write_text(redirect(''), encoding='utf-8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    build(args.output)
