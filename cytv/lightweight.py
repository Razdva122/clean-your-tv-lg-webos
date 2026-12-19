"""Derive a matched 1080p Home and screensaver from the verified No-root IPKs."""
import hashlib
import json

from . import package


HOME = 'usr/palm/applications/com.gathin.tvhome/'
SAVER = 'usr/palm/applications/' + package.SCREENSAVER_APP + '/'
RECIPE = HOME + 'screensaver-companion/manifest.json'
RIBBON = 'themes/ribbon/'
OMITTED = ('backgrounds/alpine-video.mp4', 'backgrounds/ribbon-video.mp4')


def _encoded(value):
    return (json.dumps(value, indent=2) + '\n').encode()


def _mark(document):
    if not document.startswith(b'<!DOCTYPE html><html') or document.count(b'<html') != 1:
        raise ValueError('Unexpected packaged web document')
    return document.replace(b'<html', b'<html data-cytv-video="1080p"', 1)


def _trim_wallpaper(files):
    registry = json.loads(files[HOME + 'builtin-themes.json'])
    entry, = [item for item in registry['themes'] if item['id'] == 'builtin:ribbon']
    path = HOME + RIBBON + 'cytv-theme.json'
    if entry['url'] != RIBBON + 'cytv-theme.json' or hashlib.sha256(files[path]).hexdigest() != entry['digest']:
        raise ValueError('Unexpected bundled Ribbon descriptor')
    theme = json.loads(files[path])
    variants = theme['wallpaperVideo']['variants']
    uhd, = [v for v in variants if v['quality'] == '4k']
    hd, = [v for v in variants if v['quality'] == '1080p']
    if len(variants) != 2:
        raise ValueError('Unexpected bundled Ribbon videos')
    for variant in (hd, uhd):
        relative = 'videos/' + variant['quality'] + '-' + variant['sha256'] + '.mp4'
        if (variant['path'] != relative or
                hashlib.sha256(files[HOME + RIBBON + relative]).hexdigest() != variant['sha256']):
            raise ValueError('Invalid bundled Ribbon video')
    inventory = json.loads(files[HOME + 'builtin-theme-files.json'])
    inventory.remove(RIBBON + uhd['path'])
    files[HOME + 'builtin-theme-files.json'] = _encoded(inventory)
    del files[HOME + RIBBON + uhd['path']]
    del files[HOME + 'wallpapers/black-hole-stream.mp4']
    theme['wallpaperVideo']['variants'] = [hd]
    files[path] = _encoded(theme)
    entry['digest'] = hashlib.sha256(files[path]).hexdigest()
    files[HOME + 'builtin-themes.json'] = _encoded(registry)


def _trim_screensaver(home, saver):
    recipe = json.loads(home[RECIPE])
    sources = recipe['files']
    # Keep the installed popup byte-for-byte reproducible from Home, including
    # the inline renderer. Ribbon shares its video with the bundled theme.
    assets = {name[len(SAVER):]: data for name, data in saver.items() if name.startswith(SAVER)}
    if (recipe['schema'] != 1 or sources['index.html'] != HOME + 'screensaver-companion/files/index.html'
            or recipe['version'] != json.loads(assets['appinfo.json'])['version']
            or set(sources) != set(assets)
            or any(not source.startswith(HOME) or home.get(source) != assets[name]
                   for name, source in sources.items())):
        raise ValueError('Mismatched screensaver companion')
    for name in OMITTED:
        source = sources.pop(name)
        if source == HOME + 'screensaver-companion/files/' + name:
            del home[source]
        elif not (name == 'backgrounds/ribbon-video.mp4' and source.startswith(HOME + RIBBON + 'videos/4k-')):
            raise ValueError('Unexpected screensaver media source')
        del saver[SAVER + name]
    home[sources['index.html']] = saver[SAVER + 'index.html'] = _mark(saver[SAVER + 'index.html'])
    recipe['schema'] = 2
    home[RECIPE] = _encoded(recipe)


def compact(bundles):
    """Keep package identities, personalization, other components and slot names."""
    home = package.data_files(bundles['launcher.ipk'])
    saver = package.data_files(bundles[package.SCREENSAVER_IPK])
    _trim_screensaver(home, saver)
    _trim_wallpaper(home)
    home[HOME + 'index.html'] = _mark(home[HOME + 'index.html'])
    sources = json.loads(home[RECIPE])['files']
    if any(home.get(path) != saver[SAVER + name] for name, path in sources.items()):
        raise ValueError('Incomplete lightweight screensaver recipe')
    selected = bundles.copy()
    for name, files in (('launcher.ipk', home), (package.SCREENSAVER_IPK, saver)):
        selected[name] = package.repack(bundles[name], files, shared_directories=name == 'launcher.ipk')
    return selected
