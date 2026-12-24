# v1.35.0

- Desktop can estimate No-root storage before installation. If the measured space falls short, the installer explains whether a smaller 1080p media set will fit.
- No-root Home improves remote focus after launching apps on webOS 4 and reduces visual effects on older Chromium 38 TVs. Helper diagnostics include the last reason for releasing Home control. An explicit Stop also disables startup until you start the Helper again.
- Root Home opens the full launcher on an ordinary relaunch and preserves the Home key’s Ribbon choice. The launcher refreshes app tiles when visible.
- Screensavers add a clock-only option, rotating ambient clock styles and night dimming. Preview controls return focus to settings.
- Root reinstallation keeps a verified Home choice and asks when the choice is unclear. Removal now recognizes a completed System Updater repair when its records match. On the affected W21U Home Chooser setup, follow the installer’s restart instruction before continuing removal.
- Recovery reports give more detail about Home readiness, storage and interrupted setup. Evidence from one TV does not establish support for other firmware. See the [verification record](history/2026-12-11-candidate-1053-verification.md).

See [installation](INSTALL.md), [controls](CONTROLS.md) and [recovery](RECOVERY.md).

| Component | v1.34.0 | v1.35.0 |
| --- | --- | --- |
| cytv installer | 0.28.0 | 0.29.0 |
| Home FHD/HD | 1.25.0 | 1.26.0 |
| Home Helper | 0.11.13 | 0.11.14 |
| Root edition | 0.30.0 | 0.31.0 |
| Both edition Updaters | 0.6.16 | 0.6.17 |
| Android installer / versionCode | 0.25.0 / 64 | 0.26.0 / 65 |
| Screensaver | 0.0.7 | 0.0.8 |
| System Updater supervisor | 1.2.13 | 1.2.13 |
| System Updater Engine | 1.2.25 | 1.2.26 |
