# v1.32.0

- Select Ribbon in Home settings to open your cards over a supported app or input. Back closes the strip and returns to the same screen. Hold OK on a card to move it. Home still shows the selected wallpaper and cards at startup (#907).
- Home prepares saved appearance while it restores the profile. The updated System Updater can confirm a profile that was already applied with a compact reply, and still performs full recovery when needed (#941).
- To move an older standalone Root installation to Ribbon, use **Update Root from this computer** in cytv. Root or No-root on a rooted TV with a compatible System Updater can use **Software updates → Update all**. Use the computer installer for No-root on an unrooted TV. The experimental single-tile gen2 migration uses cytv and preserves the profile. A completed gen2 migration is one-way (#907).
- Root monitors eligible IR and Magic Remote channels independently for emergency Home recovery. The compositor Root Home package declares Quick Start+ support, and the guardian retries a heartbeat read interrupted by an atomic write (#912, #928, #930).
- The desktop installer shows which startup check is running and when it is waiting for your report after pressing Home. No-root removal can resume after a factory `/tmp` mode change or a restart that reuses the kernel boot ID. If old Developer Mode access is unavailable, the installer can offer full removal over a saved Root connection (#926, #931, #932).

See the [update guide](UPDATES.md) and [release record](https://github.com/Razdva122/clean-your-tv-lg-webos/pull/929) for device evidence and limitations. The Quick Start+ declaration does not resolve every standby or boot recovery case. Hardware confirmation of IR emergency recovery on the reported UP750 is pending.

Cold Root Home remained several seconds on the tested C3. System Updater replacement can stop if a previous replacement record references a missing recovery archive. In that case, keep the current installation and its recovery state and use the installer’s **Status** action. The verified C3 result used a clean installation.

| Component | v1.31.1 | v1.32.0 |
| --- | --- | --- |
| cytv installer | 0.26.1 | 0.26.3 |
| Home FHD/HD | 1.23.2 | 1.23.8 |
| Home Helper | 0.11.9 | 0.11.10 |
| Root edition | 0.27.1 | 0.28.2 |
| Both edition Updaters | 0.6.11 | 0.6.12 |
| Android installer / versionCode | 0.24.1 / 59 | 0.24.2 / 60 |
| System Updater Engine | 1.2.19 | 1.2.21 |
