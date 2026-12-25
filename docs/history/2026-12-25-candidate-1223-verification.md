# Candidate #1223 verification ledger

## Release timings (UTC, 2026-12-25)

- 17:12 handoff (minute precision). The maintainer requested both outstanding merges and a full build without waiting for PR macOS jobs.
- 17:13–17:18 integration and preflight preparation. #1254 and #1250 complete the [23-change inventory](../../release-plan.json). No Homebrew catalog promotion selected.
- Engine 1.2.27 changed with shared code. Signed v1.36.0 baseline SHA-256 `432a996c8e395152cc258562c1553ec98e1ad56f2fd7f268d89043a33d71ceaa`. The candidate installer Engine 1.2.28 passed the transition check with SHA-256 `6d27ac4e070bfee23a61c8d7352f371e0d021056531ac1c706f6f1833e055136`.

## RC1223-PAIR preflight plan

The approval for 0.11.15 does not cover the new Helper. Test the actual published FHD Home with the new Helper on the project OLED55C3RLA, firmware 43.21.71, SDK 11.2.0, Magic Remote available. macOS ARM64, No-root packages over the existing Root SSH connection. No uninstall, reset or new pairing. Both profiles had no pending operation. Original Homebrew Home 1.27.8 and Helper 0.11.21 matched 288 static files. Legacy IDs held 1.27.6 and stopped 0.11.19.

| Case | Expected result |
| --- | --- |
| P00-A | Authenticate v1.36.0 packages. Stop standalone Helper. Install published Home 1.27.0 and candidate Helper 0.11.22 in place under legacy IDs and check static files. |
| P00-B | Start candidate Helper. One network Home from Media Player must show the CYTV popup for at least one second. Inspect the surface separately. |
| P00-C | Stop candidate Helper and check stable LG Home from Media Player with network Home. |
| P00-D | Restore original legacy packages stopped, restore active Homebrew pair and verify routing, retained settings and pending state. Run the transition verifier. |

Scope is the pre-dispatch transition only. No final candidate acceptance, physical key, standby, cold boot, HD device or OTA claim.

## Results (UTC, 2026-12-25)

- 17:14–17:19 (about 5 min). Verified signed v1.36.0 Root, No-root FHD and HD catalogs and package digests. The release ZIP matched its GitHub digest. Exact Home and Helper hashes and the new canonical archive are in the [transition record](../../native/helper-rollback-compatibility.json). Both Updaters move to 0.6.19 because the generated update UI changed. Both README validators passed after the bump, as did 10 input and 4 README tests. Guardian inputs match main.
- 17:19–17:22 (about 3 min), P00-A pass. The Home routing preference alone left a worker running, so the preference was restored and the project Stop adapter used. The maintainer allowed replacement of legacy packages only. Exact request/response wait unmeasured. The project observed IPK installer confirmed both terminal events. All 196 Home and 90 Helper static files matched. No uninstall or data reset was needed.
- 17:22–17:24 (about 2 min), P00-B pass. A pre-start status check was inconclusive. Explicit Start reached READY using retained pairing. Closed both prior popups. From Media Player, network Home produced the expected published Home popup above LG Home across five compositor reads from 1.137 to 5.636 seconds. The SSAP card assertion timed out because it only saw LG Home underneath.
- 17:24 (about 10 s), P00-C pass. Stop dismissed the popup. One network Home from Media Player reached LG Home at 351 ms and remained there at 1602 ms. No CYTV popup on five reads.
- 17:24–17:26 (about 2 min), P00-D pass. Reinstalled both original legacy IPKs in place, 285/285 static files matched and old Helper stayed disabled. Resumed the original standalone Helper using the on-screen Start action. Working packages still matched 288/288 files, pairing retained, routing enabled, one startup input registered, no pending operation. The last active input changed from HDMI 3 to CYTV during testing. Network Home from Media Player showed the standalone Home popup at 1.122–5.498 seconds over the underlying LG Home card. No preference reset or re-pairing. The actual Helper transition verifier passed.
- Exit for the four preflight cases above: 4 observed passes, 0 failures, 0 reused, 0 blocked, 0 deferred, 0 independent untested. This is not a final candidate QA pass. Active time per issue was not measured.

## RC1223 full candidate pass

[Run 51821917348](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/51821917348), source `00ce84e735c1658895191a229bc37b9db3f891f6`. UTC, 25 December 2026. Dispatch 17:28:05, autonomous QA handoff 17:30 (minute precision), C3 available throughout, expanded authorization for removal and edition changes at about 17:32. No owner wait. The previous run took about 34 minutes through assembly. Target window from 18:02 UTC subject to runner and download times.

