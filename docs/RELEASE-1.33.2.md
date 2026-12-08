# v1.33.2

- No-root Home and Root Home keep the first launch request when webOS hides the window during preload. Both launchers let a held **OK** press finish picking up or placing a tile even when the tile also receives a click. Root keeps the already-open full Home visible when a repeated launch arrives while webOS is still showing its startup screen.
- No-root Helper waits for the Magic Remote input while restarting from a confirmed **Start Helper** after triple Home. A new Stop still interrupts discovery.
- The computer and Android installers check the expansion budget for optional TV Python before downloading it and recheck free space with the actual normalized archive size before uploading. The Root Beta migration preserves the owner-only executable mode of its support file.
- The standalone Root Updater records a matching package completion before cleaning up its observer so recovery can use that result. **Check TV status** can report a verified active Root Updater failure even without a receipt on the computer. Existing unconfirmed operations still require the supported recovery procedure.
- The Root installer recognizes a verified clean removal and allows a fresh installation.
- Root removal on webOS 5 can use the factory Home ribbon route after a refused stock launch when the factory handler, foreground window and Home routing can all be verified. See the [recovery guide](RECOVERY.md).
- The [device catalog](COMPATIBILITY.md) includes additional public reports, with the checks and limits recorded for each TV. The single-package Homebrew pilot remains deferred.

See the [installation guide](INSTALL.md), [controls](CONTROLS.md), and [release record](https://github.com/Razdva122/clean-your-tv-lg-webos/pull/1019) for procedures and verification status. Confirmation of the original reports on the affected TVs remains open where linked in the release record.

| Component | v1.33.1 | v1.33.2 |
| --- | --- | --- |
| cytv installer | 0.27.1 | 0.27.2 |
| Home FHD/HD | 1.24.1 | 1.24.2 |
| Home Helper | 0.11.12 | 0.11.13 |
| Root edition | 0.29.1 | 0.29.2 |
| Both edition Updaters | 0.6.14 | 0.6.15 |
| Android installer / versionCode | 0.24.4 / 62 | 0.24.5 / 63 |
| System Updater supervisor | 1.2.13 | 1.2.13 |
| System Updater Engine | 1.2.23 | 1.2.24 |
