# Clean Your TV v1.41.0

## Home and Ribbon

- Home uses a full-screen CARD. Ribbon opens a separate Overlay over the current app. Back closes the panel. Edit the layout and open settings in Home.
- Desktop Root keeps native Home handling unless you choose Home Chooser. C1 uses its compositor filter. If you use Home Chooser, choose the Overlay for Ribbon and the CARD for ordinary themes.
- No-root Helper recognizes a restored Overlay when the TV wakes. Physical Home, wake and recovery still require checks on the target firmware.
- When webOS restricts app information, Home checks compatibility directly with Overlay before enabling Ribbon.
- No-root Helper avoids repeated file checks on older webOS versions before the first Home request. High CPU usage reported in [#1403](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/1403) remains under investigation.
- Ribbon stays closed while you use the update dialog. After Back, a late catalog refresh no longer reopens the panel over Home.
- No-root can load installed apps when webOS withholds launch points. Ribbon can start even when the TV replaces every default tile.
- Selecting a built-in wallpaper no longer waits for the personal wallpaper service. Home retries a lost reply from Overlay once before reporting a compatibility problem.
- Native Root can read the latest valid activity signal while the controller refreshes it.

## Installation and recovery

- After a restart, Helper rechecks the input it manages and saves its recovery record with private permissions when the input still matches.
- When the TV hides installed versions, No-root Setup opens Homebrew for manual comparison. Stop if versions are uncertain. Use the desktop installer for an earlier pair.
- A fresh No-root installation includes Home, Overlay and Helper. Keep an existing two-package installation together. Use the guided migration only when the installer offers it with verified original packages. Do not add a single component by hand.
- Desktop Root with a separate Overlay offers Recovery in Software updates. Use the installer for version changes.
- After a verified switch from Root to No-root, the installer removes the matching No-root Overlay before completing cleanup.
- For native Desktop Root and C1, use verified removal before replacement. Removing an installation can reset preferences. Keep the matching installer and recovery records.
- The installer explains package conflicts, checks empty directories before reinstalling, and preserves uncertain installation outcomes for recovery. It can resume eligible interrupted Root Beta uploads.
- A supported Home Chooser installation needs LG Home selected before a supervised update or rollback. Desktop generation 1 has no signed transition to this layout.

See [installation](INSTALL.md), [updates](UPDATES.md), [recovery](RECOVERY.md) and [verification scope](history/qa-1.41.0.md).

| Component | Previous | Candidate |
| --- | --- | --- |
| Desktop and console | 0.34.0 | 0.35.0 |
| Home and Overlay | Home 1.30.0 | 1.31.0 |
| Helper | 0.11.32 | 0.12.0 |
| Root | 0.34.3 | 0.35.0 |
| Edition Updaters | 0.6.22 | 0.6.23 |
| Android | 0.31.0 (70) | 0.32.0 (71) |