### Selected plan

The release input report selects controls, startup, UI and recovery. No final results inherited from P00. Case IDs below remain fixed through any replacement builds. The project C3, firmware 43.21.71 / SDK 11.2.0, is rooted. Test both product editions with the macOS ARM64 installer and the saved connection. A network Home check starts in Media Player unless stated. Verify the popup separately from the LG card. Keep owner-only inputs separate from automated observations.

| ID | Changed boundary and failure | Minimum evidence |
| --- | --- | --- |
| A1 | Cross-platform packaging, CI changes | Complete trusted run, pin, verify nine artifact digests, payload manifests, Android metadata and desktop assembly |
| A2 | Engine and rollback UI | Private signed QA catalog verified by prior client, engine, all edition and resolution hashes, rollback and lost-reply fixtures |
| A3 | Homebrew split | Exact unpublished Setup packages, identity, catalogs, embedded versions and negative publication gate |
| A4 | Installer and guides | Packaged CLI, desktop/Android success link and cancellation, locale coverage and links, retirement of archived migration |
| A5 | Held OK and visual changes | Packaged held OK replay with and without repeat flags, separate presses, Classic motion and Minimal, scaled images |
| A6 | Android intent | Real package install and browser handoff on emulator or Android device |
| N1 | No-root install and status | Published baseline and updated Helper on C3, version, status and visible apps |
| N2 | No-root activation | Network Home, popup, Back, repeat, settings and focus, Ethernet panel, Live TV and browser pause |
| N3 | No-root lifecycle | Stop, popup removal, verified restart, restart while stopped and explicit Start, offline and watchdog fixtures |
| N4 | No-root recovery | Actual signed transition and rollback on retained baseline, verify resulting state and usable Home |
| N5 | Removal with inactive Chooser | Ordinary uninstall, status, stock Home, inspect null selector when present |
| R1 | Root delivery and controls | Stock backend installation, settings, network Home, Back, preview, diagnostics |
| R2 | Input rescan and startup | Verified restart, active and disabled routing, recovery and guard status |
| R3 | Root recovery | Signed transition and rollback on retained baseline, verify versions and usable Home |
| R4 | Root cleanup | Ordinary restore and removal, stock routing, verify no pending operation |
| M1 | No-root physical | Magic Remote Home/Back, held OK, Settings/Input and triple Home with popup visible |
| M2 | Power | Standby and offline AC start with physical Home and visible result |
| M3 | Root physical | Magic Remote routing, emergency release and wake after changed startup logic |

Real unrooted Homebrew promotion, public delivery, other models, forced system faults and unrelated features are outside this RC pass. Model-specific reports keep their own confirmation gaps. A private signed archive alone cannot establish live update or rollback. Avoid device work that could obscure an unresolved operation.

### Baseline

17:32–17:34. Both profiles had no pending operation. Standalone Helper active, legacy Helper stopped. The saved v1.36.0 CLI matched GitHub SHA-256 `8a6b386a0fb89d9ef2554439fc874272be64e204cd72137b7dcf2a0436b4c920`. Both read-only status calls returned success.

