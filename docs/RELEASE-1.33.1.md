# v1.33.1

- No-root gives the input relay its full readiness window after startup. Home diagnostics distinguish an accepted IR Home launch from a Home window that was actually seen in the foreground. The black-screen path reported after Live TV in #818 remains open.
- In No-root Home settings, the Helper panel distinguishes a verified running process from an unavailable Home control status. When webOS accepts **Open LG Home**, Clean Your TV releases its popup and restores the saved focus on the next visit.
- Root Home keeps package validation out of the input heartbeat callback, waits for input recovery within the guarded activation window, and restores stock routing if activation fails. The reported standby and recovery behavior on LG 43UR7800PSB still needs device confirmation.
- The standalone Root Updater can briefly wait for the verification worker before recording launcher health. Desktop diagnostics distinguish unconfirmed forward and rollback results, report what webOS can establish about the Root launcher, and identify unavailable foreground checks during removal. These changes do not resolve already-retained operations with an unknown outcome.
- The desktop installer estimates Cache and Code Cache directly under `/var/lib/wam` when the Default profile directory is absent. This improves the estimate. The native cleanup issue remains open.

Physical confirmation is deferred for IR Home on LG 55UQ75006LF (#818) and standby on LG 43UR7800PSB (#983). The project LG C3 passed the Root standby and Home recovery retest.

See the [installation guide](INSTALL.md), [controls](CONTROLS.md), [recovery guide](RECOVERY.md), and [release record](https://github.com/Razdva122/clean-your-tv-lg-webos/pull/1001) for device results and limitations. The single-package Homebrew pilot remains deferred.

| Component | v1.33.0 | v1.33.1 |
| --- | --- | --- |
| cytv installer | 0.27.0 | 0.27.1 |
| Home FHD/HD | 1.24.0 | 1.24.1 |
| Home Helper | 0.11.11 | 0.11.12 |
| Root edition | 0.29.0 | 0.29.1 |
| Both edition Updaters | 0.6.13 | 0.6.14 |
| Android installer / versionCode | 0.24.3 / 61 | 0.24.4 / 62 |
| System Updater supervisor | 1.2.13 | 1.2.13 |
| System Updater Engine | 1.2.22 | 1.2.23 |
