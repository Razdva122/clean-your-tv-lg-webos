"""Shared, unpersonalized package identities for new installations only."""

HOME = 'click.cytv.home'
HELPER = 'click.cytv.helper'
HOME_SERVICE = HOME + '.renewal'
HELPER_SERVICE = HELPER + '.service'
NO_ROOT_SETUP = 'click.cytv.setup'
ROOT_INSTALLER = 'click.cytv.installer'

HOME_VERSION = '1.30.0'
HELPER_VERSION = '0.11.32'
GRAPHICS = {'1920x1080': 'launcher.ipk', '1280x720': 'launcher-720p.ipk'}

ROOT_HOME = 'click.cytv.root.home'
ROOT_UPDATER = 'click.cytv.root.updater'
SYSTEM_UPDATER = 'click.cytv.system.updater'
ROOT_OVERLAY = 'click.cytv.root.overlay'
ROOT_RIBBON = 'click.cytv.root.ribbon.popup'
HOME_OVERLAY = 'click.cytv.overlay'
HOME_RIBBON = 'click.cytv.ribbon'
SCREENSAVER = 'click.cytv.screensaver'

# Only active component references in a fresh build. In particular, the
# retired Home-only updater, beta IDs and old setup programs are not aliases.
CURRENT_COMPONENTS = {
    'com.cleanyourtv.root.preview': ROOT_HOME,
    'com.cleanyourtv.root.updater': ROOT_UPDATER,
    'com.cleanyourtv.system.updater': SYSTEM_UPDATER,
    'com.cleanyourtv.root.ribbon.popup': ROOT_RIBBON,
    'com.cleanyourtv.screensaver': SCREENSAVER,
    'com.gathin.tvhome.ribbon': HOME_RIBBON,
    'com.gathin.tvhome': HOME,
    'com.local.nativehome': HELPER,
}
ROOT_CONFLICTS = (ROOT_HOME, ROOT_UPDATER, SYSTEM_UPDATER, ROOT_RIBBON, ROOT_OVERLAY, HOME_RIBBON, HOME_OVERLAY,
                  SCREENSAVER, ROOT_INSTALLER)
OVERLAY_GRAPHICS = {'1920x1080': 'overlay.ipk', '1280x720': 'overlay-720p.ipk'}