- 17:34–17:38 (4 min). Both trial Helpers stopped. The installer Stop adapter alone retained the standalone EIM input. Explicitly disabled routing in Settings before Stop and verified zero CYTV inputs. Network Home from Media Player reached LG at 349 ms through 1597 ms. Removed seven known standalone test packages with confirmed terminals. No full profile export was available. Preserved original test package bytes, version and routing observations. Home Chooser 0.3.0 remains installed.
- 17:38–17:45 (7 min). Published No-root installer refused the prior removal handoff during inspection despite a retained verified-clean record. The original CLI required interactive reinstallation consent. Used the authorized Root removal path, with no manual receipt edits. Restart required by device and local state. Software restart at 17:43 verified by volatile marker loss and uptime 1796 to 36 s. Continued original uninstall, verified private cleanup and no pending operation at 17:45:06.
- 17:45:16–17:47:02 (106 s), N1 baseline. Published No-root over Root SSH installed Home and Ribbon 1.27.0, Helper 0.11.15 and Screensaver 0.0.8. Pairing, inventory and startup passed. Physical Home not requested.
- 17:47:59–17:50:33 (154 s), N4 baseline. Added the matching published Updater 0.6.18, absent from the normal install. Verified independent terminal, 41 files and unchanged completed handoff. Published CLI enabled System updates. Engine 1.2.27, supervisor 1.2.13, FHD, three installed components and rollback caches verified with the installed client. No transaction. Network Home from Media Player produced a Home popup from 2.292 to 5.585 s over LG. Inspected running profile availability without publishing its contents.
- A3 private standalone build 17:42–17:43. Both en-US and ru-RU Setup 0.2.17 guide orders, launch refusal, ownership guards, missing component, pairing, Stop, global and handoff fixtures passed on packaged Home 1.27.9 and Helper 0.11.21. Homebrew approval absent.
- A4 guide review. 546 relative file targets resolve in 24 documents including README, CLI, install, desktop, maintenance, recovery, updates, Android, Homebrew, Helper diagnostics, documentation index and 13 translations. All existing localized HTML aliases retained. The English settings alias containing “unpublished” is an inbound link, not visible release prose. The catalogs remain unavailable pending separate approval.
- 17:49. The hosted macOS ARM runner never acquired the HEIC job. The dependent summaries failed. Do not repeat successful package jobs.
- 17:54:47. Attempt 1 ended. Requested only failed/cancelled gates at 17:54:51 (attempt 2). GitHub reported runner capacity exhaustion before the macOS HEIC job started. Neither this event nor the dependent summaries are package failures.
- A4 docs correction. Root Setup offers a controller choice even when Home Chooser is installed. Its embedded No-root path uses local TV services. Standalone DEV still requires LG pairing. The CLI accepts explicit Root SSH for No-root supervisor setup, demonstrated at 17:48.
- 17:59:46–18:00:10. A3/A4. Verified the macOS ARM64 and Homebrew ZIP digests against Actions. CLI 0.31.0 passed code signature verification and the embedded check (642 files). Help omitted migrate-gen2. Prepared two isolated catalogs, two entries each. The Root IPK 0.0.0 SHA-256 is `bd492514718b3c7c27c9193cc71615ab29bc6ed1c27296f228bafde4550df017`. The unapproved staging action produced no site. No channel promotion or install of this unreleased IPK.
- 18:00–18:01. A5. Extracted both graphics variants from the verified macOS ARM64 installer. In Chrome with fixture inventory and service responses, extra Enter downs spaced 140 ms apart with and without repeat flags left the Home choice unchanged until distinct presses reached and changed the switch. Started each input sequence with a separate page load because the prior sequence disabled Home and dismissed the popup. Classic immediate tint, rapid transitions, screenshot and visibility assertions passed for both editions in both packages. No physical input inferred.
- 18:01:34–18:02:07. N1/R1. Against the existing No-root baseline, candidate CLI read-only No-root status and both edition doctors returned exit 0 without pending operations. This is connection and preflight evidence only.
- 18:04:32–18:05:51. A4/A6. Android 0.28.0 (67) metadata, signer field, embedded source, APK digest and 642 files verified. Installed the actual APK on a clean API 35 Google APIs ARM64 emulator. Cold launch reached notification permission. Declined, opened Maintenance and returned. The exact project URL resolved to Chrome and an explicit ACTION_VIEW reached its first-run activity. Separate packaged web replay passed thirteen locales including success link visibility and suppressed cases. No end-to-end tap through the success page: that requires a completed installer session on the Android device, which has no paired TV profile. No GitHub action taken. Stopped the isolated emulator.
- 18:10:41. Attempt 2 cancelled before HEIC runner acquisition for the same capacity reason. Failed gates requested again. Local macOS HEIC test at 18:15 passed WebKit and Chromium decoding, crop and JPEG upload, fallback, cancellation, replacement and stale reply cases. This cannot replace the Actions conclusion.
- 18:15. A1/A5. macOS ARM desktop signature passed deep strict verification. Each packaged Home and Root variant contains a single Minimal entry from invrnt, version 1.1.0, with a decodable nonempty 960×540 preview. No third-party theme fetch.
- 18:26 and 18:42. Attempts 3 and 4 also failed solely on runner acquisition and dependent summaries. Retried failed jobs only. 18:54:38 observed attempt 5 successful, 86 min 33 s from dispatch. Pin 51821917348:5, no hardware acceptance yet.
- 17:34:13–18:42:44 downloads in parallel. Verified all ten Actions artifact identities and SHA-256 values, resuming three interrupted downloads. 18:43:04–18:43:35 local assembly preflight. Nine installers, 644 payload hashes each on Windows and 642 each elsewhere, component versions, APK and desktop package metadata passed. All 26 unsigned outputs checked locally. Discarded provisional CI metadata and checksums, no signed publication. Engine 1.2.28 SHA-256 `6d27ac4e070bfee23a61c8d7352f371e0d021056531ac1c706f6f1833e055136`.
