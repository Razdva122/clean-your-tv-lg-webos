# v1.37.0

- Classic moves its glow with focus. Minimal updates to 1.1.0. Home can display large wallpaper posters at reduced decoding resolution.
- No-root yields to LG Settings and Input, keeps Home requests during Live TV transitions and dismisses its popup when Helper stops. On repeat Home, CYTV keeps the current screen visible while checking the request. With a recently confirmed fullscreen theme, Helper can pause video in the LG browser before opening Home. The Helper handles offline startup and avoids a shutdown crash on older Node runtimes.
- Root distinguishes input rescans from held keys and explains when screensaver preview is unavailable. System Updater checks the original rollback transaction after a lost reply.
- Desktop, CLI and Android installers offer an optional project link after installation.
- Homebrew has separate Root and No-root Setup entries. Root can hand Home control to Home Chooser. No-root guides the user through Home and Helper. See the [installation instructions](../README.md).
- Root keeps a healthy Home session running when the TV repeats its startup notification before an update saves the Home setting.

## Availability

When updating from an earlier Root version, the old startup handler can still switch Home control off before replacement. If the updater reports a change in Home control, check the setting in Root and retry. The updater does not turn Home control on against your choice.

Homebrew catalog promotion requires separate review and hardware acceptance. On our LG C3 with No-root and digital TV (DTV) saved as the last input, LG Home appeared first. CYTV opened automatically a few seconds later. An early Home press may have no visible effect while Helper starts. Once CYTV appeared, Home worked normally.

On the C3 Homebrew test build, startup from HDMI could briefly show LG Home. Cold boot could stay on HDMI until Home was pressed. These observations do not establish behavior on other models.

| Component | v1.36.0 | v1.37.0 |
| --- | --- | --- |
| cytv installer | 0.30.0 | 0.31.0 |
| Home FHD/HD | 1.27.0 | 1.28.0 |
| Home Helper | 0.11.15 | 0.11.22 |
| Root edition | 0.32.0 | 0.33.0 |
| Both edition Updaters | 0.6.18 | 0.6.19 |
| Android installer / versionCode | 0.27.0 / 66 | 0.28.0 / 67 |
| Screensaver | 0.0.8 | 0.0.8 |
| System Updater supervisor | 1.2.13 | 1.2.13 |
| System Updater Engine | 1.2.27 | 1.2.29 |
