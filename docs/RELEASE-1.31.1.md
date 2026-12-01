# v1.31.1

- Root recovery can resume a supported interrupted standalone update with the retained package and profile. Root cleanup stops an active No-root Helper before checking that its processes have exited, and can use a worker compatible with older TV Node versions (#891, #894, #913).
- Home Helper has a bounded time to confirm that its relay is ready. Root keeps configuration reads within the Home watchdog budget and reports more specific activation timeout information (#905, #911, #916).
- No-root can reuse LG's Live TV artwork when available over Root SSH. App icons retry supported HTTPS requests after a legacy TV TLS error. Home explains when TV storage cannot save a theme (#899, #900, #904, #920).
- Root's screensaver stays off HDMI. If No-root's screensaver popup is unavailable, Home can start the inline screensaver (#901, #915).
- Root retries an interrupted watchdog heartbeat read while the previous heartbeat is still valid. Root Home retries reporting activity once if the service fails to acknowledge it, and its automatic screensaver keeps the idle timer through a brief status refresh gap.
- Installer and app diagnostics describe Root cleanup journal inspection failures, UHD probe outcomes, No-root pending operations and Developer Mode renewal scheduling failures (#903, #906, #914, #919).

See the [release record](https://github.com/Razdva122/clean-your-tv-lg-webos/pull/893) for verified devices and remaining limitations.

| Component | v1.31.0 | v1.31.1 |
| --- | --- | --- |
| cytv installer | 0.26.0 | 0.26.1 |
| Home FHD/HD | 1.23.1 | 1.23.2 |
| Home Helper | 0.11.8 | 0.11.9 |
| Root edition | 0.27.0 | 0.27.1 |
| Both edition Updaters | 0.6.10 | 0.6.11 |
| Android installer / versionCode | 0.24.0 / 58 | 0.24.1 / 59 |
| System Updater Engine | 1.2.19 | 1.2.19 |
