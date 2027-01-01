"""Derive a matched 1080p Home and screensaver from the verified No-root IPKs."""
import hashlib
import json

from . import package


HOME = 'usr/palm/applications/com.gathin.tvhome/'
SAVER = 'usr/palm/applications/' + package.SCREENSAVER_APP + '/'
RECIPE = HOME + 'screensaver-companion/manifest.json'
RIBBON = 'themes/ribbon/'
OMITTED = ('backgrounds/alpine-video.mp4', 'backgrounds/ribbon-video.mp4')


def _project_apps():
    from .no_root_cleanup import APPS
    return (*APPS, package.TILE_APP, package.ROOT_APP, 'com.cleanyourtv.root.updater',
            'com.cleanyourtv.system.updater', 'com.cleanyourtv.root.ribbon.popup',
            'click.cytv.overlay', 'click.cytv.root.overlay')


def clear_catalog(rows):
    excluded = _project_apps()
    return (isinstance(rows, list) and 0 < len(rows) <= 300
            and all(isinstance(row, dict) and isinstance(row.get('id'), str)
                    and row['id'] and row['id'] == row['id'].strip() and row['id'] not in excluded
                    for row in rows))


def inventory_blocker(tv):
    if getattr(tv, 'clear_media_catalogs', False) is not True:
        return 'app-catalogs'
    if getattr(tv, 'inputs_available', False) is not True:
        return 'tv-inputs'
    return None


def _registrations_checked(observed):
    """Missing peer directories are distinct from an unreadable registration."""
    from .no_root_cleanup import APPS
    if observed.get('legacy_registrations_unverified', False) is False:
        return not observed.get('legacy_public_only')
    if (observed.get('legacy_layout') is not True or observed.get('legacy_public_only') is not True
            or observed.get('legacy_registrations_unverified') is not True):
        return False
    present = observed.get('legacy_registered')
    absent = observed.get('legacy_registration_absent')
    return (isinstance(present, list) and isinstance(absent, list)
            and len(present) + len(absent) == 3
            and all(app in present or app in absent for app in APPS[:3]))


def installation_blocker(installer):
    """Return only a fixed diagnostic code. Never expose a device path or app ID."""
    from .no_root_cleanup import APPS, _device, _exact_developer_app
    if installer.store.pending(installer.profile):
        return 'pending'
    listed = installer.installed_apps()
    # An empty developer catalog is normal. Require independent path and owner checks.
    project = _project_apps()
    if listed and not clear_catalog(listed):
        return 'project-listed' if any(row['id'] in project for row in listed) else 'catalog'
    if not all(installer.app_paths_absent(app) for app in project):
        return 'project-path'
    observed = _device(installer, 'inventory', guard=True, pending={})
    if observed.get('blocked') != []:
        return 'inspection-blocked'
    if observed.get('root_present') != []:
        return 'root-path'
    if observed.get('resident_installer') is not False or observed.get('staging_ids') != []:
        return 'installer-state'
    if observed.get('external_update_hint', False) is not None:
        return 'update-state'
    if observed.get('footprints') != [] or observed.get('protected_targets') != []:
        return 'project-path'
    if observed.get('startup_services') != [] or observed.get('legacy_registered') != []:
        return 'registration'
    if observed.get('present') != []:
        return 'project-residue'
    if not _registrations_checked(observed):
        return 'legacy-unverified'
    # On a restricted view also veto an app visible only through the system
    # app manager. Its absence alone can never authorize an installation.
    if observed.get('legacy_public_only'):
        from .errors import UserError
        try:
            if any(_exact_developer_app(installer, app) for app in APPS):
                return 'project-listed'
        except UserError as error:
            if error.reason_code != 'cleanup-check-failed':
                raise
            return 'inspection-blocked'
    return None


def possible_hd_install(pending):
    # A missing capsule cannot authenticate a mode. This hint only blocks
    # fallback to cleanup, and never authorizes a request.
    if not isinstance(pending, dict):
        return False
    if pending.get('action') == 'install' and pending.get('hd_only') is True:
        return True
    paths = pending.get('expected')
    return (pending.get('action') == 'install' and isinstance(paths, dict)
            and any(p.endswith('/' + SAVER + 'backgrounds/ribbon-video-1080p.mp4') for p in paths)
            and not any(p.endswith('/' + SAVER + 'backgrounds/ribbon-video.mp4') for p in paths))


def removal_scope(installer, original, removal=None):
    """Only the verified successful prefix can be a cleanup target.

    Read the original reservation without publishing a cancellation fence
    before accepting a new goal. Never infer delivery from catalog presence.
    """
    from . import no_root_observer as observer
    from .no_root_cleanup import _device

    value = observer.capsule(installer, original)
    if not value.get('hd_only'):
        observer.refuse()
    status = observer.snapshot(installer, value)
    if (status['reservation'] not in (('active', 'prepared', 'busy') if removal else ('active', 'prepared'))
            or 'unknown' in status['configuration'].values()):
        observer.refuse()
    confirmed = {}
    gap = False
    for index, slot in enumerate(status['slots']):
        if slot.get('reason'):
            observer.refuse()
        if slot['submission'] == 'prepared' and slot['terminal'] == 'none':
            gap = True
            continue
        if gap or slot['submission'] != 'claimed-possibly-submitted' or slot['terminal'] != 'success':
            observer.refuse()
        confirmed[value['plan']['slots'][index]['app']] = index

    if removal and removal.get('hd_slots') != list(confirmed):
        observer.refuse()
    removed = (removal or {}).get('removals', {})
    if any(app not in confirmed or state != 'terminal' for app, state in removed.items()):
        observer.refuse()
    remaining = set(confirmed).difference(removed)
    project = _project_apps()
    listed = installer.installed_apps()
    if any(row['id'] != row['id'].strip() for row in listed):
        observer.refuse()
    rows = [row for row in listed if row['id'] in project]
    if len(rows) != len(remaining) or {row['id'] for row in rows} != remaining:
        observer.refuse()
    for app in project:
        if app in remaining:
            observer.readback(installer, value, confirmed[app])
        else:
            installer.verify_absent(app)

    # inspect_only validates the original owner without publishing a fence.
    probe = removal or {'previous': original, 'removal_operation': original['observer_operation']}
    observed = _device(installer, 'inventory', guard=True, pending=probe, inspect_only=True)
    if (not observed.get('cancellation', {}).get('reservation')
            or observed['cancellation'].get('interrupted')
            or observed.get('blocked') != [] or observed.get('root_present') != []
            or not _registrations_checked(observed) or observed.get('external_update_hint')
            or set(observed['footprints']) != remaining
            or not set(observed['legacy_registered']).issubset(remaining)
            or not set(observed['staging_ids']).issubset({original['observer_operation']})):
        observer.refuse()
    if installer.store.pending(installer.profile) != (removal or original):
        observer.refuse()
    return list(confirmed)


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
