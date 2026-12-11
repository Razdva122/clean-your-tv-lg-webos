# Development build 1.34.1

This opt-in build contains the integrated changes for #1053. The current public stable release remains v1.34.0. Download development installers from the associated GitHub Actions run. They are intended for focused feedback on reported problems.

- The Linux CLI retains an explicit webOS install rejection and its numeric code if independent completion is unavailable (#410). No hardware result is available for this change.
- Root diagnostics identify nonstandard KeyFilters and missing scripts, report the matched supervisor recovery decision, retain operation identity and expose storage and passive package evidence (#1056, #1057, #1061, #1065).
- Root Home opens in full on ordinary launch and the guardian reads a consistent heartbeat snapshot during replacement (#1058, #1060).
- Both editions improve screensaver selection and preview. Ambient glow rotates clock styles and dims at night (#1059, #1062).
- Home Helper turns off the power-on start when it stops (#1063).

For a previous interrupted Root install, use the installer's existing TV status action first. Save the standard diagnostic report if the requested status check returns one. Follow the troubleshooting guidance for your existing issue before repeating an install.

The single-package Homebrew pilot remains outside this build. Physical TV acceptance of Home routing, emergency stop, startup, guardian recovery and Helper rollback is pending.

| Component | Development package |
| --- | --- |
| cytv installer | 0.28.2 (Linux CLI only) |
| Home FHD/HD | 1.25.1 |
| Home Helper | 0.11.14 |
| Root edition | 0.30.1 |
| Both edition Updaters | 0.6.16 |
| Screensaver companion | 0.0.8 |
| Android installer / versionCode | 0.25.0-preview / 65 |
