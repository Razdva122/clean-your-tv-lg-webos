# v1.36.0

- Home now supports Hungarian. Choose **Magyar** in the language settings or use the TV language.
- No-root Home responds sooner to Magic Remote presses and hands control to LG Settings when it opens. The Helper handles repeated IR Home reports, short Back presses and wake-up more reliably. An explicit Stop still requires a deliberate Start.
- Root setup selects a package for the TV runtime and Home backend. Node.js 0.12.2 and compositor Home remain experimental. They cannot use signed product updates on the TV or through the computer. Compositor Home requires a fresh setup. Keep the saved connection and recovery data.
- During an approved Root reinstall, leave the desktop installer open if SSH disconnects during removal. It checks the original operation before continuing. If removal remains unconfirmed, stop and follow the [recovery instructions](MAINTENANCE.md).
- Root Home ignores stale tile actions after closing. The screensaver service can retire a dismissed preview before the next request. Update recovery distinguishes an unconfirmed installation or rollback from a confirmed one.
- The installer explains storage limits, startup checks, interrupted transfers and Home diagnostics. On the affected firmware with SDK 4.10.0, it blocks a same-version Ribbon reinstall that could leave Home unusable.
- The experimental TV Installer respects Home Chooser when selecting who controls Home. The standalone Homebrew Installer still requires separate review and hardware acceptance for catalog distribution.

## Known limitations on the LG C3

- After a power cut, Root Home opened and triple Home returned control to LG, but the guardian still reported that it was waiting for input. Keep the saved computer connection available for [recovery](RECOVERY.md).
- Screensaver Preview may stay enabled without opening over LG Home and Live TV. See [#1222](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/1222).
- On No-root, use a short OK on the settings icon. Holding OK may change a switch. Browser playback may continue behind Home. One network Home press from Live TV missed the popup. The physical Home press worked.
- No-root removal can stop if Home Chooser left the system Home selection empty. Keep the original operation and recovery data. [On the test C3](history/2026-12-24-candidate-1193-verification.md#owner-approved-lg-home-selection-and-continuation), explicitly selecting the already active LG Home allowed removal to continue.
- If Root rollback returns an error, check the operation status before taking further action. On the C3 the original rollback completed after the reply was lost.

See [installation](INSTALL.md), [controls](CONTROLS.md), [recovery](RECOVERY.md) and the [verification record](history/2026-12-24-candidate-1193-verification.md#qa-exit-reconciliation-for-51622575349-attempt-1).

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
