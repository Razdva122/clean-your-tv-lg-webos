# No-root Home focus handoff on webOS TV 6.x

The public report covers LG 50UP7000PUA, firmware 03.60.96, SDK 6.6.0 and a
standard IR remote. The owner installed Home 1.23.8 and Helper 0.11.10 from
v1.32.0 manually using LG Developer Mode tools. Installer platform is unknown.
The factory stack still listed the transparent Home popup above the YouTube card.
IR and network arrows moved Home's hidden focus. OK could launch another Home
tile. A manifest-only card workaround restored YouTube Back and Spotify Down.
The retry trace with `foreground com.gathin.tvhome` came from the card build.
[Public report and redacted trace](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/954)

## Offline firmware and package evidence

LG's 50UP7000PUA.AUSQ support page lists the matching 03.60.96 archive.
The ZIP passed integrity checking. Its SHA-256 is
`64e2a2b5ed4b24b59417cfadb1afab8d036a654908ce82a22b5703f11730236e`.
The EPK SHA-256 is
`e1920b3cf9ebd84ff25f8864c56c550d1a0581c6e498b1e8bc520280c1710e8d`.
The LM21A image identifies build `03.60.96.01-HE_DTV_W21A_AFADATAA` and SDK
6.6.0. epk2extract 4.8 at `a0ccd8a4b4f48d05675a4cddd233f8780ee36767` recorded
196 successful verification messages. unsquashfs 4.7.5 read the rootfs and BSP
file lists and the selected files from the rootfs.
[LG support](https://www.lg.com/us/support/product/lg-50UP7000PUA.AUSQ) ·
[Official ZIP](https://gscs-b2c.lge.com/downloadFile?fileId=C671kVq89MHuPgqBCVInuA) ·
[Pinned extractor](https://github.com/openlgtv/epk2extract/tree/a0ccd8a4b4f48d05675a4cddd233f8780ee36767)

The factory `usr/lib/qml/KeyFilters/systemUi.js` has SHA-256
`3e6a31ecb65cac7a55adb38ae5c6ceed96675a13d2ae18212a825ccebc0d5743`.
A Node VM replay of its actual short Home handler with mocked compositor
globals recorded one launch of LG Home with `activateType=home` and
`launchType=homeKey` on release from YouTube and Live TV. Starting at LG Home
recorded zero launches. The factory focused-window manager has distinct fullscreen
and popup-plane cases. A separate SDK 6.6.0 VM experiment found that hiding a
floating web window could leave it holding focus and that closing it returned
focus to the underlying app. That experiment used a floating window. The
reported Home window is a popup. The exact image was inspected offline without
running its compositor or App Manager.
[VM experiment](https://github.com/webosbrew/home-chooser/blob/main/docs/research/home-key-and-home-app.md#floating-launchers-and-focus-webos-6)

## Change and scope

No-root Home closes its popup on webOS TV 6.x after an accepted external app
launch or a Home-level Back. The official WAM user agent identifies this
generation without a new service request or permission. Losing visibility alone
can precede a valid app launch reply. A newer Home activation or completed
dismissal invalidates the older reply. A one-use selection in Home's local
storage carries the tile and input IDs into the next visible document. The
entry is consumed on restore. The next Home may use the cold path on webOS TV
6.x. Hidden Home ignores navigation and clears its own pending OK hold.
[LG web engine and user agents](https://webostv.developer.lge.com/develop/specifications/web-api-and-web-engine) ·
[LG app exit guidance](https://webostv.developer.lge.com/develop/guides/back-button)

Helper retries the first confirmed app-exit bounce after 600 ms of continuous
LG Home, evaluated by the existing 400 ms tick. Independent wake and
unconfirmed cold-launch recovery retain their existing timing. The public
report establishes the complete foreground sequence with the card workaround.
The stock popup did not produce that same foreground confirmation in the
report, so this faster retry remains conditional. Physical IR routing, the
screen shown on the first Home press, Back, triple-Home, and WAM's behavior
with the actual candidate on the 50UP7000PUA need device acceptance.
Standby, cold boot, sound, OTA and rollback were outside these host checks.
A release needs rebuilt Home and Helper packages and their normal acceptance.

## Host regression evidence

- The Chromium replay on the checked v1.32.0 FHD Home IPK failed the app-handoff
  assertion after a modeled visibility change. The release IPK SHA-256 is
  `d0dfd953cf25da5343c3f1bde3c11bbca33f825aca216852f2c8f6b516e8a162`.
  Locally built FHD, HD and FHD single-tile packages passed the same handoff
  scenario, stale reply, hidden arrows and OK, restored focus after document
  reload and Home-level Back. Classic, Liquid Glass, Ribbon, modern native
  hide and wallpaper tests passed in the same browser runs.
- The reported card foreground trace failed the original Helper retry deadline
  assertion and passed with the change. All 165 window, controller and watchdog
  tests passed. The compiled Helper and related service compatibility checks
  passed on host Node 23.11.0. Package and SDK shape checks passed.
- Separate single-tile profile and passive-preparation browser scenarios
  timed out with both the baseline and this change. Their fixtures already
  have follow-up work in [PR #948](https://github.com/Razdva122/clean-your-tv-lg-webos/pull/948).
  Applying both changes in a disposable checkout passed the complete single-tile
  browser run, including profile restoration, passive preparation and the
  focus-handoff cases. The combined local IPK SHA-256 is
  `2eb77a78e17c68f9488b2ffb356f7dd8589687d6126e24b1aa636b2f60b3f4fa`.
