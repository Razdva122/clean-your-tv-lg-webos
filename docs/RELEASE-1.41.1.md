# Clean Your TV v1.41.1

## Installation and diagnostics

- Desktop and console 0.35.1 give more detail when a No-root migration stops during cleanup. Keep the existing Home and Helper installed while you check the reported step. The diagnostic report distinguishes the current Home, Overlay and Helper packages.
- Root Setup 1.0.9 explains what to check when Homebrew Channel denies access. When you save a diagnostic report, Setup includes the installed Homebrew Channel version if webOS confirms it. If the TV withholds the version, you can still save the report.
- This release includes Android installer 0.32.1 (version code 72). Home, Helper, Root and the TV updater keep their previous component versions.

## Homebrew Root updates from v1.40.0

On original Root 0.34.3 installations made with Homebrew Setup 1.0.7 and Home Chooser, the installed update reader rejects the new signed update before it can download its replacement. Retrying **Update all** or updating Setup alone leaves the old reader in place.

The console now includes `cytv upgrade-root-reader` for [maintainer testing](https://github.com/Razdva122/clean-your-tv-lg-webos/blob/v1.41.1/docs/development/SYSTEM-SELF-UPDATE.md#homebrew-root-reader-transition). It checks eligibility and can replace the reader separately from the TV update. The full upgrade, settings retention and rollback still need verification on an eligible TV. Keep your installation and recovery data intact.

## Updating an older managed installation

- Eligible desktop Root installations can use a signed System update for their original package IDs. If removal was requested but never started, the installer may offer to cancel it. A removal already in progress needs recovery first.
- For an older managed No-root installation using Root SSH, select the saved No-root connection and enable updates for all TV components if needed. Use **Update all** in the TV update center when a matching signed offer is available.
- These paths require a matching installation and update channel. They do not convert a standalone Homebrew pair or a Developer Mode installation. Keep your recovery records and avoid mixing packages from different channels.

See [installation](https://github.com/Razdva122/clean-your-tv-lg-webos/blob/v1.41.1/docs/INSTALL.md), [updates](https://github.com/Razdva122/clean-your-tv-lg-webos/blob/v1.41.1/docs/UPDATES.md), [recovery](https://github.com/Razdva122/clean-your-tv-lg-webos/blob/v1.41.1/docs/RECOVERY.md) and [verification scope](https://github.com/Razdva122/clean-your-tv-lg-webos/blob/v1.41.1/docs/history/qa-1.41.1.md).
