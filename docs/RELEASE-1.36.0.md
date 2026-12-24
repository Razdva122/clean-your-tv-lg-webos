# v1.36.0

- Home now supports Hungarian. Choose **Magyar** in the language settings or use the TV language.
- No-root Home responds sooner to Magic Remote presses and hands control to LG Settings when it opens. The Helper handles repeated IR Home reports, short Back presses and wake-up more reliably. An explicit Stop still requires a deliberate Start.
- Root setup selects a package for the TV runtime and Home backend. Node.js 0.12.2 and compositor Home remain experimental. They cannot use signed product updates on the TV or through the computer. Compositor Home requires a fresh setup. Keep the saved connection and recovery data.
- During an approved Root reinstall, leave the desktop installer open if SSH disconnects during removal. It checks the original operation before continuing. If removal remains unconfirmed, stop and follow the [recovery instructions](MAINTENANCE.md).
- Root Home ignores stale tile actions after closing and handles repeated screensaver previews. Update recovery distinguishes an unconfirmed installation or rollback from a confirmed one.
- The installer explains storage limits, startup checks, interrupted transfers and Home diagnostics. On the affected firmware with SDK 4.10.0, it blocks a same-version Ribbon reinstall that could leave Home unusable.
- The experimental TV Installer respects Home Chooser when selecting who controls Home. The standalone Homebrew Installer still requires separate review and hardware acceptance for catalog distribution.

See [installation](INSTALL.md), [controls](CONTROLS.md), [recovery](RECOVERY.md) and the [verification record](history/2026-12-24-candidate-1193-verification.md).

| Component | v1.35.0 | v1.36.0 |
| --- | --- | --- |
| cytv installer | 0.29.0 | 0.30.0 |
| Home FHD/HD | 1.26.0 | 1.27.0 |
| Home Helper | 0.11.14 | 0.11.15 |
| Root edition | 0.31.0 | 0.32.0 |
| Both edition Updaters | 0.6.17 | 0.6.18 |
| Android installer / versionCode | 0.26.0 / 65 | 0.27.0 / 66 |
| Screensaver | 0.0.8 | 0.0.8 |
| System Updater supervisor | 1.2.13 | 1.2.13 |
| System Updater Engine | 1.2.26 | 1.2.27 |
