# v1.41.0 candidate verification

[Release draft #1377](https://github.com/Razdva122/clean-your-tv-lg-webos/pull/1377) · [Inventory](../../release-plan.json) · [Notes](../RELEASE-1.41.0.md) · [Catalog pins](../../homebrew/catalog-candidate.json)

Handoff 2027-01-01 11:23:36 UTC. Product cutoff cf0940d6. Preliminary C3 window opened after offline preparation. No signed matrix, physical acceptance, public feed change or publication. This ledger tracks preliminary and final cases separately. Complete independent forward checks before rollback or removal.

## Preliminary pass on 2027-01-01 UTC

- 11:23–11:26. Collected 18 PRs and 13 distinct issues. The original delivery paths in #1388 and #1390 were superseded. No firmware-specific acceptance inferred. Selected versioned inputs 8a988e0e. README matches protected policy 76f1fc28. Four README, ten input, five ledger and two Guardian shutdown checks passed.
- 11:26–11:27. Matched the v1.40.0 ZIP to GitHub SHA-256 `4e97c57d11aad4133c283b131400e84ba3c43d0a1fb883205e0fd5f176aca676`. Verified Home 1.30.0 and Helper 0.11.32 against the previous accepted plan and package identities. Signed Engine 2.0.4 verified. Engine 1.2.33 digest `03a115134db54ecb7abbb34645627b74a9d5c1b369729382d8a0964307938f78` and 2.0.5 digest `da80ef4c477b0922215f900a8161006e7463a887d1ec2ab03e1ee692aeb16b9a` passed the transition check.
- 11:26–11:28. Built clean Desktop payload and both Setup packages. Five archive tests passed. Root Setup audit failed looking for ribbon-companion. The independent generation 2 reference matched Setup and Desktop. The No-root transition check and both catalogs passed with 17 reviewed entries. FHD Home, Overlay and Helper matched Desktop byte for byte. Offline pair migration and triple update restored state at both resolutions. Helper canonical archive SHA-256 `ed2c410c6861b2fbfbcfbb4421fea31968c751638ff6c47fa2036797cec329d6`. These hashes do not approve the TV transition.
- 11:28–11:29. At 3ec112d9 all seven synthetic remote sequences and 25 bootstrap checks passed. The signed workspace fixture aborted before installation. Isolated reproduction exposed a missing expected_split argument on HostProduct.inspect. The Root Setup audit also omitted the split flag used by the production validator. Both findings concern test adapters.

## Original case plan and current status

The new window routing changes startup, focus and emergency handling. Adding a third package changes installation, identity checks, rollback and the updater. Include the two requested C3 observations in their matching sessions. Unchanged theme content and unrelated hardware are outside this pass. Device evidence must include the artifact, platform, model, firmware, remote, state, expected and actual behavior and recovery outcome.

Initial reconciliation before corrections: 25 selected, 4 passed, 2 failed, 0 reused, 19 blocked, 0 deferred, 0 independent untested. Device and signed artifact cases remain outstanding.

### Test corrections and reconciliation

11:29:51–11:30:20 UTC. The first ledger check required P03 and P04. At edd94190 the two test adapters now use the same split checks as production. Root Setup 1.0.8 passed on the unchanged package, including authorization and original rollback cache. The mandatory workspace gate passed all seven synthetic remote sequences, 25 bootstrap checks and signed fixture update, offline rollback, removal and Root reinstall. No product or package bytes changed.

25 selected, 6 preliminary passes, 0 current failures, 0 reused, 19 blocked, 0 deferred, 0 independent untested. No final acceptance. The device compatibility record remains at the last release pending P07–P09. Run the required pre-dispatch checks again against the eventual committed compatibility input.

### Preliminary C3 session on 2027-01-01 UTC

Project OLED55C3RLA, firmware 43.21.71, SDK 11.2.0. Published macOS arm64 CLI v1.40.0 over Root SSH. All inputs below were from the paired network remote. No physical input, mains cycle, first paint or final candidate acceptance inferred.

- 11:38:50–11:39:25. Supplementary #1189 observation on Desktop Root 0.34.3 before changing editions. Media Player → Settings → Screensaver → Clock only → Preview. All seven registrations and dismissals observed. In order, actual gaps in ms after Back and OK were 260/260, 1019/1032 and 6010/6016. Including the first open, OK to registration took 1672, 1429, 984, 1550, 1568, 844 and 919 ms. Alternating Back and OK to dismissal took 349, 169, 142, 135, 141, 135 and 159 ms. Final focus returned to Preview. Restored Soft glow. Repeat C3-ROOT-1189 only on the new Root artifact.
- 11:42:00–11:46:27. Verified Root recovery before supported removal. The installer required a restart. Confirmed software reboot by uptime and marker, then completed removal and kept ownership and completion records. Both profiles idle, no conflicting packages, startup hooks or profile override. From Media Player, network Home reached LG Home at 295 ms and remained there at 1517 ms.
- 11:46:27–11:47:57. Installed published Home 1.30.0 and Helper 0.11.32 via the ordinary No-root installer. Verified both versions and all 191 and 96 static files respectively. Helper initially stopped. An early manual Start without pairing left the app catalog empty. The pairing screen opened after Stop.
- 11:50–11:54:34. The initial pairing action was denied by platform review. On the verified C3 the guarded remote checked Helper foreground and an exact match to the selected frame before requesting and confirming LG pairing. The setup log showed ready then paired. The Stop latch remained set. A mistaken local-file assumption and a failed log filter stopped two host probes before Start. This TV had no fallback pairing file. After explicit Start, network Home from Media Player reached the published Home at 1083 ms, stable at 2093 ms. Stop returned to LG at 289 ms, stable at 1516 ms.
- 11:54:34–11:55:20. Replaced only Helper through the package manager. Terminal status 30 at 945 ms. All 191 Home and 97 candidate Helper static files matched. Helper remained stopped until explicit Start. Controller running and worker ready without another pairing request. Media Player network Home reached the published Home surface at 1293 ms, stable at 2534 ms. This uses the observer from 0563dcc8 for the original surface. Platform review refused a separate optional app-picker input. No app inventory or credential contents inspected as proof of pairing.
- 11:56:09–11:57:10. Stop returned network Home to LG at 301 ms, stable at 1541 ms. Restored Helper 0.11.32, terminal status 30 at 882 ms. Verified all original static files. Explicit Start worked without another LG prompt. Network Home reached the published Home at 1285 ms, stable at 2295 ms. The clean baseline validator accepted both original IPKs and the replacement against the compatibility record. Signed update and rollback remain separate.

At 9e0e7a98 the candidate staging tool accepted the triple payload count and rejected duplicated hashes before transfer. Eight staging tests passed. No product bytes changed.

Exit reconciliation before full dispatch. All 25 original cases retained plus P10. 26 selected, 10 preliminary passes, 0 current failures, 0 reused, 16 blocked on the signed build or subsequent dependencies, 0 deferred, 0 independent untested. Final acceptance remains open.

### RC1 build outcome

[Run 53135319808:1](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/53135319808), source 345e9b69, 11:59:40–12:17 UTC. 22 jobs passed, four skipped, two failed. Android fresh install, Linux, Intel Mac, browser and runtime checks passed. Downloaded catalog archive SHA-256 bbda4d69488adf89d54d304f815603ef82137c58a954d8b3d73f76d41838cfb0 matched GitHub. All 17 catalog files matched the reviewed hashes.

- [Windows](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/53135319808/job/164540916484) failed on a migration test using backslashes in the expected file set while the TV walker joins names with a slash. Reproduced using Windows path strings and the unmodified Node walker. Forward slashes passed.
- [ARM64 routing](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/53135319808/job/164540916375) rejected the first worker read within a second of dispatch. The original response was not retained. The same validator subsequently accepted [child 53135389903](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/53135389903) on macos-15. It completed successfully without parent delivery. No child artifact substituted.
- Exit before host-only corrections. 26 selected, 10 preliminary passes, 16 blocked, zero failed planned device cases, reused, deferred or independent untested. The incomplete build cannot be pinned for A01. No final acceptance. The Windows test input requires a replacement run. Preserve existing P01–P10 and the restored C3 baseline.

### RC2 preflight

12:17–12:18 UTC. [#1401](https://github.com/Razdva122/clean-your-tv-lg-webos/pull/1401) fixed the Windows test paths and asserted the explicit rejection reason. Added a five-second pause before the first ARM64 snapshot without changing identity checks or the job-based deadline. The transient cause remains unconfirmed. All 26 focused migration and routing tests passed. Integration policy passed. Use the full replacement matrix for native Windows and ARM64 evidence.

The release input comparison against RC1 requires a new build for `tests/cytv/test_no_root_migration.py`, `scripts/arm64_queue.py` and `tests/setup/test_arm64_queue.py`. No application, assembly, catalog, package or compatibility inputs changed. No additional device operation required before dispatch. 26 selected, 10 preliminary passes, 16 blocked on the complete signed build or later dependencies. Zero current planned failures, reused, deferred or independent untested. No final acceptance.

### RC2 selection

[53137547924:1](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/53137547924), source f163976281709ae50bd50e28df9a7aa4d6896562. 12:20:03–12:38:38 UTC, 18m35s. Full matrix successful. Windows host checks passed. [Child 53137627647](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/53137627647) first showed a generic workflow name before its expected title appeared. The parent admitted it after normal verification. macos-15 queue 12:20:43–12:25:59 (5m16s). Reviewed delivery receipt for job 164547966790, parent and route 53137547924-1, 214 file entries. Verified the RC2 Homebrew artifact SHA-256 89ffce4635f34550651c1f2840ffd3036c5ddeee6a957fe4fcfd3169c2997995 and all 17 catalog hashes. API 35 fresh installation passed. Android upgrade remains separate. Pin verified at 12:39 UTC. A01 still needs signed inventory verification. No acceptance or publication.

### RC2 signing failure

[Private QA run 53139716763](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/53139716763), 12:39:41–12:40:34 UTC. The protected job refused System signing. Both publication jobs skipped. Reproduced at 12:41:33 using the prepared catalog from the unchanged Desktop inputs, trusted identity projection, test provenance and an ephemeral key. The QA signer looked up a separate Overlay version. The manifest binds both Overlay variants to Home 1.31.0. No signed QA artifact exists.

All 26 cases retained. Ten preliminary passes. A01 blocked by missing signed catalog and 15 downstream cases blocked. Zero planned device failures, reused, deferred or independent untested. No final acceptance. The Windows host suite and Android fresh install on RC2 cannot prove the final signed inventory or Android in-place upgrade. A new signer input requires another full candidate. No TV changes since restoration.

### RC3 preflight

[Correction #1402](https://github.com/Razdva122/clean-your-tv-lg-webos/pull/1402), 12:41–12:43 UTC. The QA signer now compares Overlay with the Home version. Verified the legacy and generation 2 signing fixtures, including mismatch rejection, using ephemeral keys. The bound workspace signed the triple and both Root variants before the seven relay replays, 25 bootstrap checks and signed offline product round trip. On the prepared local catalog, verification also passed for all four releases and the complete staging inventory. This evidence does not authorize any device transfer.

Removed the superseded pin. The guarded inputs changed in `scripts/sign-system-candidate.cjs`, `scripts/check-pair-workspace.sh` and `tests/system_updates/candidate-signing.cjs`. Integration policy passed. Use the replacement matrix as the full CI gate. No product, device or package changes. Preserve P01–P10. All 26 cases retained with 10 preliminary passes, 16 blocked on the new complete build, signatures or downstream dependencies, zero current planned failures, reused, deferred or independent untested. No final acceptance.

### RC3 selection

[53140339597:1](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/53140339597), b9df8175ee703dfc5ae01c4db15cf18fca1db565. 12:45:16–13:05:19 UTC, 20m03s. Full matrix successful. The protected workspace preflight passed the new split signing fixture. Reviewed [ARM64 child](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/53140441487/job/164556752006), macos-15 queue 12:46:11–12:47:10 (59s). Delivery receipt source and route matched, with 214 entries. All five No-root component hashes matched the preliminary catalog. Receipt CLI SHA-256 0aabf78b5af4afd64042f3c90a18bf1ec1f37eb6d0aa178c56061e7ad46d9821, Desktop archive 88ac8573297b874570039907fac1f533c7c05aaf6b294ac6dd9f1897a1179609. Homebrew download SHA-256 44397df40ffa976e57fdb7ce1e264b581285a39db256435bccf10ab8b4ac4fa4 verified with all 17 reviewed entries. [Windows](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/53140339597/job/164556583230) passed host and build checks. [Android API 35](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/53140339597/job/164558703152) passed fresh installation, both editions, synthetic status, bounded replay and recovery data retention. The local host lacks an Android emulator for in-place upgrade. Pin verified 13:05 UTC. No final acceptance.


### RC3 private signing and device pass, 2027-01-01 UTC

- 13:05:59–13:07:23. [Private signing 53142606066](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/53142606066) succeeded. Publication and maintenance skipped. Downloaded archive SHA-256 23295b0c36cde114eeee917b8580beb1b6808900dda2e470058e6b86a9aa215f matched GitHub. At 13:16:30 the offline verifier accepted the signature, provenance and all four variants. Compared all signed IPKs and tarballs to the local rehearsal including Engine 2.0.5. At 13:22:16 the macOS ARM64 CLI digest matched its receipt and all 678 embedded payload hashes passed, including both Home and Overlay variants and Helper. A01 passed. [Linux host checks](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/53140339597/job/164556583289) included install conflict, protected empty service directories, identity changes and interrupted Root Beta recovery. A03 passed with the Windows checks. A02 remains incomplete.
- Project OLED55C3RLA, firmware 43.21.71, SDK 11.2.0, macOS ARM64 CLI 0.35.0, saved Root SSH, paired network remote. 13:22–13:24. Confirmed both profiles idle. Installed the missing Supervisor 1.2.13 through enable-system-updates. Published Home 1.30.0 and Helper 0.11.32 remained installed. From Media Player the published Home registered after 4800 ms, stable at 5828 ms. Russian Classic layout with five columns, automatic clock, Home enabled and retain source off.
- 13:24:58–13:27:58 N01. Matched the on-screen offer to source b9df8175 and 53140339597:1. Confirmed install on the TV. Engine completed before the package transaction. Observed suspending, installation of Overlay then Home then Helper, verifying and complete. All 12 Overlay, 193 Home and 97 Helper static files matched the signed FHD payload. Both installer samples showed running, PID present and no stop/watchdog. Service booleans were null. Closed the offer via qa-cancel. Temporary staging expires on restart. Initial CARD preserved tile order and preferences without another pairing request. Media Player → one network Home → stable Home CARD, first seen at 1066 ms and stable at 2334 ms.
- 13:28–13:30 N02 failed. Selecting the installed Ribbon theme reported that a compatible Overlay was required. Home stayed on Classic. Root getAppInfo confirmed click.cytv.overlay 1.31.0, transparent Overlay, 1920×1080. The installed CARD checks this exact ID and version. Public shell getAppInfo and listApps returned access denied (-1). This is a separate caller from the CARD, whose own reply remains unknown. N03 cannot establish the required starting layer. The protected Stop and Start observation is pending physical input. No fixes or rollback yet.
- Interim inventory. 26 selected, 13 passed, one failed, seven blocked, five outstanding, zero deferred. The forward state remains required for physical emergency exit before N04. This is not an exit reconciliation or acceptance.

```cytv-qa
{
  "source": "aec9efb29971daf2733412df13bc456e26e08601",
  "plan": {
    "P01": [
      "Check published package identities and authenticated Engine transition",
      []
    ],
    "P02": [
      "Verify both Homebrew catalogs and all five packages against Desktop and the independent reference",
      []
    ],
    "P03": [
      "Verify Setup Root Home companion and rollback cache with clean-root.py",
      []
    ],
    "P04": [
      "Exercise signed offline transition, reservation and rollback with the candidate workspace",
      []
    ],
    "P05": [
      "Exercise both resolutions of pair migration and triple update with offline state restoration",
      []
    ],
    "P06": [
      "Check README, release inputs, QA inventory and Guardian shutdown with and without remote loss",
      []
    ],
    "P07": [
      "Verify current C3 state and recovery readiness before staging the published pair",
      [
        "@c3"
      ]
    ],
    "P08": [
      "Use published Home with replacement Helper, check static files, pairing, Start, network Home, Stop and LG routing",
      [
        "P07"
      ]
    ],
    "P09": [
      "Restore the original Helper, verify baseline and record actual compatibility against the candidate archive",
      [
        "P08"
      ]
    ],
    "A01": [
      "Audit pinned full artifacts, signing, provenance, both resolutions, all hashes and recovery inventories",
      [
        "@build"
      ]
    ],
    "A02": [
      "Verify signed Android upgrade and preserved private profiles on emulator",
      [
        "A01"
      ]
    ],
    "A03": [
      "Frozen Desktop install conflict, empty-directory reinstall, identity recovery and interrupted Root Beta uploads",
      [
        "A01"
      ]
    ],
    "N01": [
      "Signed No-root migration with compatible supervisor, Engine, profile and Helper pairing",
      [
        "A01",
        "P09",
        "@feed"
      ]
    ],
    "N02": [
      "Check CARD startup, Ribbon focus over player, Back, settings, emergency Stop and Start",
      [
        "N01",
        "@physical"
      ]
    ],
    "N03": [
      "Standby and wake with visible Overlay over LG, verify no second launch and input ownership",
      [
        "N01"
      ]
    ],
    "N04": [
      "Signed rollback and original two-package routing after forward checks",
      [
        "N01"
      ]
    ],
    "N05": [
      "Developer Mode guided conversion, explicit rejection recovery and no resubmission on unknown result",
      [
        "A01",
        "@devmode"
      ]
    ],
    "N06": [
      "Desktop Restore, LG routing and verified removal, then recheck idle profiles",
      [
        "A01",
        "@c3"
      ]
    ],
    "R02": [
      "Desktop native Root install, CARD startup, Ribbon, Back, emergency LG and verified recovery",
      [
        "A01",
        "@c3"
      ]
    ],
    "C3-ROOT-1189": [
      "Measure seven Root Preview registrations and dismissals after Back and OK during R02 before removal",
      [
        "R02"
      ]
    ],
    "R03": [
      "Standby and wake, physical Home, Back and stock fallback",
      [
        "R02",
        "@physical"
      ]
    ],
    "R05": [
      "Arm #1227 Guardian and input-wait capture before mains restart, observe before first input, then Home and Back",
      [
        "R02",
        "@ac"
      ]
    ],
    "R06": [
      "C1 compositor lease, startup and idle CARD, Home Overlay and emergency release",
      [
        "A01",
        "@c1"
      ]
    ],
    "H01": [
      "Root Setup admission, generation 2 Chooser, LG interlock, signed update and rollback",
      [
        "A01",
        "@c3",
        "@feed"
      ]
    ],
    "H02": [
      "No-root Setup three-component installation, icon and version checks, missing Overlay repair and removal",
      [
        "A01",
        "@c3"
      ]
    ],
    "P10": [
      "Check signed QA staging counts and duplicate rejection before transfer",
      []
    ]
  },
  "results": {
    "P01": [
      "passed",
      "Published and candidate hashes below"
    ],
    "P02": [
      "passed",
      "RC4 preflight below. 17 reviewed files, reference comparison and archive checks below"
    ],
    "P03": [
      "passed",
      "RC4 preflight below. Root Setup audit repeated on the same bytes with the correct split contract"
    ],
    "P04": [
      "passed",
      "RC4 preflight below. Signed fixture transition, offline rollback, removal and Root reinstall"
    ],
    "P05": [
      "passed",
      "RC4 preflight below. pair-ota.py and schema 2 comparison below"
    ],
    "P06": [
      "passed",
      "RC4 preflight below. Policy and focused gates below"
    ],
    "P07": [
      "reused",
      "Published baseline installed after verified removal, both profiles idle and LG routing confirmed"
    ],
    "P08": [
      "passed",
      "RC4 preflight below. Verified mixed-pair files, explicit Start without a pairing prompt, stable network Home and Stop to LG"
    ],
    "P09": [
      "passed",
      "RC4 preflight below. Verified restored files, Start, network Home and clean compatibility record"
    ],
    "A01": [
      "blocked",
      "RC4 signed artifacts are unavailable. A new full build is required after the guarded inputs changed."
    ],
    "A02": [
      "blocked",
      "RC4 signed artifacts are unavailable. Fresh API 35 smoke passed. No local Android emulator or SDK system image to exercise in-place upgrade with synthetic profiles."
    ],
    "A03": [
      "blocked",
      "RC4 signed artifacts are unavailable. Reconcile artifact-specific evidence against the new build."
    ],
    "N01": [
      "blocked",
      "RC4 signed artifacts are unavailable. Requires matching private signatures and final Helper bytes."
    ],
    "N02": [
      "blocked",
      "RC4 signed artifacts are unavailable. Verify production Ribbon, Stop and Start. Simulated input is recorded separately."
    ],
    "N03": [
      "blocked",
      "RC4 signed artifacts are unavailable. Requires Ribbon activation and a restored Overlay over LG on that build."
    ],
    "N04": [
      "blocked",
      "RC4 signed artifacts are unavailable. Requires matching private signatures and final Helper bytes."
    ],
    "N05": [
      "blocked",
      "RC4 signed artifacts are unavailable. No verified Developer Mode target. Project C3 uses Root SSH."
    ],
    "N06": [
      "blocked",
      "RC4 signed artifacts are unavailable. Reconcile artifact-specific evidence against the new build."
    ],
    "R02": [
      "blocked",
      "RC4 signed artifacts are unavailable. Repeat the affected RC3 failure on the packaged fix."
    ],
    "C3-ROOT-1189": [
      "blocked",
      "RC4 signed artifacts are unavailable. Requires R02"
    ],
    "R03": [
      "blocked",
      "RC4 signed artifacts are unavailable. Requires R02 @physical"
    ],
    "R05": [
      "blocked",
      "RC4 signed artifacts are unavailable. Requires R02 @ac"
    ],
    "R06": [
      "blocked",
      "RC4 signed artifacts are unavailable. No C1 test device available"
    ],
    "H01": [
      "blocked",
      "RC4 signed artifacts are unavailable. Setup and Chooser routing passed. Signed update and rollback require generation 2 Root staging unavailable in the No-root-only QA tool"
    ],
    "H02": [
      "blocked",
      "RC4 signed artifacts are unavailable. Repeat the affected RC3 failure on the packaged fix."
    ],
    "@c3": [
      "available",
      "Maintainer authorized the project C3 QA window"
    ],
    "@build": [
      "unavailable",
      "RC3 superseded by changed product inputs. No RC4 artifacts yet."
    ],
    "@feed": [
      "unavailable",
      "RC4 private signatures require successful build and artifact audit."
    ],
    "@physical": [
      "unavailable",
      "RC3 physical Stop observed. No new physical input scheduled during unattended QA."
    ],
    "@ac": [
      "unavailable",
      "Mains cycle requires a prepared Root session and owner action"
    ],
    "@devmode": [
      "unavailable",
      "No verified Developer Mode session on a test device"
    ],
    "@c1": [
      "unavailable",
      "No C1 test device available in this session"
    ],
    "P10": [
      "reused",
      "Eight staging tests on 9e0e7a98"
    ]
  }
}
```

### N02 focused investigation, 2027-01-01 UTC

The maintainer requested an immediate Ribbon fix while RC3 remains installed.
The signed CARD verifier replay accepts the privileged SAM response but rejects
the public denial (-1) and timeout. The exact CARD bridge reply was not captured.
Exercise a restricted caller with the packaged pair, including missing, stale
and incompatible peers. These host checks cannot replace N02 on a new candidate.
The original pass and outstanding device cases remain open.

At 83762018 the unpacked No-root HD and FHD pairs and both FHD Root
variants (native and Home Chooser) passed the Chrome split-pair check.
The restricted bridge simulation used the packaged Overlay for the reply.
Selection, confirmation with partial metadata, and saved Ribbon succeeded.
A wrong version, stale reply, missing package or unanswered launch did not
enable Ribbon. The same test on signed RC3 stopped at the first missing
probe. Four focused routing and rendering tests passed. No device change.
Actual LG preload and relaunch delivery still require candidate verification.

### N02 C3 focused follow-up, 2027-01-01 UTC

15:03 UTC. Maintainer opened the C3 window for the fix. Recheck installed
identity, Helper and idle state after the break. Host results cannot establish
LG preload delivery or the actual CARD response. Preserve RC3 rollback state.

- Project OLED55C3RLA, 43.21.71 / SDK 11.2.0, macOS ARM64, saved SSH and network remote. Rechecked signed FHD Home and Overlay 1.31.0, Helper 0.12.0 and idle profiles. The actual running RC3 Home returned false and errorCode -1 for Overlay getAppInfo via PalmServiceBridge. Direct inspection resolves the earlier caller uncertainty.
- The initial fix failed the warm case. A second full preload returned success without delivering any relaunch event. A normal launch delivered the request and a positive acknowledgment in a temporary in-memory test, leaving an invisible layer. Closed that test layer. Changed the probe to use normal delivery and dismiss its inactive window after acknowledgment.
- Tested the changed FHD pair under separate temporary application IDs without services. Selection and confirmation passed through ThemeManager and via Settings → Themes → Classic → Ribbon with the network remote. Saved Ribbon survived relaunch. Without a catalog service the CARD waited for discovery. Signaled catalog completion through the inspector to exercise delegation with an empty inventory. Confirmed visible Overlay, focus on Settings and return to CARD settings. A direct Overlay launch over Media Player showed both layers, and network Back left only Media Player. After removing only the QA Overlay, Ribbon was correctly refused and Classic remained selected.
- Four Chrome pair checks passed (No-root HD/FHD, native Root and Home Chooser FHD). These tests do not establish production catalog delivery, Helper Home interception, physical emergency exit, standby or acceptance of a replacement signed build. Preserve the original RC3 results and repeat affected N02/N03 cases on that build.
- Removed both QA apps and verified their absence. Media Player in foreground. Matched all 12 Overlay, 193 Home and 97 Helper static files again, Helper running, no Stop or watchdog marker. Four focused routing and rendering tests passed.

### Next candidate scope, 2027-01-01 UTC

The maintainer selected #1404 (0cc4a1bb, partial #1403) and #1405
(7e326319) for the next candidate. Neither change is in signed RC3.
Check the combined source for conflicts and verify the split Helper package
includes the idle-path fix. Reuse the factory Node replay and PR coverage.
Keep #1403 open pending the requested field evidence. Recheck updated Helper
bytes, Home, Stop, rollback and both catalog pins before release acceptance.

15:12 UTC. Local merge-tree of 7e326319 and 0cc4a1bb had no conflicts.
The combined public split Helper 0.12.0 IPK (SHA-256
`777bf27c65c49eb8b3ab07b0d7dfbd34df4b616075af02fb100a0b70aa8a4f04`)
contains the request hint change, catalog outage guard and split routing.
This was a packaging check only. No replacement full build or TV install.

### RC3 continued device pass, 2027-01-01 UTC

- N02 physical triple Home from Media Player reached LG according to the maintainer. On C3, LG CARD, two stopped samples, Stop set, no worker PID or watchdog. Start succeeded and network Home reached CYTV CARD at 1055 ms, stable at 2280 ms. Ribbon failure remains.
- N04 confirmed rollback in the on-screen Recovery flow. Observed rolling-back, verifying-rollback and rolled-back. Home 1.30.0 and Helper 0.11.32 matched 191 and 96 static files. No Overlay remained. Foreground-only observation saw LG underneath. Repeated with the published surface check from Media Player, verified the original CYTV window at 1037 ms and stable at 2051 ms. The maintainer requested unattended QA. Three network Home events left Helper running. Check a bounded synthetic Home sequence separately, then repeat P08/P09 because #1404 changes the candidate Helper archive.
- 15:20–15:22 UTC P08/P09. Three 110 ms Home presses on the named Magic source from Media Player stopped published Helper in 661 ms, stock routing verified. Installed #1404 Helper with terminal 30 in 941 ms and verified 191 published Home and 97 candidate files. Explicit Start with retained pairing. Network Home reached the published surface at 1295 ms, stable at 2533 ms. Synthetic triple in 660 ms stopped the candidate, network Home reached LG at 296 ms, stable at 1527 ms. Restored prior Helper with terminal 30 in 846 ms, all 191 and 96 files verified. Explicit Start and network Home at 1282 ms, stable at 2296 ms. Baseline verifier passed against the new canonical digest.
- 15:22–15:27 N06. RC3 CLI Restore returned LG Home at 265 ms, stable at 1533 ms. Declined unrelated Debloat restoration by continuing non-interactively after status. The No-root removal request required Root cleanup with Supervisor present. Continued through the saved Root profile, verified disabled startup and requested restart. Software reboot confirmed by uptime 13285.98 → 31.92 and missing marker. Original continuation reported verified removal, no packages or conflicting hooks and both profiles idle.
- H02 needs the pinned standalone Setup and real package visibility. Use verified local RC3 IPKs in the wizard order because the publication feed still serves the prior version. Inspect before and after the missing Overlay step. Do not publish the QA catalog.
- 15:27–15:30 H02 failed. Pinned Setup 1.0.10 and standalone Home/Overlay 1.31.0 and Helper 0.12.0 installed (terminal 30). On project C3 the wizard counted 0/3, 1/3, 2/3 and 3/3 correctly but lost its next action after Home. Retry reproduced the error. The Setup page's own bridge returned only existence from getAppLoadStatus and error -1 from getAppInfo for all three. Verified icon files within the 193/12/97 static files, visible Home/Helper and hidden Overlay. Helper remained stopped. Removing only the standalone Overlay produced 2/3 with the correct missing component but no repair action. Reinstallation from the pinned IPK succeeded and metadata access still failed. Pairing from the wizard was unreachable. Public Homebrew download untested.
- 15:30 UTC H02 cleanup. All four standalone apps removed, terminal 31 each, no hooks, profiles idle. Network Home reached LG at 265 ms and was stable at 1266 ms. R02 now requires the actual Desktop Root activation and recovery contract. The standalone tests cannot cover native routing, Root preview or standby.
- 15:30–15:33 UTC R02 failed. RC3 signed Desktop CLI on macOS ARM64, standard native Root on the project C3. After successful package registration the original worker stopped at root-deploy. Its traceback ends at deploy.py verify_split_registration, line 308, ModuleNotFoundError for runtime. Both SAM records were web apps in category home with matching 0.35.0 CARD and transparent Overlay. Stock LG Home remained selected. CLI status retained the request and gave no resume authority. Original driver did not reach provisioning or activation. No second install. This blocks native startup and emergency tests, Preview #1189, R03 and R05. Initiated supported cleanup. H01 requires separate verification of Homebrew Root on a clean device.
- 15:34–15:36 UTC. R02 recovery removed project packages. Verified missing QA marker and uptime 572.69 → 36.12 after the required software restart. Official continuation confirmed clean removal. Both profiles idle, no startup hooks, LG from Media Player at 266 ms and stable at 1267 ms. H01 requires separate Setup admission and local routing. The signed generation 2 bootstrap exists, but system-updater/bootstrap.py qa_stage accepts only No-root, and tv-dev requires the different direct Root envelope. Do not mix the two.
- 15:38–15:42 UTC H01. Root Setup 1.0.8 from the checked RC3 catalog passed admission with Home Chooser, native interception disabled. Installed Home and Overlay 0.35.0, screensaver 0.0.8 and updater 1.2.13. Chooser listed both windows. Selected Home, confirmed network Home from Media Player reached Root CARD at 5086 ms, stable at 6322 ms. Restored LG through Chooser before removal and verified stock Home at 1050 ms, stable at 2052 ms. No forced interlock bypass or feed substitution. Signed update and rollback remain blocked by missing generation 2 Root staging as described above.
- 15:43 UTC. Removal left only the standalone installer tile. Both Root hooks absent. The native pre-restart probe expected an explicit LG default. Here the setting was null, the documented Home Chooser release probe reported installed, no state directory and no gate. Network Home from Media Player reached LG at 268 ms and remained there at 1270 ms. Continued the required restart with the Chooser-specific checks.

### RC3 exit reconciliation

[Original 26 cases](#original-case-plan-and-current-status), build 53140339597:1 and private signatures 53142606066. 15 observed passes, 3 failures (N02, R02, H02), 0 reused, 8 blocked (A02 emulator, N03 Ribbon, N05 Developer Mode, C3-ROOT-1189/R03/R05 native activation, R06 C1 hardware, H01 generation 2 staging), 0 deferred and 0 independent untested. See the dated cases above. The existing graph cannot express the missing Root-only staging tool separately from No-root feed access or the missing Android upgrade target. Keep both cases open. This inventory permits focused fixes. Acceptance remains open.

- H01 recovery at 15:45 UTC. Verified reboot marker gone and uptime 567.27 → 33.62 s. Supported continuation finished. Removed the remaining QA installer tile (terminal 31), both profiles idle, no project apps or startup hooks. Network Home from Media Player reached stock LG at 306 ms, stable at 1525 ms.

### RC4 preflight on 2027-01-01 UTC

- #1404 and #1405 merged at 4520aa2a and 3b49680b. #1406 includes the agent-operated synthetic emergency check, isolated Root deploy transport and restricted Setup guidance. The physical observation on RC3 is separate. The simulation path stopped both 0.11.32 and the candidate 0.12.0. The complete CLI wrapper has host coverage only. No simulated test constitutes physical acceptance.
- The initial #1406 CI shard cached runtime/provision.py as provision. The test now loads the actual bundled support file. All ten split tests passed with the conflicting module preloaded and the original module restored afterwards. No package inputs changed in eb80da75.
- P01–P06. Verified signed stable Engine against both candidate archives, same digests as the original preflight. Verified all 17 catalog hashes, both Setup checks, independent Root reference, recovery cache, Desktop component parity and offline pair migration and triple update with state restoration at 1920×1080 and 1280×720. The signed workspace fixture, replay and bootstrap checks passed on 2afe26d2. Protected README policy 76f1fc28 and four setup tests passed. Reuse unchanged Guardian and duplicate-rejection tests. Ten split tests passed with a registration case that excludes runtime. Chrome exercised restricted metadata, ambiguous pair guidance, mismatched versions, Homebrew access and normal pairing. The UI offers manual comparison on access failure and does not authorize an unverified launch.
- P07–P09. Reuse C3 readiness for the same mixed installation. The tested replacement Helper IPK SHA-256 is 777bf27c65c49eb8b3ab07b0d7dfbd34df4b616075af02fb100a0b70aa8a4f04. Its canonical archive 3b6261dbe76a7d870371d998af5c4e85a15ca5b6f1c501c74088664a47882cf3 and original pair matched verify_baseline. The subsequent Setup and Root fixes did not change that Helper.
- The release-inputs.py comparison with b9df8175 requires a full build. Changed guarded inputs follow.
  AGENTS.md, homebrew/catalog-candidate.json, homebrew/tests/transition-ui.cjs, native/app/native.js, native/app/state-permissions.js, native/clean-pair-compatibility.json, native/prototype/test-state-permissions-linux.cjs, root-edition/deploy.py, root-edition/ribbon/check-split.cjs, root-edition/ribbon/split-availability.js, root-edition/ribbon/split-card.js, root-edition/ribbon/split-overlay.js, root-edition/tests/test_split_overlay_package.py, scripts/c3-helper-qa.py, scripts/c3-triple-home.py, single-home/desktop-setup/ui.js, tests/controller-watchdog.cjs, tests/cytv/test_c3_triple_home.py, tests/home-control-bridge.cjs
- Pre-dispatch inventory, 26 selected, 8 passed, 2 reused, 16 blocked on final artifacts or hardware, no deferrals or independent untested cases. RC3 findings remain open for verification on RC4. No publication or final acceptance.
- 16:12 UTC. PR #1406 passed 13 checks with 4 conditional skips. Merge aec9efb2 matches the tested tree. Inventory collected against origin/main.
