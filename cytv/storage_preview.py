"""Desktop-only storage estimate using a saved Developer Mode connection."""
from contextlib import closing

from . import lightweight, package, storage
from .errors import UserError
from .operations import Installer
from .root_runtime import _blocking_operations
from .transport import SSH
from .tv import SSAP


def eligible(profile):
    return profile['edition'] == 'no-root' and not profile.get('connection')


def _snapshot(installer, write, checkpoint):
    installer.select_graphics()
    checkpoint()
    directory = installer.store.device_path(installer.profile)
    with SSAP(installer.profile['host'], directory, write, reuse_only=True) as tv:
        inventory = tv.inventory((installer.payload / 'fallback.png').read_bytes(),
                                 allow_missing_inputs=installer.may_omit_no_root_inputs)
        blocker = lightweight.inventory_blocker(tv)
    checkpoint()
    package.inventory_script(inventory)
    companion = package.screensaver_payload(installer.payload, installer.manifest)
    bundles, _, _ = installer.no_root_bundles(inventory, companion)
    return bundles, blocker


def _estimate(installer, write, checkpoint):
    unified = installer.manifest.get('unified_no_root') is True
    if unified:
        from .unified_no_root import selected_packages
        bundles, _, _ = selected_packages(installer)
    else:
        bundles, blocker = _snapshot(installer, write, checkpoint)
    checkpoint()
    write.heading('Full No-root package')
    try:
        storage.install_budget(bundles).verify(installer.remote, write)
    except storage.TVStorageShortfall:
        if unified:
            # The shared pair has no separate compact media variant.
            return
    else:
        write('No measured shortfall.')
        return
    checkpoint()
    detail = None
    if not blocker:
        try:
            detail = lightweight.installation_blocker(installer)
            if detail:
                blocker = 'installation-state'
        except UserError:
            blocker = 'installation-state'
    if blocker:
        for message in storage.media_messages(blocker, detail):
            write(message)
        return
    checkpoint()
    smaller = lightweight.compact(bundles)
    checkpoint()
    write.heading('1080p package')
    try:
        storage.install_budget(smaller).verify(installer.remote, write)
    except storage.TVStorageShortfall:
        write(storage.MEDIA_BLOCKERS['compact-shortfall'])
    else:
        write('No measured shortfall.')


def run(store, profile, payload, write, stop):
    """No setup dispatch, pairing fallback, receipt, staging or recovery."""
    def checkpoint():
        if stop.is_set():
            raise InterruptedError

    problem = 'The original saved TV connection is missing.'
    try:
        checkpoint()
        if not eligible(profile) or store.saved_profile(profile) != profile:
            raise ValueError
        with store.lock(profile):
            # require_idle would reconcile old receipts. Only inspect them here.
            if _blocking_operations(store, profile):
                write.error('Previous operation is unresolved.')
                return 2
            profile, _ = store.connection_profile(profile, create=False)
            problem = 'Use a complete installer build.'
            manifest = package.verify_payload(payload)
            legacy_media = manifest.get('lightweight_media') == 1 and manifest.get('screensaver')
            if 'single_tile' in manifest or (manifest.get('unified_no_root') is not True and not legacy_media):
                raise ValueError
            problem = 'Developer Mode SSH sign-in could not be verified.'
            checkpoint()
            with closing(SSH.connect(profile, store.device_path(profile), None, lambda *_: False,
                                     persist=False)) as remote:
                problem = 'Check the TV connection'
                installer = Installer(remote, store, profile, payload, manifest, write)
                checkpoint()
                _estimate(installer, write, checkpoint)
                checkpoint()
        return 0
    except Exception as error:
        if stop.is_set():
            return 130
        # Never display transport exceptions or raw inventory.
        problem = {
            'tv-storage-unavailable': 'Available TV storage could not be determined.',
            'pairing-required': 'No saved TV remote-control pairing is available.',
            'pairing-rejected': 'No saved TV remote-control pairing is available.',
            'graphics-unverified': 'TV graphics capability could not be verified. Installation has not started.',
            'invalid-pair-payload': 'Use a complete installer build.',
            'operation-active': 'Another cytv session is using this TV.',
            'pending-operation': 'Previous operation is unresolved.',
        }.get(getattr(error, 'reason_code', None), problem)
        write.error(problem)
        return 2
