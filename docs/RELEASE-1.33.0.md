# v1.33.0

- Home keeps your selected card or input when you return, refreshes the visible app catalog and HDMI status, and preserves unreadable layouts for recovery. Use the Magic Remote wheel to move across Home cards and Ribbon.
- Home prepares the saved profile and Ribbon earlier on startup. It keeps validated theme and wallpaper assets across foreground changes, and skips background work when the page is hidden. Wallpaper settings can generate a phone-transfer QR code on demand.
- No-root returns popup focus on Back, handles legacy Live TV and IR Home more reliably, and pauses desktop setup if the TV enters standby. Physical IR behavior on the reported C6 remains unverified.
- No-root recognizes fullscreen LG Home on affected firmware and can return to Clean Your TV after Back exits a watched app. The explicit LG Home action and emergency Stop use the observed LG Home app. Fresh app IDs can supplement the installer inventory without downloading icons. These paths were replayed offline. Back and the stock Home escape on the reported 49NANO866NA still need physical verification.
- On the TV Node 8.12.0 runtime, Home Helper requests a 30-second boot check, which can add up to 20 seconds to automatic cold-start recovery. Home's renewal and weather services load TLS when they first need the network. The CPU and remote-response changes still need measurement on the reported TV.
- Root Home chooses an adapter based on the compositor interfaces it can verify, and opens full Home when it cannot classify the app beneath Ribbon. W18H embedded Ribbon support has offline evidence for LG 65SK8000PLB with firmware 05.50.70. Installation, remote input and rollback on that model still require device verification.
- The desktop installer offers extended TV discovery, reports more specific Root activation and recovery failures, and can resume additional interrupted Root and No-root removal cases. The profile guardian can recover an expired trial without crashing. The standby heartbeat timeout reported on the LG 43UR7800PSB remains open.

See the [installation guide](INSTALL.md), [controls](CONTROLS.md), [recovery guide](RECOVERY.md), and [release record](https://github.com/Razdva122/clean-your-tv-lg-webos/pull/945) for device results and limitations. The single-package Homebrew pilot remains outside this release.

| Component | v1.32.0 | v1.33.0 |
| --- | --- | --- |
| cytv installer | 0.26.3 | 0.27.0 |
| Home FHD/HD | 1.23.8 | 1.24.0 |
| Home Helper | 0.11.10 | 0.11.11 |
| Root edition | 0.28.2 | 0.29.0 |
| Both edition Updaters | 0.6.12 | 0.6.13 |
| Android installer / versionCode | 0.24.2 / 60 | 0.24.3 / 61 |
| System Updater supervisor | 1.2.13 | 1.2.13 |
| System Updater Engine | 1.2.21 | 1.2.22 |
