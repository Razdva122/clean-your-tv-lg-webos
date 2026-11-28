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

## Manual screen in the native Helper

The maintainer selected a visible screen for explicit setup while preserving silent controller and boot launches. The setup card now navigates to the native Helper. The foreground native app draws a window and accepts its own focused remote or pointer input. It verifies its private store before offering Pair. The setup card has no access to the key or a cross-package pairing method.

| Case | Current evidence |
| --- | --- |
| H8-01 Shared package | The desktop payload verifier passed. The private catalog copies the exact ARM Helper 0.11.5, SHA-256 `3751e5c44d84b32e7d62059becff5db8b71d576a620ae9b2060d62e47184cfe6`. Both Home resolutions, Screensaver and fallback art match the original v1.30.0. HBC installed Setup 0.1.6 and the shared Helper. All 10 Setup and 90 Helper immutable files matched. |
| H8-02 Manual screen and private storage | On 0.11.4 the SDL screen received focus and the native app verified its DB8/Keymanager test value. Two independent processes returned the same value. The window then closed after about six idle seconds. In 0.11.5 one temporary activity keeps the foreground process alive while the window is open. The screen remained foreground beyond the former deadline. The same test value survived HBC Update and a verified software restart. After AC removal, the boot marker was gone and the reopened Helper returned the same test value. Cold persistence passed. |
| H8-03 Owner flow | Failed on Helper 0.11.5. The owner pressed physical OK on the native Pair screen and saw no LG consent dialog. The Helper remained foreground. Its log confirmed a ready window but did not record entry into the pairing action. No LG rejection or approval was observed. Configured Home, first-pair startup and Stop/re-pair depend on successful enrollment. |
| H8-04 Power from HDMI | Following the verified software restart from HDMI before enrollment, the manual UI had zero processes before opening the tile. The first network observation saw LG Home. On the subsequent cold start before pairing, the owner saw HDMI first and opened nothing. Readback confirmed HDMI 1 and zero manual setup processes. The configured first visible screen is blocked by H8-03. |

The manual-screen run on Helper 0.11.5 selected four cases. Two passed, one failed and one was blocked. There were no independent untested cases or deferrals.

## Aimed pointer and first consent on the diagnostic Helper

The stock Homebrew Update card installed the private 0.11.6 input diagnostic. It added foreground input markers to the 0.11.5 control logic. The temporary catalog was removed.

| Case | Result on the project C3 |
| --- | --- |
| H8-03, deny and retry | Passed with the physical Magic Remote pointer. The owner clicked the Pair button, saw the LG dialog and selected No. Helper recorded the click, pairing request and refusal. On retry the owner selected Yes, Helper recorded successful pairing, and the production Home opened automatically. Directional-only OK is still unverified. |
| H8-03, first Home and controller | Failed. Home rendered zero app tiles. There was no saved layout. The controller PID, bootstrap log, Stop generation, Stop latch and startup preference were absent at first readback. The Helper state directory had mode 0777, for which the first-pair code declines to create an activation generation. An existing boot activity name alone did not establish activation. From Home, the direct catalog method was denied and the fallback reported that the controller had not responded (ENOENT). |
| H8-03, manual recovery | The owner-facing Start confirmation in the normal Helper tile started a non-root controller, verified by its PID and its live relay child. The startup preference was now enabled. The fallback service returned 39 catalog entries. After a normal reopen, Home cached 36 eligible entries but saved zero tile positions; its grid still had zero apps. Existing Home initializes positions from the desktop-provided inventory. A later catalog refresh preserves positions. |
| H8-04, configured first screen | Prepared on HDMI 1 after manual Start. The visual cold-power result and post-Stop re-pair are pending. |

## Common Home 1.23.1 and Helper 0.11.7

No power cycle in this run. The maintainer approved updating both common packages. The stock Homebrew catalog used the same FHD Home and ARM Helper IPKs as the desktop payload. Home SHA-256 `e9517dfa5e50d817ae2e934f08eae38f98fac8885e3ec7e5185135c9cb4498d6`; Helper SHA-256 `9b9b6fc854156453cf2689122ee00d7c3ea232a502721e45e5ca708866e65ad5`. On C3, 187/187 Home and 90/90 Helper immutable files matched.

| Check | Evidence |
| --- | --- |
| Existing layout on Home update | The 1.23.1 update retained the saved empty layout, including positions, hidden selection and Add setting. |
| First catalog initialization | In the installed Home renderer, a separate in-memory layout using the actual local service catalog produced 36 visible apps in desktop order; 35 images decoded. The real saved layout remained unchanged. This case exercised the installed model, not a second clean production Home profile. |
| Stop and repeat consent | The physical triple Home opened LG Home and stopped the controller. The Helper update retained the Stop latch. After another physical Yes, the production Home opened, the latch remained and the controller PID was absent. |
| Clean Helper and first Yes | Only Helper was uninstalled: the package and its old file state disappeared. Stock Homebrew installed 0.11.7, its fresh state directory had mode 0770, and the native screen established a new private-store canary. After the physical Yes, Home opened with a short delay. The PID record matched the live non-root controller that owned its relay, and startup was enabled. No manual Start was used. The existing Home's saved empty grid was preserved. |
| Previously widened directory | The earlier 0777 first-pair failure is still a limitation. A protected initial Stop generation is mandatory for automatic activation. A cold start from HDMI with this candidate is unverified. |
