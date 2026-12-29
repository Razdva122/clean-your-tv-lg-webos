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

## Final acceptance session, 2026-12-28 UTC

Handoff 11:32:38. [Original 16 cases](#final-artifact-cases-pending), pinned 52280874619:2 above. Project OLED55C3RLA, firmware 43.21.71, SDK 11.2.0, macOS ARM64, saved Root SSH and network remote. No publication authorization. Initial Root 0.33.0 was the single-tile installation with Engine 2.0.2, two verified baseline components, active guardian and all three routes set to Root. No pending desktop operation. That engine rejects a transition to 1.2.30 as a downgrade. The maintainer authorized a clean switch to the published baseline and a final return to working Root. The profile was saved privately. No downgrade bypass.

| Cases | Change or risk | Acceptance method |
| --- | --- | --- |
| N01, U02, U05 | New Helper, Home, companion, supervisor handoff and source-built package | Published No-root over Root SSH, authenticated signed upgrade and rollback, profile and terminal readback, popup and stock routing |
| N02, N04, N05 | Pending presses, relay, screen observation and wake timing | Physical keys, input and sound, standby and AC startup separately. Software restart can latch Stop on this model. |
| N03 | Developer Mode card, grant and overlay selection | Inspect final package in both personalized browser paths. The C3 is rooted and its existing profile is Root SSH. Record physical coverage separately. |
| R01, R02, U01 | Root startup, Chooser admission, busy readback and rollback | Signed System upgrade, route and guardian readback, controls, rollback and stock recovery. Use fixtures for failure injection. |
| R03, U03 | Interrupted install review and updater package replacement | Matched host tests for saved receipt, target pin, restore and delayed status. Do not manufacture a damaged TV transaction. |
| R04, R05 | Persistent routing after setup and version change | Check startup separately after standby and mains loss. |
| U04 | New Engine on unchanged bootstrap | Check signed artifacts with prior policy and on the prior client. |
| UI01 | Updated theme discovery and Minimal identity | Matched packaged tests plus theme and preference readback across update. |

- 11:33:15–11:35:04 (1m49s). [Private System signing](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/52286262026) succeeded. Audit started alongside download of the nine workflow archives.
- 11:34–11:35. Verified the retained macOS ARM64 console against the GitHub v1.37.0 release digest `3f5d8d00e94f8b8806a03f852eb3f70f750006116e7fdedbda17bb5e0a631a00`. Saved original profile, read routes and checked recovery.
- 11:35:15–11:36:27. Stable uninstall returned restart-required (process idle unverified). Software reboot verified by uptime 2864.59 → 31.74 seconds and disappearance of the unique marker. Continued the existing removal at 11:37:21.
- 11:38:19. Removal verified clean, including private cleanup. No CYTV input remained. From Media Player, network Home reached LG Home at 417 ms and remained there at 1,709 ms. This is the initial stock control, not the RC rollback result.
- 11:38:37–11:40:40 (2m03s). Published v1.37.0 installer on Root SSH installed No-root Home and Ribbon 1.28.0, Helper 0.11.22 and Screensaver 0.0.8. Packages verified and process observed. Preserved layout and configuration for comparison. Missing legacy Updater 0.6.19 was supplied from the verified release package using the observed installer. Terminal confirmation, 41 files and unchanged handoff verified.
- 11:41:00–11:41:30. Stable CLI enabled System Updates. Engine 1.2.29 and the three FHD baseline packages passed integrity and cache inspection. Network HOME from Media Player showed the No-root popup over LG Home from 1.518 to 4.079 s.

### Deterministic recovery checks

- R03: [C3 resume](../../tests/cytv/test_root_gate.py) covers delayed stock readback using the preflight identity and rejects another attempt. [Saved removal review](../../tests/cytv/test_root_reinstallation.py) requires explicit confirmation after a build change and verified cleanup. Both ran in the 604 installer checks above. No failed removal was injected into the C3.
- R02 busy subcase: [bounded status tests](../../root-edition/tests/test_recovery_startup.py) exercise the explicit busy reply, exclusions and original deadline. [Rollback result](../../root-edition/tests/test_root_update_recovery.py) covers a missing terminal. RC1 full runtime validation passed. Keep the actual rollback separate.
- U03: [replacement tests](../../tests/cytv/test_system_updater_replace.py) cover interruption after archive, provisioning resume, rejection of archived targets, changed bundle, damaged journal and stock routing. The tested host suite passed. The installed supervisor is already 1.2.13. The replacement accepts only 1.2.12 and would require an unsupported downgrade for a live replay. [Engine handoff](../../tests/system_updates/test_bootstrap_flow.py) covers recovery without reinstalling the supervisor.

### Final signed payload

11:45:24. Private archive SHA-256 `ca2af6f4d8f175fd17f0b7e28404db2eb3126b15de24f869d9ffa3865563e4fe`. Verified the assembled ranges against GitHub's entire archive digest, pin, macOS ARM64 provenance, component inventory and signatures with the retained published policy for all four edition/resolution variants. U04 passed at the policy boundary. Transition check passed. N03 reuses the exact FHD bytes tested above for both browser modes. The rooted C3 has no active Developer Mode session. Enabling one conflicts with the Root setup, so this cannot establish the real Developer Mode grant.

| File | SHA-256 |
| --- | --- |
| system-engine_1.2.30.tar.gz | `3b0931d0992894a4fcc8b54f353549fb7d045556b7978b2dbbe30b1c6c58696f` |
| com.cleanyourtv.root.preview_0.34.0_all.ipk | `4b55b35726091c496074d036dd3345ea5e0ea16ddb8fc66d9d676a2a375ef346` |
| com.cleanyourtv.root.updater_0.6.20_all.ipk | `ef28a4c7ba0db5e64392465a1d0ffb0ea0a38fc3d92868cdf082af1f7e05eb62` |
| root-infrastructure_0.34.0.tar.gz | `5f392e15ae103a4a7418b8c8ea001b9b26e812c21a9890cafbfd28c4c2e9e8a5` |
| com.gathin.tvhome_1.29.0_all.ipk | `ba8a2d1f168ab687f0b89133cc40639d56d4040fd566673543c55405c4b67e01` |
| com.local.nativehome_0.11.23_arm.ipk | `560e380cadb9da077457c9b671920550423227d50a996d0ce142bb4ffcd4bf96` |
| com.cleanyourtv.updater_0.6.20_all.ipk | `ea396578931386406285609edc8b5b1664014636697890376adfd20b5f240b00` |
| com.cleanyourtv.root.preview_0.34.0_720p_all.ipk | `5b783edfb569773ad0bdb4facf1c0fd2ca9c9fb5979458acec8fa36ec9a87fe1` |
| com.gathin.tvhome_1.29.0_720p_all.ipk | `18e0f7b33031331c12748cefd979ad942e81c68b9ee9ebbe72dd8cca64916118` |

### Device transitions

Private signed offer and preverified cache delivered over Root SSH. The harness wakes the installed worker locally. Normal policy verification, profile capture, state machine, installation and rollback run on-device. No public catalog delivery or public download tested.

- 11:45:40–11:47:29 (1m49s), U02 pass. No-root via Root SSH, Engine 1.2.29 → 1.2.30, handoff and product resume complete. Home/Ribbon 1.29.0, Helper 0.11.23, Updater 0.6.20 present. All three installer terminals, installed release, profile digest and both caches verified. Rollback offered.
- 11:47:41–11:47:50, N01 forward and UI01 persistence. One network HOME from Media Player. LG card at 370 ms with No-root popup from 716 to 4,765 ms. Inspector confirmed Classic, 37 tiles, unchanged layout and configuration. 11:47:59 Live TV confirmed alone for physical checks.
- UI01 uses [theme discovery](../../tests/themes/discovery-ui.cjs) for the deterministic Minimal version upgrade, separate fork identity, changed digest and offline preference persistence. The device observation above covers load and persistence, not a live third-party download.
- N02 and N04 owner observation requested at 11:48 UTC. Physical key delivery and audible playback cannot be inferred from SSAP. Expect working CYTV Home, continued control of navigation, volume and the original source, then active control after standby. For N05 the affected cold-start hook requires loss of mains while the Helper was active. A software restart can latch Stop during shutdown and invalidate this condition. Check automatic state before manual intervention.
- N02 physical controls from Live TV. Owner reported the two spaced Home presses, arrows, Back, return to input and sound check behaved as expected. Remote model and individual timing unknown. No separate measurement of sound under a full-screen card.
- N04 pass for the requested standby sequence, 11:50:35–11:50:48. Owner saw LG Home first, then CYTV without pressing Home. Readback found the No-root popup, live relay and worker readiness. Uptime dropped from 651.27 to 55.70 seconds, so same-boot wake was not observed. First network HOME from clear Media Player showed the popup at 841 ms through 4,048 ms. Underlying LG card at 487 ms.
- R04/R05 selection. Both Root infrastructure archives contain 89 files. Nine differ including runtime CLI, provisioning, install driver and device deployment. The startup hook itself is unchanged. Check actual enablement and recovery across boot, because provisioning and guardian admission can diverge from a visible Home. [Earlier cold start limitation](2026-12-24-candidate-1193-verification.md#root-power-transitions).
- 11:52 scope decision. Maintainer limited manual checks to material, high-risk changes and delegated the rest to automation. Retained physical No-root emergency release because the changed pending-press/relay path could retain control of the remote. Defer N05 and R05 mains loss, R04 physical standby and the physical part of R01. Automated controls and verified restart remain selected. A software restart cannot establish mains loss. No cold-start result inferred from the request.
- 11:54:11 N01/N02 pass for paired No-root. Owner confirmed physical triple Home within two seconds, delayed single Home, retained LG Home and working arrows/volume. Helper blocked flag present, controller and relay absent. Single network HOME from Media Player reached LG at 319 ms through 4,297 ms without CYTV. Preserve emergency Stop during rollback. No independent RC No-root cases left before rollback (N03 hardware dependency, N05 deferred).
- 11:54:17–11:55:09 (52s) U05 No-root rollback. All three rollback terminals, resume and installed baseline verified. Home/Ribbon 1.28.0, Helper 0.11.22, Updater 0.6.19 and retained Engine 1.2.30. By 11:55:40 network HOME from Media Player reached LG at 464 ms through 4,045 ms. Direct launch of Home showed 37 tiles, Classic and identical settings/config. Emergency Stop still latched.
- 11:55:46–11:57:14. Full Root SSH uninstall for edition switch requested restart (process idle unverified). Verified software reboot, uptime 459.87 → 29.41 s and marker gone. Resumed 11:57:59–11:59:00, verified applications, services, startup and private cleanup, no temporary files. Media Player → one network HOME → LG at 460 ms through 4,220 ms. Started stable Root installation at 11:59:09.
- 11:59:09–12:01:10 (2m01s) published macOS ARM64 Root install. Verified completion. Root/Ribbon 0.33.0, Root Updater 0.6.19 and Screensaver 0.0.8. Active guardian and intent, default/profile/idle routes all Root. Saved profile privately.
- 12:01:29–12:02:10. Stable System Updates provisioning. Engine 1.2.29 with no pending transaction. Local baseline labeled v0.0.0. Root, infrastructure and Root Updater hashes verified. First inspector call found no page after provisioning, before submission. Opened Root explicitly and confirmed 36 tiles.
- 12:03:00–12:08:13 (5m13s) U01 Engine 1.2.29 → 1.2.30 pass. Product, resume, digest and terminal verification succeeded for Root/Ribbon 0.34.0, infrastructure 0.34.0 and Root Updater 0.6.20. Both caches verified. Rollback offered.
- R01 initial route **failed**. 12:08:26–12:08:43. No CYTV input, three LG routes. From clear Media Player network HOME reached LG at 426 ms without any Root popup through the 12-second window. Direct Root launch worked, 36 tiles and Classic, configuration and settings unchanged. Guardian and intent disabled. Ticket already disabled before suspension, desired false, skipped without attempting activation.
- The trial file changed at 12:02:08, emergency log at 12:02:10 and guardian log at 12:02:12, around the published System setup, before dispatch of the signed upgrade at 12:03. Recovery recorded phase-inactive and supervisor_error. These events do not prove the trigger. Setup closes the stale launcher for registration. [Similar earlier observation](2026-12-25-candidate-1223-verification.md). Do not attribute loss to RC replacement alone.
- 12:09–12:10. Explicit supported enable restored the three routes and guardian. Network HOME from Media Player opened Root at 888 ms through 4,540 ms. RIGHT/LEFT moved dock focus 0 → 1 → 0. BACK returned to Media Player alone. Check restart, active rollback, stock recovery, then one signed forward update from that verified older product with active intent at reservation. Earlier pass had a disabled ticket and cannot establish preservation after enabled startup. Retain the initial failure. No equal-version product request or changes to receipts.
- 12:10:14–12:11:30, automated restart pass. Uptime 771.14 → 32.72 s, marker gone. Automatic Root popup, active intent and guardian, three Root routes. One network HOME from clear Media Player showed Root from 762 through 4,665 ms.
- 12:11:37–12:15:14 (3m37s) R02/U05 Root rollback. Active prior intent, desired true, attempted and restored. Three successful rollback terminals. Prior Root/Ribbon and infrastructure 0.33.0, Updater 0.6.19 and retained Engine 1.2.30 verified. At 12:15:53 active guardian, intent and three routes, one network HOME from Media Player opened Root from 730 to 4,804 ms. Same settings/config, 36 tiles and Classic.
- 12:16 UTC R02 stock recovery pass. Supported restore, default/profile/idle all LG. Network HOME from Media Player reached LG at 363 ms through 4,058 ms. Explicit enable restored the three Root routes and guardian. Network HOME from Media Player showed Root at 318 ms through 4,533 ms.
- 12:21:24–12:28:08 (6m44s). R01 isolated active update from the rolled-back product with Engine 1.2.30 already installed. Active generation 6 immediately before and after reservation. Three successful terminals, profile and both caches verified. Prior active ticket desired, attempted and restored. At 12:28:48 no pending installer, all routes Root, guardian and intent active. From clear Media Player network HOME showed Root from 292 through 4,859 ms. Profile still matches the stable Root baseline. Left C3 on the requested working Root, RC 0.34.0, Updater 0.6.20 and Engine 1.2.30. This does not restore the original single-tile installation or establish retention of its customizations.

### Exit reconciliation

[Original scope](#final-artifact-cases-pending) · [Methods](#final-acceptance-session-2026-12-28-utc) · [Recovery fixtures](#deterministic-recovery-checks) · [Signed files](#final-signed-payload) · [Device observations](#device-transitions)

| Disposition | Count | Cases |
| --- | ---: | --- |
| Observed pass | 9 | N01, N02, N04, R02, U01, U02, U04, U05, UI01. U04 includes prior-policy verification, UI01 combines device persistence with the browser fixture. |
| Observed failure | 1 | R01. Initial setup through upgrade lost active routing. Direct recovery, controls, restart, rollback and a subsequent active product transition passed. The first loss remains unexplained. Physical Root controls deferred within this case. |
| Existing evidence | 2 | R03 and U03. Verified host cases above, no destructive fault injection. |
| Blocked | 1 | N03. No live Developer Mode grant on the rooted test device. Matching Chromium full-screen, Ribbon, Back and popup paths do not verify the firmware grant or a live transition. |
| Deferred by owner scope | 3 | N05 and R05 AC power, R04 physical standby. Owner limited physical input to significant safety risks. Verified software restart recorded separately. |
| Independent untested | 0 | All 16 cases accounted for. |

**Hold RC1.** Keep R01 and N03 open. No acceptance pin, product fixes, publication, general compatibility or physical Root key-path claim. No new issue opened. Existing reports about standby or AC do not establish this setup trigger. Owner interaction overlapped verification, exclusive waiting and per-issue active minutes unknown.

### Archive audit

11:33:16–12:47:31 UTC (1h14m15s, overlapping TV work). Network resets and timeouts interrupted seven whole downloads. The first assembly stopped on missing receipts. Recovered missing ranges and verified all nine entire archive digests against the inventory above. All nine platform payload checks passed (644 entries each on Windows, 642 each elsewhere). The local assembler rejected a redirected macOS temporary path. Retried with a direct temporary directory and unchanged inputs. By 12:48:40, local assembly from `d93246b6` passed source equivalence and provenance, produced 26 unsigned assets, validated 25 SHA256SUMS entries and matched all nine signed System files byte for byte. Handoff to completed audit 1h16m02s. No platform installation or store distribution inferred.

### R01 focused investigation, 2026-12-28 UTC

12:50 UTC handoff. RC1 remains held. The original trace lacked boot callbacks during enrolment. Existing product-update tests do not cover the separate supervisor bootstrap lease. Check the original and changed boot decision against an isolated coordinator and the live C3 guardian, plus explicit Off, stale health, conflicting reservations and abandoned setup in fixtures. Do not write live product receipts. No new full candidate selected.

- H01. New regression failed against the original code with a locked nonterminal `system-bootstrap` lease. Boot returned restored. The previous allowlist only protected System Engine and product transactions. Repeated boot can therefore call automatic restore even while the preexisting guardian is healthy. This matches the earlier recovery before the first product reservation. The original process trace cannot prove which callback ran.
- H02, 12:53:05. Replayed both packaged CLI/guard pairs (published 0.33.0 and RC1 0.34.0) and the fix on C3. Isolated coordinator files and mutex, intercepted restore to avoid side effects, actual installed package identity, intent, binding and live guardian. Both old versions selected LG recovery twice. The fix preserved the active route on both callbacks. All three chose recovery with the abandoned receipt. Real lease and intent unchanged.
- H03. The previous device evidence used a simulated lease. Check first-time provisioning with a real coordinator, including process sampling and actual routing. System setup refuses an already provisioned supervisor. A product rollback retains it. Saved the active profile privately at 12:55 UTC for a clean installation via the normal installer. This is focused development evidence only. Do not overwrite an installed version in place.

Test payload SHA-256 `52ee9e4197afd9e0b1aabc4a8567757b3435bc78e3f7d1d721afb1d6fd62c3cc` (manifest). Root FHD IPK matches RC1. Changed runtime CLI `fbf41a7d279264262636f38e0ad9f3fe7a7c4642d7daaf81bd17b465150f0cb7`, update guard `1112622860ad682a110ad4791b90a70259742930e9df929de98ba5724ba9aa35`, System Updater IPK `38262ae19da238951737444e80fc8b592823543ea896321a05a9888b0a061e5c`. This change cannot retroactively protect enrolment run by 0.33.0.

- H03. Same C3, macOS ARM64 source CLI and Root SSH. 12:56:15–12:57:19 initial removal requested restart (idle unverified). Uptime 2826.92 → 28.37 s with marker gone. Same uninstall resumed 12:58:04–12:58:59, clean readback. One network HOME from Media Player reached LG at 464 ms through 4,414 ms.
- 12:59:16–13:01:06 clean Root installation. Both runtime digests matched on TV. Intent active generation 1, all three routes Root and guardian active. 13:01:22–13:01:52 ordinary enable-system-updates. Sampled the real coordinator, bootstrap, intent and running boot handler. At 13:01:47.774 QA invoked the installed boot callback during accepted-supervisor. Observed the boot process across provisioning. It exited 0 with guarded-intent-trial. Setup finished with generation 1 continuously active in samples. No manual enable. This was a controlled callback, not a spontaneous reproduction of the original scheduling.
- Root remained configured on all three routes, guardian active. From clear Media Player one network HOME showed the Root popup at 6,053 ms through 7,861 ms. First launch after registration was slow but within the 12-second window. Classic, 36 tiles and matching configuration and settings.
- H04. Software restart verified, marker gone and uptime 297.87 → 34.77 s. Root opened automatically. Generation 2 active with live guardian, all three routes Root. At 13:03:45 one network HOME from clear Media Player showed Root at 847 ms through 4,210 ms. Verified Engine 1.2.30, Root and infrastructure 0.34.0, Updater 0.6.20 and no pending product or desktop operation. Left this tested Root active. No physical input or mains cycle.
- Host checks through 13:11 UTC. 1,866 Root tests passed, five skipped. Four of those passes were targeted retries with umask 022 after the private log mask changed fixture permissions. 249 System tests passed. Completed remaining tv-runtime groups in sections after allowing loopback, moving the Git patch fixture outside the checkout and using a normal user temporary directory and file mode mask. No exact legacy Node runtime claim.
- Focused exit: H01–H04, four selected and passed, zero failed, reused, blocked, deferred or independently untested. H01 includes the expected initial failing regression. The original R01 incident remains recorded. The fixed path requires a replacement pinned build for final acceptance. The Developer Mode gap is unchanged.

## RC2, 2026-12-28 UTC

13:29:31 handoff. [Full candidate 52305238076](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/52305238076) dispatched 13:30:15 from clean `2accde6c46694b0f46c73444bf6226aa9bbec695`. 19 integrated PRs. Source comparison against RC1 requires a new build for runtime/cli.py, runtime/update_guard.py and test_update_home_resume.py. #1286 focused evidence above. Unchanged README, approval, Helper transition and Engine inputs. Engine from the tested payload matches RC1. No catalog promotion. No publication.

### Selected RC2 evidence

Keep the [original cases](#final-artifact-cases-pending) and the [owner's manual scope](#device-transitions). All RC2 device work automatic on the same project C3. Record prior state before changes. Reuse only matching evidence.

- R01, U01, U05. The new infrastructure contains the activation gate. Check signed delivery from published 0.33.0 with active intent at reservation, all terminal results and route health. The published baseline cannot provide the new callback guard. Observe it separately.
- R02. Roll back the changed Root infrastructure, verify active recovery and return to stock before changing editions or packages. No injected faults on the live TV.
- R01, UI01. Verify the pinned macOS ARM64 installer and first-time System setup. It requires a device without a retained supervisor. Check a controlled boot callback during actual setup, active intent and routes, controls and verified software restart. Source build H03–H04 cannot replace this final path. Finish on working Root.
- U04. Verify new signed catalog with the unchanged published client. For N01–N04, U02, U03, R03 and other unaffected subcases compare actual dependencies and reuse matching results or retain original gaps. N05/R04/R05 retain the manual deferrals. N03 needs the unavailable live Developer Mode grant.

### RC2 build

13:30:15–14:19:43 UTC (49m28s). Android dependency fetch HTTP 503 and macOS ARM64 runner capacity interrupted attempt 1. Retried failed jobs at 13:49:31. Android and emulator passed. At 14:05:08 retried only the unassigned macOS ARM64 job. Attempt 3 successful, 23 passed and three skipped. Pin 52305238076:3. 14:17 UTC C3 active, guardian healthy, saved profile privately. Signing and final acceptance pending.

### RC2 signed delivery and upgrade

- [QA signing 52313986277](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/52313986277), 14:20:45–14:22:36 UTC, 1m51s from pin commit `2d02f74f`. Publication disabled. Archive 18057972488 SHA-256 `3807c3c54eac0cd88db070afaa60a31deac042b247946d7dafa2b5872639a250`. 14:22:52–14:47:48 transfer including timeouts and range retries. Verified whole digest, source, pin, version inventory and macOS ARM64 provenance. Published policy accepted four variants and all nine file hashes. Helper transition passed. Only Root infrastructure differs from RC1, SHA-256 `2cf419ad1fbdda960e28c476a723399f8f74846fe1fa07df59f4991285fdb246`. U04 pass. macOS ARM64 console verified 642 files.
- Project OLED55C3RLA 43.21.71, SDK 11.2.0, macOS ARM64, Root SSH, paired network remote. All Home tests below start from clear Media Player with one HOME and check the destination for at least one second. No physical remote input. 14:21:10–14:24:13 published installer removal required restart for unverified idle. Uptime 4797.07 → 31.76 s, marker gone. Resumed, removed and verified clean. LG Home passed. 14:24:28–14:26:29 published v1.37.0 install. Active guardian and three Root routes. Saved baseline privately. 14:26:46–14:27:23 enable System Updates. Boot observed after completion, active generation 1 throughout samples. Root popup passed. No manual enable. This does not protect earlier builds against a callback during provisioning.
- 14:48:02–14:54:09 R01/U01/U05/UI01 upgrade. Privately staged signed RC2 offers and bytes with the installed updater, no public feed test. Active generation 1 before and after reservation. Engine 1.2.29 → 1.2.30, Root and infrastructure 0.33.0 → 0.34.0, Updater 0.6.19 → 0.6.20. All three installed, product and Home resume complete by 14:53:27. Verified prior and target caches, profile, installed baseline, both runtime hashes, guardian and three Root routes. Active generation 2. Root popup 813–4174 ms. Classic 36 tiles, settings and configuration equal. Network Right/Left moved focus 0 → 1 → 0. Back returned to Media Player. Rollback offered. No outstanding independent cases requiring this upgrade state.
- 14:54–14:58:22 R02/U05. Ordinary product rollback verified, all components and Home resume rolled back by 14:57:45. Root and infrastructure 0.33.0, Updater 0.6.19. Engine retained 1.2.30. Verified prior baseline, guardian, three Root routes and popup 997–3934 ms. Configuration, settings, Classic and 36 tiles matched. Explicit restore changed all routes to LG, network HOME reached LG and stayed through 4065 ms. R02 pass. No other independent cases require the retained supervisor.
- 14:58:41–15:01:35 R03 live resume also observed with RC2 installer. First uninstall stopped on unverified process idle. Uptime 2238.00 → 33.02 s, marker gone. Resumed removal returned removed and verified clean. This enables first-time provisioning.
- 15:01:41–15:03:47 clean RC2 Root install. CLI and update guard hashes on C3 match H03. Active generation 1, all three routes Root, guardian active. 15:04:05–15:04:41 first enable-system-updates. Controlled boot through installed callback at 15:04:35.789 during accepted-supervisor. Boot observed during provisioning, exit 0 with guarded-intent-trial. Active generation 1 throughout samples and at terminal success. No manual enable. Root popup 7345–9079 ms, slow first registration within 12 seconds. Classic 36 tiles and settings/configuration matched starting profile.
- 15:05–15:06:57 verified software restart. Uptime 319.76 → 38.36 s, marker gone. Root popup present automatically. Both runtime hashes matched, active generation 2, three Root routes and live guardian. Media Player → Root popup 841–4724 ms. Verified local baseline, no pending product or Engine transaction. Left Root and infrastructure 0.34.0, Updater 0.6.20, Engine 1.2.30 active.

### RC2 exit reconciliation

[Original 16 cases](#final-artifact-cases-pending) · [Prior evidence](#exit-reconciliation) · [Device observations](#device-transitions) · [Recovery fixtures](#deterministic-recovery-checks) · [RC2 evidence](#rc2-signed-delivery-and-upgrade)

| Disposition | Count | Cases |
| --- | ---: | --- |
| Observed pass | 7 | R01, R02, R03, U01, U04, U05, UI01. R03 combines verified resume and existing review fixtures. UI01 includes matching browser evidence. U05 retains identical No-root evidence. |
| Observed failure | 0 | R01 passed on RC2 including controlled boot during first setup. Original RC1 incident retained above. |
| Existing evidence | 5 | N01, N02, N04, U02 on matching No-root and Engine files. U03 unchanged updater recovery checks. |
| Blocked | 1 | N03 still requires a real Developer Mode grant unavailable on this rooted C3. Matching browser tests cannot establish firmware behavior. |
| Owner deferred | 3 | N05 and R05 AC power, R04 physical standby. Physical Root controls deferred within R01. |
| Independent untested | 0 | All 16 cases reconciled. |

Root upgrade and rollback passed on this C3. No public OTA, physical Root input, cold boot or universal compatibility claim. Retain the N03 gap and empty acceptance field. No release publication. No owner wait during RC2 device work. Per-issue active minutes unknown.

### RC2 platform audit

Last platform artifact created 14:19:39 UTC. All nine GitHub archives verified by 15:08:49 after interrupted range transfers. At 15:09:37 source equivalence, provenance, all nine embedded payload checks, 25 release checksums and byte comparison of nine signed files passed. Handoff to audit 1h40m06s, overlapping TV work. No additional build or platform installation.

| Archive | ID | SHA-256 |
| --- | ---: | --- |
| cytv-android-arm64 | 18055737278 | `acbfd31de6662cc0caf5989a017508da1128013fe1d91a52cd71429fb1715cb8` |
| cytv-linux-x64-desktop | 18053334524 | `d3b53e41240e0e9df1d8aa80dcc5207aec70e34c46d1b73a3ed1f29caa785aca` |
| cytv-linux-x64 | 18053229572 | `8a94fb4929f6d06ffbdd4644461aa11c1dc9003fa8ac64f8d9bb503d219da2ce` |
| cytv-macos-arm64-desktop | 18056882985 | `cffe6b952897596ac04d770f76d26563add0f1e181ca6f129f10cf21bcac5729` |
| cytv-macos-arm64 | 18057252258 | `9b618c42c29daed9eae8fd5d42cb67744aa6a33914aae6e5e52bb378fb3fefca` |
| cytv-macos-x64-desktop | 18055686264 | `8f770fbea47afef79c17c4b1b9f4c8a1e56345d858db11fadf383d5648849800` |
| cytv-macos-x64 | 18054472805 | `57ed8842c0979a5d993c0abdc5f2c40d49c28817efcd1a472f96cee5ebfcad38` |
| cytv-windows-x64-desktop | 18055681662 | `8d74a530c3a3f8c6643c8484cdc5f515116c9be0aa218f3a331452830c61b66c` |
| cytv-windows-x64 | 18054288216 | `259a521e5cf5e5e600a8a9ed32c92b7d7bd583752b1122599d26d54b5ef5eabb` |

### Final scope decision and publication handoff

2026-12-28 15:16:51 UTC coordinator handoff. The maintainer explicitly deferred the live Developer Mode grant check (N03) and approved release of v1.38.0 from 52305238076:3. This supersedes the earlier hold. The hardware limitation remains. No package or build input changed.

[Original plan](#final-artifact-cases-pending) and [RC2 evidence](#rc2-exit-reconciliation). Final scope of 16 includes seven observed passes, five matching previous results, zero observed failures, zero remaining blocked cases, four approved deferrals (N03, N05, R04, R05) and zero independently untested cases. Manual Root keys remain deferred within R01. No live Developer Mode claim. No repeated TV operation.

## Homebrew follow-up, 2026-12-28 UTC

15:38:51 handoff after publication. Separate local evaluation on the v1.38.0 product tree. The published tag has no Homebrew approval, Setup IPK or manifest. The old four-card preparation used different versions. Align standalone component pins to 1.29.0 and 0.11.23. Keep both unpublished Setup versions at 1.0.0. Check the exact local bytes, [catalog cases](../../homebrew/catalog/SUBMISSION.md#plan-the-first-catalog-checks), [Root matrix and managers](../development/HOMEBREW-INSTALL-ACCEPTANCE.md#task-8-physical-matrix), public addresses and active Root recovery. No older QA substituted.

C3 inspection found both Setup 1.0.0 packages installed from a previous test. To avoid replacing equal versions, use 1.0.1 for both candidate wizards. Reuse component bytes and the normal offline payload. Verify HBC presentation with private test URLs. Do not mix the standalone pair with the current managed Root.

15:54 UTC. On the existing macOS-managed Root, the updated Setup opened Home. After Back, Recovery displayed a service permission denial. The multi-tile supervisor does not grant the Setup ID recovery access. Maintenance correctly directed migration to the computer. Standalone Setup refused a mixed installation. No independent old-state check requires another install. Save the current profile and verify stock recovery with the published desktop installer. A clean state is required for separate HBC-only checks.

### Homebrew preparation for v1.38.1

The maintainer selected a separate patch release using v1.38.0 component versions. Keep v1.38.0 immutable. [Catalog plan](../../homebrew/catalog/SUBMISSION.md#plan-the-first-catalog-checks). Maintainer review on the project C3 covered installation of both Root and No-root and using CYTV after installation. No problem reported in that review. The previous package versions, hashes, session details and specific control checks were not supplied. AI-assisted implementation and automated verification. Do not bind the earlier human report to new bytes without evidence.

macOS ARM64, project OLED55C3RLA, firmware 43.21.71, SDK 11.2.0. HBC 0.8.0 and Home Chooser 0.3.0 installed. Paired network remote, Root SSH observation. Developer Mode left off. Pre-existing multi-tile Root 0.34.0 with Engine 1.2.30, active guardian. Two Setup apps 1.0.0, neither standalone component installed.

- HB-CAT-01. Both TinyURLs returned 308 to the documented Pages paths, both paths returned 404. Reused the TV's private test repository entries. Corrected local server mapping after a 404. Stock HBC displayed Root and No-root badges and the two numbered components. Only transport URLs changed in the local copies. No public promotion.
- Updated both Setup apps through stock HBC to 1.0.1. On-device file hashes matched 333/333 and 8/8. No-root Setup correctly refused a mixed installation and showed the expected component versions. Packaged RU/EN wizard tests passed for both orders and guards. Component handoff tests passed. Recovered from host build network and browser sandbox errors using the same inputs.
- Existing managed Root. Launch opened Home. Back then Recovery showed a permission denial from the System Updater. The supervisor grants the tile recovery rights only with single-tile provisioning. Maintenance reported the earlier installation and directed the user to the computer. Existing baseline intact. Network HOME from Media Player opened Root before transition. Preserve this failure separately from fresh-install checks. No ACL change.

15:55:37–15:58:15 published desktop removal. Required restart, uptime 3080.07 → 31.68 seconds and marker gone. Resumed removal returned verified clean, LG Home from Media Player passed. Both Setup packages present. HB-CAT-01 cancel, reopen and explicit Add catalog again each worked. HBC displayed the permanent components URL. Declined adding the unpublished address. HB-CAT-03 installed Helper first and reopened Setup, which identified missing Home. Removed that unopened Helper via HBC after confirming no relay. Normal order Home then Helper, reopened after each, correct 1/2 then 2/2. Verified 194/194 and 94/94 files on device. HB-CAT-04 first status unavailable, retry offered pairing. Declined LG dialog then retried and approved through the network remote. Populated Home, relay active, one input. One network HOME from clear Media Player showed LG card under the standalone popup 747–4195 ms. Back exposed LG Home. Check a verified standalone software restart as no earlier evidence covers these startup and pairing bytes.

HB-CAT-06/07. Requested Live TV then verified software restart, marker gone, uptime 435.27 → 35.72 s. Observed the standalone popup after reconnect, populated tiles without a fresh pairing dialog, one relay and one registered input. This sample cannot establish the first physical surface. HB-CAT-05 Home idle showed the clock. Network Right dismissed it and kept Home.

### Homebrew release inputs

Both Setup candidates are 1.0.1. Root Setup contains single-tile Root 0.34.0, Updater 0.6.20, supervisor 1.2.13 and Engine 2.0.2. Standalone packages use distinct IDs. Rebuilt only the draft metadata for the proposed v1.38.1 URLs. The local feed used identical IPKs. Offline installer package/payload tests 27 passed, Pages tests five passed. No public asset claim.

| File | SHA-256 |
| --- | --- |
| io.github.razdva122.cytvinstaller_1.0.1_all.ipk | `92e386caced2b0450032f29ca443ce43d1339c091e67c9a981328b490efeef17` |
| homebrew-manifest.json | `4c87c828e875c176ca1e7824ea8314f48ceeafbc818bb83ab2458f8cd0e9d4c7` |
| io.github.razdva122.cytvhelper_0.11.23_arm.ipk | `00bd55a490650ead61608498ef54e8a7e20fae6f450b401c17583ee545265b8f` |
| io.github.razdva122.cytvhome_1.29.0_all.ipk | `30cacdbde99b2bfeb1aecad5c95f7993b920229cae505593059a15ec3658c698` |
| io.github.razdva122.cytvdesktopsetup_1.0.1_all.ipk | `58ac0b0ee85aa404e66ddbd45f07200ece4213c4dcc4aab67f887cdc95766fc7` |

The publication preflight compared the installer payload to the verified v1.38.0 ARM64 desktop archive using the existing desktop_parity check. It rejected helper.ipk, launcher-720p.ipk and launcher.ipk. Root Setup bundles hidden single-tile components and the stable desktop release uses visible multi-tile apps. A patch number change alone cannot make these inputs equivalent. Keep both approval records absent until the selected generation, evidence and public versioned assets satisfy the required checks.

HB-CAT-08. Maintainer pressed physical Home three times, then once after four seconds. LG Home stayed open. Observed the blocked flag, zero relays, zero CYTV inputs and stock network HOME through 4190 ms. Preserved the stop state. Removed the test Helper and Home via HBC. Setup returned to 0/2. Neither standalone package nor input remained.

Card display observation. In stock HBC 0.8.0 the project page was visible but Description appeared blank on all four detail screens. The client renders the shortDescription field from apps.json inside a rich description container with negative top margin. On a private copy of the installer feed the identical text inside an HTML paragraph appeared on Root Setup. The plain No-root Setup control remained blank. No IPK changes.

HB-CAT-02 and HC-T2/T3. Verified LG Home selected in Home Chooser. Stock Root Setup with ordinary payload offered Home Chooser. 16:09 UTC confirmed Install. Progress finished without another submission. Product and bootstrap terminal complete, Engine 2.0.2 and generation-two baseline verified. Root Home was discoverable. Chose Use as Home. Three routes matched Root. One network HOME from clear Media Player showed Root 5479–6977 ms, populated icons and input control, Classic 36 tiles. Network Right and Left changed focus 0 → 1 → 0. Back restored Media Player. Original profile and settings matched except the layout catalog cache (36 → 35 records). Order, hidden entries and display choice matched. Check HC-T4 after software reboot because earlier desktop evidence used different hooks.

HC-T4. Verified restart 522.46 → 35.64 s, marker gone. Both 50 and 52 links resolved to root-owned executable targets. No failsafe. The three routes remained Root. Network Home showed Root 863–4596 ms. Setup opened Home and Recovery reported no prior update without the multi-tile permission denial. Selected LG Home again through Home Chooser, verified stock network Home. HC-T5 requires ordinary on-TV complete removal of this installation. The earlier desktop removal does not exercise that client or generation. Reinstall after verification to meet the requested final state.
### Homebrew case reconciliation

[Initial catalog selection](../../homebrew/catalog/SUBMISSION.md#plan-the-first-catalog-checks) and [Root cases](../development/HOMEBREW-INSTALL-ACCEPTANCE.md#task-8-physical-matrix). Partial observations do not make a case pass.

- HB-CAT-01 passed with private delivery. The missing public Pages tree prevents a live download test.
- HB-CAT-02 normal Chooser path passed. The supported C3 does not naturally offer the integrated fallback. Forced-simulation evidence cannot certify the normal IPK.
- HB-CAT-03 confirmed both first-package states, version cards and complete installation. A stopped legacy Helper was absent on the clean TV. Only the packaged fixtures cover that guard.
- HB-CAT-04 covered LG rejection and approval, populated Home, network Home and Back. HB-CAT-05 covered Home idle and dismissal. HB-CAT-06 covered a software restart. No physical video/Ribbon sequence, external-app idle or owner loss, initial HDMI surface, standby or AC result claimed.
- HB-CAT-07 wizard updates and restart passed. There was no prior installed standalone pair for an in-place product upgrade. Removal of the owner's existing Setup apps was outside the clean pair test. HB-CAT-08 witnessed physical emergency release and stock recovery. Kept the emergency stop set until removal. No separate resume claim.
- HC-T1 cannot exercise a current-generation internal manager already controlling Home on this Chooser installation. HC-T2 observed discovery and populated icons, no injected permission denial. HC-T3 verified network Home, Back, relaunch and return to stock, physical Root key unverified. HC-T4 checked reboot, links and routing.
- The complete Root matrix remains open. This C3 has suitable Python and Home Chooser. No missing-Python installation or alternate manager without changing the environment. No matching signed generation-two update/rollback set in v1.38.0. No forced lock contention, service freeze, power interruption, direct component deletion, destructive failure or upstream review claim. Desktop recovery for the single-tile generation requires a matching build.
- HC-T5 blocked by the automated approval review for full removal on the TV. Returned the Home Chooser selection to CYTV. Do not equate manual stock selection with removal.

Independent display investigation. One issue selected, one observed failure across both repositories, zero passes, reused, blocked, deferred or independently untested display cases. Correct the catalog rendering separately. The hardware matrix above is incomplete. No installer fixes, release acceptance or promotion.

16:17–16:19 UTC. Wrapped the escaped short summaries in paragraphs. Six Pages tests passed, including the new rendering regression. Checked the four manifests and both listing schemas at webosbrew/apps-repo 17710b49. Only the two apps.json files changed compared with the unformatted v1.38.1 draft. Confirmed readable descriptions on the four C3 detail cards, including the Root control with identical markup. Four README tests passed. Closed the private feed. External manager Home Chooser, three routes Root, setup and bootstrap complete. Final Media Player → Root popup 930–4114 ms. Left Root active.

No approval or publication. The remaining review, hardware and generation gaps are release blockers. Active minutes per issue unknown. No user wait excluded from elapsed times.

### v1.38.1 Homebrew verification, 2026-12-28 UTC

16:29:35 handoff. Preserve the original HB-CAT-01–08, HC-T1–T5 and Task 8
selection above. New inputs are release assembly and the independent desktop
reference, with no change to the four reviewed IPKs. HC-T5 now has explicit
authorization for full removal and reinstallation. The earlier removal through
the computer did not exercise this installer. Only the matching Homebrew
installation can establish removal and recovery through the TV.

**Human review.** Razdva122 confirmed review of both Setup 1.0.1 packages,
Home 1.29.0 and Helper 0.11.23 identified by the hashes above. The maintainer
tested Root and No-root installation and CYTV operation after installation
on the project C3 and reported no problems. The launcher was already in use,
and the review concerned the new installation path. AI assistance was used
for implementation, automated QA and preparation of this record. This review
does not claim the maintainer exercised the entire hardware matrix.

**Build comparison.** 16:31–16:32 built the desktop with
`--single-tile --payload-only`. All seven fallback files, Root Home, Root
Updater and System Updater matched the reviewed IPK byte for byte. All four
generation-independent files also matched the public v1.38.0 ARM64 installer.
The three different packages in the original comparison were the embedded
No-root Helper and the two Home resolutions. No OTA generation change.
Local staging is preliminary. The final reference must come from the trusted
macOS job in the selected build.

**HC-T5.** 16:33–16:37. Same C3 and firmware, network remote. Selected LG Home
and verified it from Media Player. The first navigation returned to Restore,
so checked the screen and read back state before continuing. Confirmed full
product removal in Root Setup. Observed package-removal then restart-required.
Verified software restart (uptime 1298.30 to 33.24 seconds and marker absent).
Reopened the same pending removal and continued once. Both UI and receipt
confirmed verified-clean. No product applications, startup links, worker,
executable target or mount remained. The process search matched its own parent
shell only. Provisioning and worker locks and deployment/bootstrap records
remained. No failsafe. Home Chooser retained LG Home and no longer listed
CYTV. One network HOME from Media Player reached LG Home through 4379 ms.
Removed the installer through its separate confirmation to allow a fresh
installation from the same private catalog.

16:35–16:41. Added a trusted independent reference and verified all ten
matching inputs plus the shared assets against the real archives. A unit
fixture initially passed a macOS temporary directory alias to the strict
reader. Resolved that fixture path and reran the affected test. Local gates
passed (20 Homebrew manifest, 15 automatic release, 10 release inputs, three
workflow permissions). Initial PR run 52335376166 could not acquire hosted
macOS runners. Recheck on the changed workflow commit. No acceptance claim.

**Restoration on the project C3, 16:37–16:48 UTC.** The retained removal
screen offered separate installer deletion. Used that action, then stock
Homebrew Channel with the original private test entries. Root Setup 1.0.1
download completed at 16:44. The description was visible. All 333 installed
files matched the reviewed IPK. Closed temporary delivery. At 16:45 confirmed
installation once with LG Home selected. The matching desktop read-only status
saw provision-finalize-starting and did not offer to take over. After completion
it returned installed-recovery-only before Home selection. Both installation
and bootstrap completed. Hooks 50 and 52 resolved to root-owned executable
targets, no failsafe. The first attempted Chooser confirmation while Setup still
displayed component checks left all three routes at LG Home. Network HOME
from Media Player stayed on stock through 11.59 seconds. No evidence that this
first selection was saved. Reopened Chooser, selected CYTV, waited for Done
and the check mark. Default, profile and idle all read back as Root. One
network HOME from Media Player reached the Root popup at 931 ms and it stayed
through 4250 ms. Later readback still showed all three Root routes. Left Root
active. A prior installation on the same bytes covered restart. No claim
that manual full removal preserves personal settings.

#### Hardware scope reconciliation

Use the [original catalog cases](../../homebrew/catalog/SUBMISSION.md#plan-the-first-catalog-checks)
and [physical and Chooser cases](../development/HOMEBREW-INSTALL-ACCEPTANCE.md#task-8-physical-matrix).
Number Task 8 rows 1–21 in document order. This inventory is for the private
packages above. Public delivery and trusted build evidence are separate.

- HB-CAT-01, -02 and -03 have partial results. The saved repositories do
  not establish cancel and retry, this compatible TV selects Root, and a
  previous legacy Helper was absent. The desktop fixtures cover the two
  installation orders. HB-CAT-04–08 retain the pairing, Home, idle, reboot,
  Stop and removal observations above. Physical video and HDMI, external app
  idle and owner loss, old pair upgrade and explicit resume are not established.
- HC-T4 and HC-T5 passed. HC-T1 needs an existing internal-manager installation
  before handoff. HC-T2 has no permission denial recovery observation. HC-T3
  has network rather than physical input evidence.
- Task 8 rows 1 and 18 passed for the clean Chooser install and full product
  removal. Row 2 lacks a TV without suitable Python. Row 3 exposed the earlier
  visible-generation Recovery denial and directed the user to the original
  computer installer. That combination cannot be treated as compatible.
  Row 4 still needs the desktop restore and removal path. Row 5 needs concurrent
  writers. Rows 6–7 lack an accepted signed generation-two update pair.
  Rows 8–11 require controlled interruptions or an internal manager, including
  emergency release with an unresponsive UI. Rows 12–13 require physical
  standby and AC observations. Rows 14–17 need separate destructive component
  deletion trials. Removing the installer after verified cleanup does not
  cover them. Rows 19–21 have partial baseline, personalization and No-root
  evidence. The standalone Helper is distinct from the managed Helper.

Exit inventory at 16:49 UTC. Of 34 selected private hardware cases, four
passed in full (HC-T4, HC-T5 and Task 8 rows 1 and 18), one failed for
the old-generation Recovery control (Task 8 row 3), zero counted as
external reused or blocked cases, and 29 partial or unavailable cases
explicitly deferred by the maintainer. Zero independent untested cases
remain within the approved first-launch scope. Earlier matching observations
above are part of this same run. Developer Mode remains separately deferred.
The maintainer approved only clean installation on this C3 configuration.
Keep previous installations on computer recovery. No parity or release
gate was waived. Do not claim a full matrix pass or upstream approval.

16:49 UTC. Ordinary desktop Engine 1.2.30 matched the signed v1.38.0 archive
(3b0931d0992894a4fcc8b54f353549fb7d045556b7978b2dbbe30b1c6c58696f).
The ordinary Helper inputs are unchanged. PR #1289 integrated for the full
candidate gate while the PR checks were running. No branch protection required
a separate pre-merge matrix. Require the exact final hashes before reusing TV
evidence. Documentation reviewed for setup, existing-install recovery, update
limits and descriptions. Existing localized computer setup and controls remain
unchanged. Catalog deployment and public URL checks follow asset verification.

#### v1.38.1 RC1 failure inventory and RC2 preflight

16:51 UTC RC1 run 52341039617. At 16:52–16:53 the three approved standalone
packages were published under homebrew-no-root-1.0.1. All three public URLs
returned the approved sizes and digests. Stable latest remained v1.38.0.
16:54 approval mismatch on the Linux Root Setup job. The Linux runtime
shard 2 successful-build fixture omitted the now-required Homebrew job.
The hosted macOS phone image check was cancelled for lack of runner capacity.
Dependent aggregate gates failed. Desktop builds succeeded. No RC1 pin.

16:55–17:01 diagnostic run 52341748576 and local inspection of 334 files.
The native English and Russian pairing BMPs were rasterized differently.
#1290 uses the exact approved images for generation two and standalone.
17:02–17:03 focused run 52342936641 still failed approval. 17:04–17:07 run
52343392757 isolated the remaining difference to the generated rollback
release label and the two derived hashes. Keep the v1.38.0 product baseline
and require its entire inventory digest. 17:07–17:09 run 52343897394 passed
the original IPK and manifest approval unchanged. Local successful-build
fixture passed after including Homebrew. No new TV inputs.

17:03–17:10 #1291 added verification on the existing main website deployment
because final public assets appear only after the release merge. Staged
locally with fixtures, ten of ten files matched the reviewed catalog bytes.
No public Pages claim. Thirty integrated Homebrew tests passed. 17:10 freeze
RC2 with #1289, #1290 and #1291. No linked issues. Reuse the Engine check,
C3 and human results only for matching packages. Require a replacement full
run because packaging, workflows and tests changed.

#### v1.38.1 RC2 final verification

[Trusted run 52344628406, attempt 8](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/52344628406/attempts/8)
at 07de0d233170424ff7c0d4da64e4fbe4b9dfeb65. Started 2026-12-28
17:11 UTC. Homebrew passed at 17:15 and both files matched the reviewed
C3 bytes by 17:19. Hosted macOS capacity delayed the Mac builds until
attempt 2. At 18:11 the independent assembly audit compared all ten inputs
and the four shared files using the trusted ARM64 desktop, single-tile
reference and Homebrew artifacts. Attempts 1–7 could not acquire the macOS
HEIC runner. 2026-12-29 04:53 UTC the targeted eighth attempt ran HEIC
in WebKit and Chromium. It passed, followed by all required aggregate gates
by 04:55. No change of runner label, installer rebuild or device retest.

Root Setup SHA-256 `92e386caced2b0450032f29ca443ce43d1339c091e67c9a981328b490efeef17`.
Manifest SHA-256 `4c87c828e875c176ca1e7824ea8314f48ceeafbc818bb83ab2458f8cd0e9d4c7`.
The matching device state and exact hashes above support carrying the
controls, UI, startup and recovery observations into this pin. The separate
three standalone downloads matched their original reviewed digests. The same
C3-only scope, prior-generation recovery failure and explicit deferrals apply.
Publication, feed and public catalog verification are separate gates.
