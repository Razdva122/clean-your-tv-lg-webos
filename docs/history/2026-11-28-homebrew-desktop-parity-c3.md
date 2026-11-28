# Desktop No-root packages through Homebrew on C3

Maintainer QA on LG OLED55C3RLA, firmware 43.21.71, webOS SDK 11.2.0. The project TV has root. Packages were installed with stock Homebrew Channel 0.8.0. The macOS host served the private feed and compared immutable files. Physical remote model unknown. The [product acceptance criteria](../superpowers/specs/2026-11-28-single-package-home-design.md) distinguish package identity from working Home routing.

| Case | Expected | Observed |
| --- | --- | --- |
| H6-01 | Install Setup and wait for user action | Passed. The freshly installed entry opened idle. |
| H6-02 | Install three desktop components from Setup | Failed. Version 0.1.0 lacked the application query permission. With that permission, 0.1.1 reached the Homebrew install method and received a denial. Its visible fallback opened the stock catalog, where all three cards installed. |
| H6-03 | Match the v1.30.0 desktop release files | Passed. Home 1.23.0 matched 187/187 immutable files, Helper 0.11.1 matched 81/81 and Screensaver 0.0.7 matched 19/19. |
| H6-04 | Enroll the released native Helper on TV | Failed. The released desktop installer supplies the key. The released Helper has no first-pair action. |
| H6-05 | First visible Home from HDMI | Blocked by H6-04. |
| H7-01 | Distribute the same updated Helper through both channels | Passed. The verified desktop payload and the private FHD catalog contain the same Helper 0.11.3 IPK, SHA-256 `303c9a7a145de7f5e3d72c3af46db6fc313e82674777370f858021b7f043ccb2`. Both Home resolutions, Screensaver and the fallback graphic match v1.30.0 byte for byte. |
| H7-02 | Install and verify the selected update | Passed. The stock HBC update installed Setup 0.1.3 and Helper 0.11.3. All 10 immutable Setup files and all 86 Helper files matched. |
| H7-03 | Verify private storage from the actual product before requesting a credential | Failed before storage access. In 0.11.2 the native app name was unavailable as a service. In 0.11.3 the ordinary Setup caller received `Denied method call "pairingProbe" for category "/"` from the registered Helper service. The package declared both owner-checked UI commands public. No canary was returned. Restart, upgrade and cold persistence of this credential store remain unverified. |
| H7-04 | First approval opens configured product Home, Stop survives re-pairing | Blocked by H7-03. No native consent request was issued. |
| H7-05 | First visible product Home when powering on from HDMI | Blocked by H7-04. No new observation of the first visible screen. |

The released baseline had five selected cases, two passed, two failed and one was blocked. The updated shared Helper had five selected cases, two passed, one failed and two were blocked. There were no deferred or independent untested cases in either run. Separate unrooted hardware acceptance, on-TV personalization and desktop rollback compatibility remain open. The single-package pilot's earlier pairing, layout and startup results belong to its own application ID.

The next on-TV design needs a user-confirmed screen and pairing operation owned by the same installed package. Opening the native Helper by ID alone cannot authenticate a request to enable startup. Keep private credentials with their owner and retain the desktop bootstrap and Stop checks.
