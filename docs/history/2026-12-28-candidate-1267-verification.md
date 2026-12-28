# Candidate #1267 verification ledger

[Release PR](https://github.com/Razdva122/clean-your-tv-lg-webos/pull/1267) · [Scope](../../release-plan.json) · [Notes](../RELEASE-1.38.0.md)

## RC1 preflight, 2026-12-28 UTC

- 10:48:04 handoff. Integration through 10:54:23 added 14 PRs to four earlier changes. The first collection raced GitHub merge processing. The final inventory matches all 18 merged commits since main. #1258 uses the richer #1285 progress format alongside fullscreen generation matching. #1260 and #1276 preserve retry observations and extended timing. No Homebrew catalog promotion selected.
- 10:52–10:55 (minute precision). Combined controller, watchdog, jail and window runs passed 367 cases after aligning the timeout assertion with the merged fixture. The browser fixture requires a packaged app. Chromium against FHD Home 1.29.0 (SHA-256 `ba8a2d1f168ab687f0b89133cc40639d56d4040fd566673543c55405c4b67e01`) passed popup and Developer Mode card paths. 21 diagnostics and four README tests passed. Main and candidate README validators agreed. Some earlier PR jobs were abandoned by runners. Full candidate validation remains required.
- Engine 1.2.29 signed v1.37.0 baseline SHA-256 `d1d07c7fa384f7d23541f88dcbcecc0b0f98584a8aaa1448970605791a9c2c8e`. Engine 1.2.30 from the installer passed the transition check with SHA-256 `3b0931d0992894a4fcc8b54f353549fb7d045556b7978b2dbbe30b1c6c58696f`.

## Published Home compatibility

Project OLED55C3RLA, 43.21.71, SDK 11.2.0. macOS ARM64, Root SSH, observed No-root package installer, network remote. Physical remote not used. Original Root 0.33.0 was active. Both legacy No-root packages were absent. Both desktop profiles had no pending operation. [Package hashes and approval](../../native/helper-rollback-compatibility.json).

| Case | Expected | Observed (UTC) |
| --- | --- | --- |
| P00-A | Authenticate previous FHD pair and install previous Home with new Helper | 10:55:21–10:55:58. Signed catalog, ZIP digest and both IPKs matched. Restored LG routing temporarily. Both terminal replies confirmed. Home 1.28.0 matched 196 files and Helper 0.11.23 matched 90. |
| P00-B | One network HOME from Media Player shows CYTV for at least one second | 10:56–10:57:52. First local observation disconnected and an old Root popup remained. Closed that popup and used the saved No-root pairing. The first launch after installer pause did not start a controller. Explicit Start reached worker readiness. LG Home appeared underneath the CYTV popup observed at 3.845, 4.762 and 5.700 s. Pass for paired operation only. |
| P00-C | Stop restores LG Home | 10:58:05–10:58:15. Controller stopped. From Media Player one network HOME reached LG Home at 0.450 s. No CYTV popup through 4.730 s. |
| P00-D | Restore initial state and validate transition | 10:58:15–10:58:42. Verified both packages before removal and confirmed terminal replies and absence. Re-enabled Root. Guardian active. One network HOME from Media Player showed Root at 4.729 and 5.786 s. Helper transition verifier passed. |

Preflight reconciliation: four selected, four passed in the stated scope, zero reused, blocked, deferred or independently untested. The local observation and pause results above remain limitations. The preflight does not establish final acceptance or model-wide compatibility.

## Final artifact cases pending

Use the pinned build and compare hashes before selecting reusable observations. Keep the following cases separate from preflight.

- N01 paired No-root install and upgrade, popup Home from Media Player, Stop and LG recovery. N02 physical Home, repeat, emergency gesture, unrelated keys, input and sound. N03 Developer Mode full-screen card, Ribbon, Back and return to popup. N04 standby and N05 cold boot.
- R01 signed Root update, Home routing and controls. R02 busy recovery, rollback and stock Home. R03 saved removal review and C3 resume. R04 standby and R05 cold boot.
- U01 Root and U02 No-root via Root SSH Engine upgrades. U03 own-package recovery, U04 unchanged client and U05 Home OTA and rollback. UI01 theme updates, Minimal identity and persisted preferences.
- Device-dependent paths need matching hardware and safe prerequisites. No destructive operation or physical session is scheduled by this build request. Homebrew approval, field reports and HD hardware remain separate.

## Full build and artifact inventory

[Run 52280874619](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/52280874619) from `ecb5ca887d83a76dbe599df56abcade736491a2c`, 2026-12-28 UTC. Attempt 1 ran 11:00:07–11:19:49 (19m42s). GitHub could not allocate the macOS ARM64 runner. Attempt 2 retried that job only, 11:20:23–11:29:10 (8m47s including queue). All 23 executed jobs passed across attempts. Three conditional jobs were skipped. Local installer checks finished at 11:02:45 with 603 passes and one import error resolved by running the affected test with its suite directory on the import path.

Final artifact uploaded at 11:29:06. The project pin verifier accepted `52280874619:2`. GitHub metadata checked at 11:29:40. These are GitHub artifact archive digests. Audit the extracted packages before final device acceptance. No signing or publication performed.

| GitHub artifact | SHA-256 |
| --- | --- |
| cytv-android-arm64 | `df9e55a6c520fcd6ed3db32f2cd7f5912d1fb4da19a09f17cdb373a474e37097` |
| cytv-linux-x64 | `3a83f8f0fa6cbbedc8ff99177f47379ac52662b92fae305b3b91dd154554d809` |
| cytv-linux-x64-desktop | `77d31d8c5c354edb7fb55ed2bba627ecf0ff47ca797fdeb1eafe7fc23dbee140` |
| cytv-macos-arm64 | `216c42d25a5e3388ae21be0befcef82ea0b589e4c2b0f9eb20d6d087fb18dc75` |
| cytv-macos-arm64-desktop | `ac0cb0a523c6dba90625ecb5ea43b618a122f4d029c63411c31fa5957a12a864` |
| cytv-macos-x64 | `a64f9a188cc10f1f3e948eb325b8e48d355a3edb880016b8bfe11c9cc335e735` |
| cytv-macos-x64-desktop | `5a08619d77f63537d749d4bcc39f246360840a01b21d74d1d73c7b38960aabc5` |
| cytv-windows-x64 | `ed988c0474d6f54d87594683d733a4a1eb12cf59cee510216e7a6f652844b6bf` |
| cytv-windows-x64-desktop | `72bb4c33194f583c10a92483f54060bf2503613a6e6a6e78b3883f92314f6b2c` |
