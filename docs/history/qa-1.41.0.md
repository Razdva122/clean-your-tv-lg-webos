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
  "source": "c7167eab4eb97125790b8207b475614bb0e0eb1c",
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
      "RC6 preparation below. Authenticated stable Engine and both archives, baseline ZIP and IPKs."
    ],
    "P02": [
      "passed",
      "RC6 preparation below. Desktop, five IPKs, catalogs and independent reference."
    ],
    "P03": [
      "passed",
      "RC6 preparation below. Root Setup companion and recovery cache."
    ],
    "P04": [
      "passed",
      "RC6 preparation below. Signed workspace, reservation, rollback and reinstall at 75e180dd."
    ],
    "P05": [
      "passed",
      "RC6 preparation below. Pair migration and triple update, both resolutions."
    ],
    "P06": [
      "passed",
      "RC6 preparation below. Protected README, inventory review and unchanged Guardian shutdown tests."
    ],
    "P07": [
      "passed",
      "RC6 preparation below. C3 readiness and original installation."
    ],
    "P08": [
      "passed",
      "RC6 preparation below. Changed Helper, Start, routing, synthetic Stop and stock Home."
    ],
    "P09": [
      "passed",
      "RC6 preparation below. Restore, original file comparison, routing and verify_baseline."
    ],
    "A01": [
      "passed",
      "RC6 selection and remaining archive audit below. All nine installer applications, receipt, catalogs, signed inventory and recovery data verified offline."
    ],
    "A02": [
      "passed",
      "RC6 API 35 clean CI and separate original-signer 70 to 71 upgrade with retained synthetic state and no replay below."
    ],
    "A03": [
      "reused",
      "RC5 installer host cases, unchanged cytv sources and passing RC6 Linux and Windows jobs. Archive checks tracked separately in A01."
    ],
    "N01": [
      "passed",
      "RC6 signed pair migration, retained layout and running Helper. See C3 log below."
    ],
    "N02": [
      "passed",
      "Physical Home over Media Player and Back confirmed below. Retain the RC6 settings and P08 emergency simulation evidence, distinct from hardware input."
    ],
    "N03": [
      "passed",
      "Quick Start+ on. Same-boot observation below. One Overlay and owned input. Helper saw Home already in foreground and did not dispatch another wake launch. Underlying LG CARD changed before that observation."
    ],
    "N04": [
      "passed",
      "Post-boot rollback without Stop succeeded first attempt. Original files, grid and Home verified."
    ],
    "N05": [
      "blocked",
      "No verified Developer Mode target."
    ],
    "N06": [
      "passed",
      "Restored LG, removed supervised pair and verified restart, idle profiles and stock routing."
    ],
    "R02": [
      "passed",
      "RC6 native installation, CARD, Ribbon and synthetic emergency LG, removal and restart verified."
    ],
    "C3-ROOT-1189": [
      "reused",
      "RC5 seven Preview observations. Identical 14 screensaver files and unchanged Preview code. No new timing claim."
    ],
    "R03": [
      "passed",
      "Same-boot Root wake, physical Home over Media Player and Back confirmed below. Reuse R02 emergency fallback to stock LG."
    ],
    "R05": [
      "passed",
      "Armed before confirmed mains cycle. Observed active Guardian and lease throughout the sampled window, then physical Home and Back. Prolonged input wait not observed, see limitations below."
    ],
    "R06": [
      "blocked",
      "No C1 available."
    ],
    "H01": [
      "deferred",
      "Root Setup, Chooser, LG interlock and recovery verified. No supported private generation 2 Root offer. Check signed Root update and rollback on the public channel.",
      "Maintainer release decision of 2027-01-02 recorded in the RC6 publication decision below and PR #1420."
    ],
    "H02": [
      "passed",
      "RC6 local Setup, three pinned packages, file and icon checks, missing Overlay repair and removal verified."
    ],
    "@c3": [
      "available",
      "Recovered connection after Wi-Fi reconnect. Stock LG restored and both profiles idle."
    ],
    "@build": [
      "available",
      "RC6 53263802230:1 at c7167eab pinned in 16b59f45, private signing 53266397894."
    ],
    "@feed": [
      "available",
      "Signed No-root upgrade applied. Private Root generation 2 staging unavailable."
    ],
    "@physical": [
      "available",
      "Maintainer used the physical remote on the C3 for the RC6 follow-up."
    ],
    "@ac": [
      "available",
      "Maintainer confirmed mains disconnection and power-on with the remote."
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

### RC4 device verification, 2027-01-01 UTC

- Handoff 16:46 UTC. RC4 53164312191:2, source 3f6ac889, pin e324fc41. Build finished at 16:44:57. Receipt verifies macos-15 child 53166970738, 3s queue. The original route could not verify its first identity read. Retried failed jobs only. Private signing 53168355343 completed 16:49:02 UTC. Publish and maintenance skipped. Download SHA-256 2f8c439a997fd15fed0b04779ead7057eb068ba078d615aa9113366067c3f1c2. Verified signature, live pin and four variants. All seven IPKs, Root infrastructure and Engine match the local preflight.
- Project OLED55C3RLA, 43.21.71, SDK 11.2.0, macOS ARM64, saved Root SSH and paired network remote. Both profiles idle, no conflicting apps or startup hooks, Home Chooser released. LG Home from Media Player at 296 ms, stable at 1539 ms. N01–N04 require the verified published baseline again because RC3 was removed and RC4 changes Home, Overlay and Helper. Preserve the old removal records. Only the normal installer may admit a fresh session.
- 16:56–16:58 UTC. The published Desktop installer stopped before installation at previous Root recovery. Both profiles idle and no apps. Current matching removal, final fence verified, private cleanup true, expanded inventory of ten. The prior cleaner supports up to nine. RC4 preflight with the verified clean payload passed. Keep the records intact. Use the documented standalone pair → enable-system-updates transition from tests/system_updates/release_transitions.py for N01. This does not establish a successful previous Desktop reinstall.
- 16:58–17:00 UTC. Verified published archive SHA-256 and exact pair against verify_baseline. Separate dev/install completed status 30 twice. Verified 191 Home and 96 Helper files. RC4 pair eligibility passed. Initial Helper stopped. Confirmed pairing and LG Yes with matched GRAPHIC frames, both running samples, PID, no Stop or watchdog. Initial harness timed out before sending Home because the old surface was already visible. Back restored Media Player. The published version's surface check then reached Home 1.30.0 at 789 ms, stable at 1796 ms.
- 17:01–17:06 UTC. Published pair accepted by frozen macOS ARM64 CLI 0.35.0. Enabled Supervisor 1.2.13. Verified all 678 CLI files, all 17 Homebrew checksums and 212 catalog reference entries. Matched offer SHA, build and archive on C3. Engine complete then preparing, downloading, backed-up, installing, verifying, complete 17:05:44. Verified exact 12 Overlay, 193 Home and 97 Helper files. Helper running, no Stop or watchdog. CARD retained layout and preferences without new pairing. Closed private offer. Network Home from Media Player reached CARD at 1049 ms, stable at 2359 ms.
- 17:06–17:10 UTC. Ribbon selection now succeeds with restricted app metadata. N02 network Home failed twice from Media Player, including after leaving settings. CARD replaced the starting app. In the second case Overlay appeared over a black CARD. Confirmed protected route record true. A single simulated Magic Home retained Media Player with Overlay at 930 ms. Focus moved between tiles and settings. Settings opened CARD. Back returned Overlay above CARD. A second single simulated press over the player reached Overlay at 850 ms and Back dismissed it to Media Player. Agent-run c3-triple-home.py passed at 656 ms. Helper stopped and network Home reached LG. Synthetic only.
- Start confirmed by two samples. N03 required LG as the underlying app, so directly launched Overlay above LG for the wake fixture. A first host readiness check stopped before Off due to an unpopulated client power cache. After refreshing it from live state, wake showed Home CARD with cpcover, then Overlay above a black Home CARD. Uptime advanced from 5277 to 5348 s. Right changed focus and Back removed the Overlay window, but a second visible Ribbon remained in CARD. The initial wake interval was not captured in the host result. Collect a complete layer trace to distinguish a restored Overlay from a fresh wake launch before rollback.
- 17:14–17:18 UTC. First single simulated Magic Home after wake reached Overlay over Media Player at 1190 ms. For an exact two-layer wake trace used Open LG once and launched Overlay. No OLED warning. Confirmed Active Standby and directed Wake-on-LAN, uptime 5492.62 → 5541.06 s. First observed cpcover alone, then Home CARD under cpcover, then Overlay on CARD. No second Overlay launch observed. This did not preserve the prior LG surface. Opening Software Updates from Ribbon settings brought Ribbon back over the modal and covered controls. Back cleared that layer and Recovery remained accessible. Forward-state review before rollback: migration, CARD, focus, settings, Back, simulated Stop/Start and wake observed. No verified Developer Mode target. Physical Magic evidence unavailable for the new build.
- 17:18–17:20 UTC N04. Confirmed previous system in Recovery. Saw rolling-back, verifying-rollback and rolled-back. Verified Home 1.30.0 (191 files), Helper 0.11.32 (96), Supervisor 1.2.13 and no Overlay. Helper running, original network Home from Media Player reached the published surface at 1027 ms and remained there at 2068 ms. N06 macOS CLI Restore returned LG at 262 ms and stable at 1327 ms. Root profile required for removal with Supervisor. Startup hook absent before the required restart.
- A02 Android APK passed its 678 embedded hashes. The local host still lacks an Android emulator and SDK system image to establish in-place upgrade of a saved profile. N05 requires a separate verified Developer Mode target. R06 requires C1. Neither target is available on the project C3.
- 17:23 UTC N06. Marker gone and uptime 5828.73 → 33.88 s. CLI continuation finished with no pending operations, no product apps or startup hooks, LG from Media Player 300 ms, stable at 1531 ms. R02 now needs a fresh Desktop native installation with the repaired isolated worker. RC3 never reached activation.
- 17:23–17:26 UTC. Desktop Root 0.35.0 standard native install passed including isolated worker registration, activated CARD. Overlay 0.35.0 transparent. Root Updater 0.6.23 and screensaver 0.0.8. No unfinished operations. Network Home from Media Player reached CARD at 831 ms and stable at 2037 ms.
- #1189. Clock only Preview focused. Used c3-preview-qa.py with a temporary host-only adaptation of the expected background to the actual sole Root CARD. Screensaver popup condition and all seven timing sequences unchanged. All registrations and dismissals observed and focus returned. Restored original setting. SSAP timings measure registration, not first paint.

| Attempt | Previous dismissal | Requested gap ms | Actual gap ms | OK to popup ms | Dismissal | To absent ms |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | — | — | — | 2544 | BACK | 301 |
| 2 | BACK | 250 | 284 | 1226 | OK | 127 |
| 3 | OK | 250 | 275 | 1450 | BACK | 164 |
| 4 | BACK | 1000 | 1009 | 1669 | OK | 135 |
| 5 | OK | 1000 | 1013 | 1582 | BACK | 133 |
| 6 | BACK | 6000 | 6014 | 1719 | OK | 157 |
| 7 | OK | 6000 | 6011 | 862 | BACK | 129 |

- Native Root Ribbon selected. Network Home from Media Player reached Overlay in 1082 ms, stable at 2279 ms over the unchanged player. Right moved focus, Back returned to the player. SAM default Home was the selected Root Overlay. Simulated Magic Home at 117 ms also showed the correct pair at 1.43 s. Physical input remains unobserved.
- 17:29–17:31 UTC R03. Active Standby and directed wake, uptime 477.62 → 526.27 s. First empty sample, then cpcover, then Root CARD underneath, then a single Root Overlay over a black CARD. Back closed the Overlay window but left a visually identical Ribbon on the black CARD instead of exposing normal Home. This matches the No-root symptom. First simulated Magic Home from Media Player after wake held the player with Overlay at 1.27 s (114 ms tap). No physical Magic observation. The network fallback to CARD is documented in [split routing](../../homebrew/SPLIT.md) and alone does not establish a hardware key regression.
- 17:32–17:34 UTC. R05 read-only initial cursor probe in c3-boot-qa.py returned TVCommandError before armed while native Home was active. No remotely controlled mains cycle available. No cold boot or first idle input evidence. R02 emergency from confirmed Media Player using the same timed Magic down/up events as the No-root check, with native target checks. 661 ms, stock LG at 2.56 s, default restored and override absent. Independent network Home from player reached LG at 260 ms, stable at 1266 ms. No physical input inferred. Normal Root removal reached restart-required.
- 17:35–17:37 UTC R02. Marker gone, uptime 830.54 → 32.37 s. Installer continuation completed, both profiles idle, no product apps or hooks. LG from Media Player at 278 ms, stable at 1289 ms.
- A01. Verified [build](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/53164312191/attempts/2) and [private signatures](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/53168355343). All nine downloads matched their GitHub digests. Checked each CLI and Desktop on both macOS architectures, Linux x64 and Windows x64, plus Android ARM64. Embedded payload hashes passed, 678 per package or 680 on Windows. Both ARM64 Mac binaries match the delivery receipt. Compared the actual reference against the bundled CLI and Root installer. A03 passed via the [Windows](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/53164312191/job/164640084274) and [Linux](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/53164312191/job/164640078838) host suites. [Android](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/53164312191/job/164640087329) ran on a clean emulator only.
- 17:37–17:39 UTC H02. Local catalog installation because RC4 has no public feed. Setup 1.0.10 counted 0/3 through 3/3 with Home and Overlay 1.31.0, Helper 0.12.0. C3 hides versions from Setup. The manual version comparison prompt remained available. Verified versions separately via SAM, visible Home and Helper, hidden Overlay and icon files within the 193/12/97 hashes. With Helper stopped, removed Overlay. Setup displayed 2/3 and distinguished matching versions from an old or unknown pair. Restored only the matching Overlay, same hashes, back to 3/3. Removed all four apps, terminal 31 each. No remaining apps or hooks, profiles idle. LG at 316 ms, stable at 1516 ms. No public catalog install claimed.
- 17:39–17:45 UTC H01. Verified Root Setup 1.0.8 from the local RC4 catalog passed admission with Home Chooser. Native interception off. Home and Overlay 0.35.0, screensaver 0.0.8, system updater 1.2.13. Selected Clean Your TV Home in Chooser. Network Home from Media Player reached Root CARD at 4842 ms, stable at 5860 ms. Recovery showed no previous update and disabled rollback. Read-only require_lg_home refused while CYTV was selected and while Chooser was still displayed after selecting LG. Network Home reached LG at 302 ms, stable at 1530 ms. Readback then confirmed inactive launcher and the interlock passed. No removal attempted before release.
- H01 update and rollback remain blocked. The signed generation 2 Root candidate has no supported local offer. [Bootstrap](../../system-updater/bootstrap.py) restricts qa-stage and qa_window to No-root. [Direct Root acceptance](../../scripts/tv-dev.py) requires system-update-root.json, absent from this signed delivery. No substitution of public or modified metadata.
- 17:45–17:48 UTC H01 recovery. Supported removal and restart. Marker gone, uptime 701.24 → 33.80 s. Installer continuation completed. Removed remaining test Setup tile, terminal 31. Both profiles idle, no product apps or startup hooks, LG from Media Player at 283 ms, stable at 1515 ms. C3 released at 17:48 UTC.

#### RC4 package SHA-256

| Download | SHA-256 |
| --- | --- |
| cytv-android-arm64 | `8459b6c95be4b9c017cd3bf1ca47efbf0b35ae6ab13db8749f4f677254ee6ec6` |
| cytv-linux-x64 | `0b8f154a86eab5cf1c92d5cca28ce71e1563fb8014dfefa7f1e9cb4b1671cdae` |
| cytv-linux-x64-desktop | `761c611f7b8a5a2d7771977817a067f335edf6fa24326e53f7f3862c9b4baa3e` |
| cytv-macos-arm64 | `b8d5639f5eb3c957f8681954a4844bf886a35c2dc74b0abd8792727821cba12d` |
| cytv-macos-arm64-desktop | `9343046486e3c8fc6cac7604a1d546bbdc71fa0f7b4d328cd56b65ac10b6a55b` |
| cytv-macos-x64 | `e4fd66eb6ee0689a95a7de71f0a0731277b0a10c565f68bc431b7f00d66cd5ea` |
| cytv-macos-x64-desktop | `28fcc13278f447412d817985d01ef6836d93a14106fa0e7774c235f93585ccf8` |
| cytv-windows-x64 | `b603267d55be4a2330e9150e9eebab24bd05c5bfc92fbba874568aad6accabed` |
| cytv-windows-x64-desktop | `5ba7f136152c652d11b638fc0e74fa1233cdc8d80f3998ab8062a121f8806272` |

### RC4 exit reconciliation

[Original 26 cases](#original-case-plan-and-current-status) and [RC4 observations](#rc4-device-verification-2027-01-01-utc) for 53164312191:2. 16 observed passes, 2 reused (P07 and P10), 3 failures (N02, N03, R03), 5 blocked (A02 Android upgrade, N05 Developer Mode, R05 mains and observer, R06 C1, H01 private Root update and rollback), 0 approved deferrals, 0 independent untested. The device was controlled by the paired network remote and timed synthetic Magic key events. The physical remote model is unknown. Physical Home and Back remain unverified on RC4. The RC3 owner observation was not transferred.

The graph reopens A02 and H01 because the original dependencies do not separately model the emulator and the Root-only offer. Both remain required, as do the failures and the blocked device checks when their dependencies become available. The inventory is complete for unattended testing. Final acceptance and publication remain blocked.

### Ribbon follow-up after RC4, 2027-01-01 UTC

- 17:50–17:57 UTC, focused build 45e56f1d. Same project C3, firmware 43.21.71, SDK 11.2.0, macOS ARM64 source installer 0.35.0, network remote and timed synthetic Home. A temporary service-free No-root Web UI from RC4 showed a black GRAPHIC background during advancing 3840-wide video. Removed both temporary apps. A black GRAPHIC capture alone cannot establish failure of the hardware video plane. The local theme row on full CARD is expected. Check layer ownership, video time and input instead.
- Reproduced N02 against extracted RC4 in Chrome with a delayed update dialog. Reproduced a separate repeat presentation from late inventory and visibility callbacks in a CARD test. No evidence that this race caused every RC4 observation. Fixed settings ownership through the asynchronous handoff in both editions and retained the local CARD after focus returns until an explicit relaunch or theme change. Split CARD, both packaged Chrome pairs, two Back tests and ten Root package tests passed. Clean build verified 678 files. Staged missing trusted JS in the local host harness before installation.
- N02, 17:57–18:02 UTC. Fresh No-root Home and Overlay 1.31.0, Helper 0.12.0. Verified both changed scripts on the C3. Paired, selected Ribbon, entered Settings from Overlay. Without Supervisor, the ordinary action returned to Settings. Platform approval prevented enabling the persistent Supervisor. In the running CARD simulated a 1.5 s delay at the UI boundary and displayed the built-in external update dialog. No Overlay during the delay or dialog. Back returned focus to the update entry. Overlay returned only after exiting Settings. No live Supervisor transaction or actual update tested.
- N03. LG Home plus Overlay, Active Standby, directed Wake-on-LAN, uptime 905.75 → 954.31 s. Cover then Home CARD and a single Overlay. The wake policy still selects CARD. Back released Overlay, CARD had focus, delegation off and one selected item. Video 3840 wide advanced from 38.90 to 40.97 s. Right changed selection. From Media Player, 113 ms simulated Magic Home showed Overlay over the same player at 1.23 s. Back returned to player alone.
- Separate cleanup finding. After Restore on No-root with retained Root history, the shared worker stopped at requested with cleanup-check-failed. Its Root-only contract refuses an installed No-root Overlay. Verified matching operation, Helper stopped, LG routing released, Overlay inactive and all 12 installed files matching. Used the No-root package removal function for that Overlay only and confirmed the terminal and absence. Kept all recovery records and continued the same installer operation.
- 18:07–18:09 UTC. Installer requested restart. Temporary marker gone, uptime 1251.37 → 32.02 s, final cleanup verified, no apps or hooks and idle profiles. Network Home reached LG from player at 271 ms, stable at 1277 ms. The cleanup interlock finding is independent of the Ribbon changes and remains unresolved in the product.
- Additional checks passed with the local preview server for Root settings, No-root renewal UI and badges in both editions. Four split routing, CARD and Overlay tests passed, including large catalog paging.
- 18:09–18:15 UTC R03. Fresh native Root 0.35.0 with Overlay 0.35.0, Root Updater 0.6.23 and screensaver 0.0.8. Verified both changed scripts and active native Overlay selection. Actual Root update dialog accessible without Ribbon covering controls. Offer lookup returned fetch.js offer exit 1. No update submitted. Back restored the update button, closing Settings restored Overlay. Before standby a 115 ms simulated Magic Home retained Media Player with Overlay at 1.25 s.
- Active Standby and directed wake, uptime 320.64 → 369.42 s. Cover then Root CARD then one Overlay, playing 3840-wide video. Back restored focus and cleared delegation. One CARD row, moving selection with Right, playback advanced from 35.07 to 37.20 s. First simulated Magic Home from player after wake took 117 ms, Overlay visible at 1.33 s, Back restored Media Player alone.
- These are preliminary checks. No change to the selected RC4 bytes, acceptance or original ledger statuses. Hardware remote, direct visual confirmation of the video plane and live No-root Supervisor offer remain unverified. A new complete build and affected final acceptance are required before publication.
- 18:15–18:17 UTC. Native removal, restart marker gone and uptime 492.92 → 33.31 s. Final cleanup verified. No product apps or startup hooks, both profiles idle. Network Home from Media Player reached LG at 267 ms, stable at 1529 ms. C3 released.
- Preliminary input IPK SHA-256 before Desktop personalization. No-root Home `17a0ef07bd26d2b58f086978d0637b7f9915d06b1971b4409182dd5b73ccc221`, native Root Home `482ffa9bffe07903516d2036004c130ccb1846065a4a380c28b989b2085bf0d3`.

### Desktop recovery and removal follow-up, 2027-01-01 UTC

- 18:21 UTC. The preceding run lacks a successful Desktop Root recovery entry without the unsupported generation 1 offer, and automatic removal of the No-root Overlay after a verified Root handoff. Rebuild the changed Desktop payload and exercise those paths on the same project C3. Reuse the earlier Ribbon evidence. No repeat of standby or change to RC4 acceptance.
- 18:22–18:25 UTC. Project OLED55C3RLA, 43.21.71, SDK 11.2.0, macOS ARM64 source installer 0.35.0. Verified all 678 payload hashes. Inspected packaged HTML for native, Chooser and C1 Root in HD and FHD. All six use recovery only. Both catalog Root packages retain generation 2. Initial network Home from Media Player reached LG at 283 ms, stable at 1514 ms.
- Native Root Home and Overlay 0.35.0, Root Updater 0.6.23, screensaver 0.0.8. The installer no longer advertised a compatible feed. Opened Settings through the running CARD, navigated via the network remote and verified focus before confirmation. Software updates → Recovery showed no saved update, Refresh status and Back, without the prior fetch error or an install offer. Back restored the original focused entry. No transaction, rollback, firmware change or physical input. The device test covers native Desktop Root only.
- 18:25–18:28 UTC. Removed native Root with the installer. Software restart marker gone, uptime 618.58 → 35.70 s. Final cleanup verified with both profiles idle, no product apps or startup hooks, retained removal history. Network Home from Media Player reached LG at 275 ms, stable at 1516 ms.
- Focused input IPK SHA-256 before personalization, native Root Home `d15fe7effa016b2868c244c778b2d8cc41356dc6ef9b0cc3c94bc15fec069c86`, No-root Overlay `f179777c04881fc74a4885c479d7425584f8ad05140b88714268aa6656b331e4`.
- 18:28–18:31 UTC. Installed No-root Home and Overlay 1.31.0 and Helper 0.12.0 over retained, verified-clean native Root history using Root SSH. Paired with the network remote, checking both prompts. Selected Ribbon from the running CARD and verified the separate Overlay layer. Back, Media Player, then installer Restore succeeded with no pending work. All three packages were still installed.
- Repeated the previously failing uninstall. The installer validated the successor and matching package, recorded a terminal removal of the Overlay and reached restart-required without manual package removal. Only Home and Helper remained. Readback confirmed the original operation and intent, retained lease evidence, inactive Chooser and stock LG Home.
- Focused local regression checks across ten Python suites, 320 passed and eight skipped (Linux, Node 0.12.2 and privileged fixtures). Counted the latest run of each suite once. Root update dialog and settings badge tests passed. Coverage includes refusal after a changed target, unknown removal terminal, package mismatch and a reappearing panel.
- 18:31–18:33 UTC. Required software restart confirmed by marker disappearance and uptime 310.52 → 34.92 s. Resumed through the same No-root installer command. Final cleanup verified, no product apps or startup hooks and both profiles idle. Network Home from Media Player reached LG at 294 ms, stable at 1533 ms. C3 released on LG Home. No owner actions. Both follow-up findings passed on the focused build (product changes through 0ff6dcf2). Recheck the affected paths on final candidate bytes.

### RC5 preflight on 2027-01-01 UTC

- 18:34:59 UTC handoff. [#1408](https://github.com/Razdva122/clean-your-tv-lg-webos/pull/1408), reviewed head 73e1904f. The RC4 exit reconciliation and all observations above remain historical evidence. No independent RC4 case outstanding. N02, N03 and R03 need affected final checks after the preliminary fixes. Physical input, Android upgrade, Developer Mode, mains, C1 and private Root staging gaps remain open.
- 18:35–18:38 UTC. The first ledger check correctly rejected stale RC4 inputs. Local catalog and reference builds encountered npm DNS restrictions and succeeded with dependency access. Both Setup validators passed. Reviewed 17 catalog hashes. Only Home and Root Setup IPKs and their two manifests changed. Matched the Desktop payload, independent schema 2 reference and both catalogs. Pair migration, triple update and state restoration passed in HD and FHD.
- The authenticated v1.40.0 ZIP matched the original SHA-256. verify_baseline matched the original Home and Helper with the unchanged candidate Helper archive 3b6261dbe76a7d870371d998af5c4e85a15ca5b6f1c501c74088664a47882cf3. Reuse P07–P09 and P10. Signed Engine 2.0.4 transition to both Engine archives passed with the original digests. Signed fixture workspace and protected README policy 76f1fc28 passed at c4003916. Four local README tests passed.
- release-inputs.py rejected reuse of 53164312191:2 because the following guarded files changed. No acceptance or publication.
  cytv/no_root_cleanup.py, cytv/operations.py, cytv/root_policy.py, homebrew/catalog-candidate.json, launcher/renewal-panel.js, root-edition/build.py, root-edition/ribbon/check-split.cjs, root-edition/ribbon/split-card.js, root-edition/ribbon/split-card.test.cjs, root-edition/tests/test_update_device.py, root-edition/ui/root-settings.js, root-edition/updater/device.py, tests/cytv/test_no_root_fence_removal.py, tests/cytv/test_root_policy.py
- 18:38 UTC. The pre-merge gate at d4b23cb5 passed. 26 selected, 6 preliminary passes, 4 reused, 16 blocked on final artifacts or hardware, no deferrals or independent untested cases. RC5 acceptance remains open.
- 18:48–18:49 UTC. [PR checks](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/53181340596) finished with 14 passes and 4 conditional skips across #1408. Merge 96285a57 matches the tested tree. Collected the inventory against origin/main. The reviewed catalog pins and release notes at ec4db987 match the preflight tree at c4003916 exactly.

### RC5 build and recovery, 2027-01-01 UTC

- 18:51:40–19:11:23 UTC, [attempt 1](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/53183480919/attempts/1), 19m43s. No hosted runner acquired [macOS HEIC](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/53183480919/job/164692562212). GitHub reported macOS ARM64 capacity constraints. Zero test steps ran in this job. Both OS summaries rejected the abandoned HEIC dependency and full-release failed.
- 22:51:23 UTC handoff. Retried only the unassigned job and its dependents. [Attempt 2](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/53183480919/attempts/2), 22:52:04–22:58:24 UTC, 6m20s, successful. Local WebKit and Chromium phone HEIC decoding, crop, JPEG upload and worker lifecycle passed at 22:53 UTC. The [hosted job](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/53183480919/job/164783352460) passed in 44 seconds. Both summaries and full-release passed with the original requirements. No product, test or workflow change. Retained the original platform artifacts.
- Selected 53183480919 attempt 2, source 9ba3a12b. No device access in this session. Final artifact acceptance and all unresolved hardware and environment observations remain outstanding.

### RC5 offline audit, 2027-01-01 UTC

- 22:59:59–23:01:24 UTC. [Private signing](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/53213040070) succeeded with publication and maintenance skipped. 23:05:44 UTC. The standard pair-candidate-qa.py dry run verified the signed catalog, provenance and all four generation 2 variants against pin ecbe05f6. Signed artifact SHA-256 `29a77050cbe296a4e6a017e4cffea4b793cd39e87f65023786b65d4e2c6dc78b`. All seven IPKs, Root infrastructure and Engine match the reference and ARM64 receipt.
- 22:52–23:31 UTC, in parallel. A01 passed. Download digests matched GitHub. All nine applications passed package checks with 678 embedded files each, 680 on Windows. The receipt belongs to the original platform build on attempt 1, retained through the validation-only retry. Both ARM64 Mac hashes and 212 catalog reference entries matched it. Verified 17 pinned Homebrew entries and compared the reference against the ARM64 CLI and Root Setup. At 23:11 UTC PyInstaller could not allocate a semaphore inside the sandbox. The same packaged CLI printed localized help in an isolated home directory outside it.
- A03 passed via the [Windows](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/53183480919/job/164692456895) and [Linux](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/53183480919/job/164692456985) installer host suites. The [Android bridge](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/53183480919/job/164693924106) passed on a clean API 35 emulator. This clean run left A02 open until the separate upgrade check below.
- [Original 26 cases](#original-case-plan-and-current-status). Eight passes, four reused, fourteen blocked by environment or device access, zero deferrals. The graph flags P07–P09 as unresolved while C3 access is unavailable, even though the recorded mixed-pair evidence matches the unchanged Helper. At this point A02 also reopened because emulator availability was outside its dependencies. The release freeze remains in place. No TV access, signed delivery, physical input, live rollback or final acceptance in this session. Earlier focused observations do not close N02, N03 or R03 on RC5.

| RC5 package | SHA-256 |
| --- | --- |
| cytv-android-arm64 | `ed610812d9e1169a2e3ca73b42bb821985caf7cd1954b92062b8af86859bc9d2` |
| cytv-linux-x64 | `2a5970fc31b25da510ed714372bbb649247341feb0813e7a37423e0e736ab37d` |
| cytv-linux-x64-desktop | `6c67aebfc0cbb3df3c6d0a12c43a7436a8b7ea6a32442ba1f1ffde7ccff5497e` |
| cytv-macos-arm64 | `7dbf5f3424d7c55afc787765ca66f1b5bbd8a651767ca18b227599a2d84ba126` |
| cytv-macos-arm64-desktop | `cf4c5e0ed4efcbf8935204943ffd1c18be02e188391adef80cb9bfb8e84d14fe` |
| cytv-macos-x64 | `bf557449db2360484f1e0c892b0b7f2b3beadbd7353157ee62b1ebc60f6e6bef` |
| cytv-macos-x64-desktop | `22c2abdc925503dab01854f9d57856afb3d5e074584a72ac7dc298deee6b67f6` |
| cytv-windows-x64 | `a4983813cc87190b20ab018ff441b7c83a08fad9d917e61b157f0f1862060045` |
| cytv-windows-x64-desktop | `58df5d2a26d0b1c58adf998f91221e8fdbdef3e93ab9abd6ee87799e8ce4297d` |

### RC5 Android upgrade, 2027-01-02 UTC

- 02:21:54–02:24:20 UTC. A02 follow-up. Located a previously provisioned project SDK outside the default locations. Used Android Emulator 37.2.13 and two empty Google APIs API 35 ARM64 userdebug AVDs, image revision 9, Android 15 AE3A.240806.043/12960925. Used isolated ADB, synthetic data and the existing [original-signer procedure](../../android/STABLE-READINESS.md#original-signer-upgrade-and-process-death-fixture). No new build.
- Verified package com.cleanyourtv.android with aapt and apksigner. Both APKs matched the pinned certificate SHA-256 `5434c3eb169a59a1a5ae1f60c443b927601d0c508fd4f41919b0dd2947d14f94`. [Published v1.40.0](https://github.com/Razdva122/clean-your-tv-lg-webos/releases/tag/v1.40.0), 0.31.0 code 70, matched SHA256SUMS and the build record, `f177754ae0c138708250bcac97271ca0d6503f870af5c3c844b1168be39c56da`. [RC5 53183480919:2](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/53183480919/attempts/2), 0.32.0 code 71, `ed610812d9e1169a2e3ca73b42bb821985caf7cd1954b92062b8af86859bc9d2`. Same run's retained instrumentation APK `6748afc7c2bf0403753b9eb363f4996c32c4ebe3c6a9a6a2610d528978925e8b` from digest-verified artifact 18418918116.
- 02:24:20–02:24:31 UTC. Fresh RC5 passed android/tests/native.py for both editions, replay and prompt handling, loopback Python bridge and private extraction recovery.
- 02:24:45–02:25:17 UTC. On the second empty emulator installed code 70, ran --upgrade seed, force-stopped the app, then updated in place with adb install -r. Read back code 71. The --upgrade verify marker confirmed a non-debuggable target, retained synthetic profile identity, dummy key, private preference and pending operation. No automatic replay. A second install was refused without overwriting the receipt. The full native suite passed again. Both emulators stopped.
- A02 passed for this exact transition. Nine passes, four reused, thirteen blocked, no deferrals. P07–P09 still require reconciliation when C3 access resumes. No physical device, real user profile, TV operation, delivery or final acceptance.

### RC5 C3 session on 2027-01-02 UTC

- Handoff 05:03:45. [Build 53183480919:2](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/53183480919/attempts/2) at 9ba3a12b, [private signing](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/53213040070). Project OLED55C3RLA, 43.21.71, SDK 11.2.0. macOS arm64 CLI 0.35.0 over Root SSH. Paired network remote and synthetic Magic events only. Physical remote unknown. RC4 cannot verify the changed window handling or final signed transactions. Existing Android, host and mixed Helper evidence retained.
- 05:04–05:12 N01. Matched saved identity after initial discovery miss. Both profiles idle, no apps or hooks. LG Home from Media Player at 267 ms, stable at 1270 ms. Installed verified v1.40.0 Home 1.30.0 and Helper 0.11.32, 191 and 96 hashes. Confirmed pairing. Legacy popup above LG explained a CARD expectation mismatch. Enabled Supervisor 1.2.13. Staged signed No-root offer, used Settings. Engine handoff complete at 05:10:22. Backup, migration and verification complete at 05:11:15. Home and Overlay 1.31.0, Helper 0.12.0, 193/12/97 hashes. Classic retained. Helper running without re-pairing. Closed staging window. Network Home from player reached CARD in 1289 ms and stayed at 2531 ms.
- 05:13–05:16 N02. Selected Ribbon in the installed theme manager. Network Home timed out against the player-preservation expectation. Overlay appeared above CYTV CARD instead. Synthetic Magic Home (112 ms) kept the player under Overlay at 1.20 s. Left focused settings. Settings and update center stayed on CARD alone. Back restored update center button focus. Leaving settings restored Overlay. Synthetic triple Home in 660 ms stopped Helper, independent network Home returned LG. Start confirmed twice. No physical input inferred.
- 05:16–05:22 N03. Started with LG plus visible Overlay. Active Standby, directed Wake-on-LAN, session disconnected. Reconnected and saw cpcover before CARD and one Overlay. Uptime 773.78 → 40.50 s. Back removed Overlay, CARD had focus, delegation off and one selection. 3840-wide video time advanced 13.23 → 15.33 s, Right moved selection. GRAPHIC alone cannot confirm video output. Synthetic Home (112 ms) kept player under Overlay at 1.17 s. Back restored player. Direct LG launch then returned to CARD with a false missing-compatible-Overlay warning. Read-only CARD inspection confirmed SplitAvailability.available() false even though all 12 Overlay files and version matched, Helper was running and the Overlay had just worked.
- Repeated only to obtain a same-boot observation. Used Open LG Home once and launched Overlay. Active Standby and directed wake again caused a new boot (183.59 → 39.82 s), cpcover then CARD then one Overlay, availability true this time. Back returned focus to CARD. Neither run established same-boot preservation of LG. No AC cycle. No eligible Developer Mode fixture, no physical remote path. All independent No-root forward checks attempted before rollback.
- 05:22–05:27 N04 failed. After the private window closed the center could not check update information. Recovery remained accessible. Confirmed previous system in UI. At 05:23:18 transaction entered recovery-required with Unresolved Helper startup input receipt. All three original installations reported success. rollbackAttempted false, no component rollback intents or terminals. Supervisor 1.2.13 and RC5 triple still installed. Helper running. The owned startup-input.state had mode 0777 and one link. [Snapshot](../../system-updater/device.py) requires 0600 and one link before suspension. No unknown installer result observed.
- Recovery action only. From player, synthetic triple Home (655 ms) stopped Helper, returned LG and regenerated the receipt as none, 0600 with one link. No direct file edits. Refreshed status. Platform review refused another confirmation while in recovery-required. Cancelled the dialog without sending a second rollback. Network Home from player reached LG at 271 ms, stable at 1525 ms. Retain the transaction, backups and profile. No removal or edition switch until resolved.
- 05:28 UTC exit reconciliation against the [original plan](#original-case-plan-and-current-status). 26 selected, 10 passed, 4 reused, 2 failed, 10 blocked, 0 deferred, 0 independent untested. N03 lacks same-boot evidence, N05 lacks Developer Mode. N04 blocks N06, native Root R02 and its Preview, R03 and R05, plus both Setup installs. No compatible C1, physical input or mains control. H01 also lacks supported private staging. The static dependency graph reopens N03, N06, R02, H01 and H02 because device availability alone cannot express the reboot and pending recovery. Revisit these when dependencies clear. No acceptance. RC5 evidence applies to 9ba3a12b only.
- 05:28:14 UTC. [#1407](https://github.com/Razdva122/clean-your-tv-lg-webos/pull/1407) merged at b0aab4ac after the inventory. Its 0775 request hint optimization does not correct the observed 0777 receipt. Helper changed after RC5, invalidating the build pin for the current branch. Recheck mixed-pair compatibility and affected package hashes before a new candidate. Retain the freeze and historical RC5 evidence.

### RC5 C3 recovery and continuation on 2027-01-02 UTC

- 05:47:23 UTC handoff. Same device, platform, versions and input paths as above. Explicit retry authorized. Matched saved identity and confirmed successful install terminals, no rollback intents or terminals, rollbackAttempted false, Stop present, receipt none with mode 0600 and one link, idle profiles. Confirmed the focused stock recovery action once. Observed rolling-back, verifying-rollback and rolled-back at 05:48:53. Verified original Home 1.30.0 (191 hashes), Helper 0.11.32 (96), Supervisor 1.2.13 and no Overlay. Stop persisted in two samples. LG from Media Player at 270 ms, stable at 1293 ms. Explicit Start restored published popup above LG from player. Recovery succeeded. Retain the original refusal as an N04 finding.
- 05:49–05:53 N06. RC5 Restore via No-root returned LG at 318 ms and stable at 1515 ms. Supervisor required Root profile to complete removal. Root uninstall disabled its startup hook and required restart. Stock default and inactive Chooser verified. Software restart marker gone, uptime 1895.73 → 31.95 s. Root continuation closed both operations. No product apps or hooks. LG from Media Player at 284 ms, stable at 1297 ms.
- 05:53–05:59 R02 and C3-ROOT-1189. Installed native Root via the pinned CLI. Home and Overlay 0.35.0, Updater 0.6.23, screensaver 0.0.8. Network Home from player reached CARD at 844 ms and stable at 2044 ms. Opened the focused Settings button via the installed page after animation changed the frame hash. Clock only Preview via the RC4 CARD-aware host probe, same seven sequences and screensaver condition. All windows registered and dismissed, Preview focus returned, Soft glow restored. SSAP registration times, no first paint claim.

| Attempt | Gap requested ms | Gap observed ms | Registration ms | Dismiss | Absent ms |
|---|---|---|---|---|---|
| 1 | – | – | 2725 | BACK | 268 |
| 2 | 250 | 261 | 1329 | OK | 157 |
| 3 | 250 | 311 | 1311 | BACK | 166 |
| 4 | 1000 | 1014 | 1651 | OK | 136 |
| 5 | 1000 | 1013 | 1616 | BACK | 148 |
| 6 | 6000 | 6013 | 947 | OK | 137 |
| 7 | 6000 | 6026 | 735 | BACK | 158 |

- 05:59–06:00 R02. Ribbon selected. Network Home from player showed Root Overlay at 1081 ms, stable at 2284 ms, player underneath. Entered settings from the gear. Desktop only offered Recovery. No previous update, no Overlay covering the modal. Back restored Recovery focus, exiting settings restored Overlay. Synthetic single Magic Home (116 ms) preserved player under Overlay at 1.34 s. Right changed selection.
- 06:00–06:05 R03 failed. Active Standby with Overlay above Media Player. Connection dropped. Directed wake, then another directed wake while the matched endpoint remained unavailable. New boot (526.06 → 48.27 s). Observed cpcover over Root CARD then one Overlay above CARD. Back removed Overlay. CARD inspection refused, then stock LG appeared. Read-only status showed Home off, Guardian inactive. Matched profile-trial restored, intent disabled, emergency-recovery supervisor_error at uptime 53.10 s. No underlying exception established. Stock Home from player at 306 ms, stable at 1535 ms. No same-boot or physical input claim.
- Reopened installed Root tile. Back and Right gave focused CARD, one selection, delegation off and 3840-wide video time advancing 25.47 → 27.57 s. Re-enabled Change Home in Settings. Confirmed override and SAM Overlay target. Synthetic Magic Home (114 ms) retained player under Overlay at 2.17 s. Back returned to player. R05 read-only c3-boot-qa cursor failed with TVCommandError before arming. No controllable mains cycle. No further independent native Root case requires interception after the emergency check.
- 06:05–06:07 R02. Synthetic triple Magic Home in 664 ms, LG from player at 2.60 s, default restored and override absent. Independent network Home from player at 299 ms, stable at 1535 ms. Removed through the signed CLI. Apps and startup hooks absent before restart.
- 06:07–06:10. R02 restart marker gone, uptime 328.62 → 32.75 s. Installer continuation completed, both profiles idle, no apps or hooks. LG at 319 ms, stable at 1568 ms. Scope review against 3f6ac889 and 9ba3a12b. Homebrew Setup, Helper and Overlay identical for No-root, Home and Root installer changed. Do not repeat independent pairing or broad theme checks. H02 needs the new Home together with the existing components and its missing Overlay state. R02 preview timings were repeated without documenting a distinct change to the preview first. For future candidates separate this from update focus testing. The signed N04 rollback removed Overlay before N06 so did not exercise #1408 Desktop post-Root handoff removal. That path requires a Desktop install with retained verified Root history. H01 needs changed Root installer admission, Chooser and recovery controls.
- 06:08–06:11 H02. Local pinned catalog, No-root Setup 1.0.10. Count advanced 0/3 through 3/3 in Home, Overlay, Helper order. Versions hidden in Setup, manual comparison offered. SAM versions 1.31.0, 1.31.0, 0.12.0. Verified all 193/12/97 hashes including icons. Home and Helper visible, Overlay hidden. With Helper stopped, removed Overlay and observed 2/3 with a warning to compare versions. Repaired only Overlay, 3/3 and hashes confirmed. Removed all four test apps (31 each), profiles idle, no hooks, LG from player 267 ms, stable at 1278 ms. No public catalog delivery claimed.
- 06:11–06:14 N06 handoff. Signed Desktop RC5 installed No-root 1.31.0 Home and Overlay with Helper 0.12.0 after verified Root cleanup. Helper stopped in two samples, LG active. No need to re-pair. Uninstalled via same No-root profile over Root SSH. Retained lease and matching operation and removal intent, Overlay terminal receipt and only Home and Helper remaining before required restart. No manual removal.
- 06:14–06:16 N06 continuation. Restart marker gone, uptime 450.42 → 31.69 s. No-root uninstall completed from the same signed CLI. Both profiles idle, no packages or startup hooks. LG Home at 277 ms, stable at 1516 ms.
- 06:16–06:24 H01. Local RC5 Root Setup 1.0.8 passed all admission checks. Installed Root Home and Overlay 0.35.0, screensaver 0.0.8, Supervisor 1.2.13. Native interception off. Selected CYTV Home in Chooser. Read-only removal interlock refused active launcher. Network Home from player reached CARD in 4849 ms, stable at 6043 ms. Selected Ribbon and confirmed the requested Overlay in Chooser. Network Home from player reached Overlay at 299 ms and stable at 1521 ms, player underneath. Update center stayed clear of Ribbon. Could not check update information. Recovery showed no saved update and rollback disabled. Back returned focus to update center entry. No supported signed Root generation 2 private offer (No-root staging only, no system-update-root.json in the signed delivery). No public metadata substitution. Chose LG, confirmed stock from player at 1043 ms, stable at 2271 ms, interlock inactive before removal.
- 06:25–06:28 H01 recovery. Supported removal and software restart. Marker gone, uptime 705.95 → 32.93 s. CLI continuation closed the operation. LG from Media Player at 306 ms, stable at 1533 ms. Removed test installer tile (31). Verified LG, inactive Chooser, idle profiles, no remaining product apps or startup hooks.

#### RC5 exit reconciliation at 06:28 UTC

[Original 26 cases](#original-case-plan-and-current-status). 14 observed passes, 4 reused, 3 failed (N02, N04 and R03), 5 blocked (N03 same-boot wake, N05 Developer Mode, R05 mains and cursor, R06 C1, H01 private Root offer). Zero approved deferrals or independent untested cases. N04 recovery did not erase the first refusal. No physical input evidence. These results belong to RC5. The graph reopens N03 and H01 because it cannot distinguish same-boot wake from device access or a No-root offer from a Root offer. The current Helper differs, so the release input check must stay closed.

For the next pass compare affected package hashes and device preconditions before installation. Revisit the false Overlay warning, startup receipt refusal, native supervisor exit and still missing evidence. For #1407 review Helper compatibility and its affected state channels. Reuse matching evidence without scheduling unrelated Preview, emulator, catalog or full edition runs merely for a new RC number. Changed packages require an explicit dependency decision. No final acceptance or publication.

### RC6 preparation on 2027-01-02 UTC

- Handoff 06:30:53. Retain the RC5 failure inventory. R03 at 53.1 s showed a supervisor error after disablement with no underlying reason in the status export. Need one focused reproduction on the same native package, with startup, Guardian and emergency evidence before removal. No Preview, catalog installation or broad acceptance rerun.
- 06:31–06:35 UTC. Integrated #1412, #1411 and #1413. #1414 conflicted with #1412 and moved the retention hook used by pilot.patch. Kept both sets of regressions and restored the hook location. 21 local checks passed.
- 06:34–06:43 UTC. Project OLED55C3RLA, 43.21.71, SDK 11.2.0. Same signed RC5 macOS arm64 CLI. Before sleep, fresh native installation disabled itself. Last input and Guardian observations at uptime 614.62 and 614.63 s. Guardian logged unreadable-lease, then input reported phase-inactive at 614.72 and supervisor_error at 614.79. No evidence that this requires standby. Read-only samples succeeded 426 times while disabled and 421 after Settings reactivation. Valid baseline cursor with system Python, no AC cycle. Synthetic emergency restored LG in 2.78 s. This narrows the failure, without proving which read raced.
- Offline regressions. Replacing the input pulse after every open caused StateFileReplaced. Read the already-open bounded pulse like the independent heartbeat and retain identity, mode and expiry checks. Saved Ribbon used to start overlapping probes, and a dropped reply had no retry. Coalesce only background checks and issue one fresh challenge after a lost reply. Explicit absence or mismatch stays terminal. Retained owned startup input used to skip the write needed after mode widening. Republish through the normal Helper writer only on confirmed matching live input. Keep updater validation unchanged.
- 06:43–06:46 UTC. RC5 uninstall and restart (988.55 → 33.74 s). Both profiles idle. No apps or hooks. LG Home at 282 ms and stable at 1523 ms. #1414 merged after green CI. Prepared bfe5aed4 and verified identical source tree at d753c2e2. Reviewed eight changed catalog entries. P08/P09 mixed pair must be rechecked because Helper changed in #1407, #1412, #1413 and #1415. Original v1.40.0 archive and both members remain pinned. Use original approved pair as starting state, not as evidence for the new Helper. Compare candidate archive 8026f08cddb128a6ccec297587f4573c816e306bb6a25a3e12641bcbb9289cc5 before recording acceptance.
- 06:47–06:52 UTC. P07–P09 macOS arm64, matched C3 and idle profiles, verified published v1.40.0 ZIP and both IPKs. Network remote paired via Helper and the LG prompt. Home 1.30.0 remained installed. Stopped Helper 0.11.32 → 0.12.0, status 30 in 882 ms. 191 Home, 96 original and 97 candidate static files matched. Explicit Start without re-pairing, two running samples. Network Home from player to published surface at 1330 ms and stable at 2539 ms with the original 0563dcc8 observer. Synthetic triple Magic Home in 663 ms stopped Helper. LG from player at 270 ms, stable at 1520 ms. Restored Helper 0.11.32, status 30 in 1002 ms. Verified original files, Start, published Home at 1310 ms and stable at 2568 ms. Stopped through installer. Retain the published pair for signed upgrade. No signed rollback or physical input inferred.
- 06:51–06:54 UTC. P01 authenticated stable Engine 2.0.4, both new archive hashes identical to initial preflight. P02–P03 reviewed 17 files, both Setup validators and 678 Desktop entries against the independent reference. P04 and verify_baseline passed at 75e180dd. P05 initially pointed to the embedded Root cache, which has no OTA manifests. The independent catalog passed both resolutions for migration and triple update with state restoration. P06 README policy 76f1fc28 and four tests passed. Reuse unchanged keyfilter shutdown and P10 staging tests.
- 06:55 UTC. Regenerated the independent catalog at 302694cb because its manifests embed updated notes. Reference parity and all four offline state checks passed. No device reinstallation for notes or CI. The matching published baseline is stopped on the project C3.
- [Exit reconciliation](#original-case-plan-and-current-status) before batch integration. All 26 preserved. Nine preliminary passes, P10 reused, 16 blocked by unavailable final RC6 build, signatures or downstream dependencies. Zero current preliminary failures, deferrals or independent untested cases. Keep RC5 N02, N04 and R03 failures open for verification, including the network versus simulated Home distinction. This preflight does not close them. Recheck the post-boot warning and receipt on the signed upgrade before rollback, and observe native lease and recovery on the changed Root package. Compare unaffected inputs before repeating other cases. No final acceptance.

### RC6 selection on 2027-01-02 UTC

- 07:01–07:04. #1415 merged as 8d52e728 after CI. #1416 merged as c7167eab with 33 PRs and 14 distinct issues. Verified merged scope against GitHub and protected README policy 76f1fc28. Signed workspace fixture and all preliminary gates passed at c7167eab. Comparison with RC5 rejected reuse due to changed product and compatibility inputs.
- [Full run 53263802230:1](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/53263802230) on c7167eab, 07:04:00–07:22:55 UTC, 18m55s. 25 successful, three conditional skips. [Native macOS 15](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/53263862623/job/164948749844) requested 07:04:37, started 07:04:42 and completed 07:13:19. Parent, route, job, attempt and source matched. GitHub delivery receipt archive SHA-256 ff9cfc650563b2ecf5f88849c71fde738165071b7da759b18acb93e5c5ef90d7. All 212 catalog entries matched the independent reference, including the five No-root packages checked against Desktop. Homebrew archive SHA-256 779a20c681141439b55872acf63267c83daf4a6af2e78cfa52c830c09d36dda2, 17 matches.
- 07:24 UTC. Trusted build selection passed. Retain the pre-dispatch inventory until signatures and complete artifact review are available. No final acceptance, live update or publication. RC5 failures require targeted verification.

### RC6 focused C3 QA on 2027-01-02 UTC

Handoff 07:51 UTC. Project OLED55C3RLA, 43.21.71, SDK 11.2.0. macOS ARM64 CLI 0.35.0, Root SSH, paired network remote and simulated Magic input only. Selected 53263802230:1, private signing 53266397894. Original 26-case inventory retained. Changed Home, Helper, Overlay and Root require N01 upgrade to test N02, N03, N04 and native R03. Check #1412–#1414 under real inventory. Reuse unchanged Preview, handoff and independent settings checks where applicable. No hardware input, AC, C1 or Developer Mode inferred. No broad repeat of RC5.
- 07:51–07:57 N01. Initial SSH unavailable, saved paired endpoint and identity matched, reconnected. Both profiles idle. Published 191 Home and 96 Helper files matched. Started Helper, enabled Supervisor 1.2.13 through the pinned CLI. Initial staging failed before creating a window, read-only admission check passed. Second attempt verified the signed offer on screen. Confirmed installation once. Engine handoff, backup, installation, verification and completion at 07:57:41. Closed offer. Verified 193 Home, 12 Overlay and 97 Helper files. Two running observations without re-pairing. Classic layout retained.
- 07:58–08:02 N02. Selected Black Hole from built-in wallpapers, then moved focus. 3840-wide video time advanced 16.10 → 18.17 s. Restored theme wallpaper. Retained inventory on TV. Offline 20 inventory cases passed against signed modules, including a disjoint initial catalog and missing launch points. These exact fallback conditions were not observed on C3. Selected Ribbon. SSAP Home from Media Player missed the overlay-over-player expectation and produced Overlay over CYTV CARD as in RC5. Documented network fallback. Simulated Magic Home (112 ms) preserved player under Overlay at 1.15 s. Back restored player. Settings opened, selected LG Home once. Receipt owned 0600, one link. Launched verified Overlay above LG for N03.
- 08:03–08:06 N03, N02. Active Standby with LG and one Overlay. Directed wake, connection dropped. Matched endpoint unavailable, repeated directed wake. New boot 733.58 → 44.20 s. First visible state one Overlay over CARD. Same-boot preservation still blocked. Startup input owned 0600 with one link. Back restored CARD focus, one selection, no delegation. Video 30.93 → 33.03 s at 3840. Simulated Magic Home (112 ms) kept player underneath at 1.21 s. Back returned to player. Direct LG launch produced one Overlay above CYTV CARD, no false warning and SplitAvailability true, unlike RC5. Opened Settings from Overlay gear. Retained matching P08 emergency simulation for the same Helper to avoid resetting the exact post-boot receipt before N04. No new physical proof.
- 08:06–08:07 N04. Forward transaction complete, rollbackAttempted false. Receipt still owned 0600, one link. Update center could not check for a new update after the private window closed. Selected Recovery and confirmed previous system once without stopping Helper.
- 08:07:28 rolling-back, 08:07:51 verifying-rollback, 08:08:08 rolled-back at first confirmation. Original published Home 1.30.0 and Helper 0.11.32, 191 and 96 hashes, no Overlay and Supervisor 1.2.13. Restored Classic and visible grid. Helper running. Initial player setup timed out because the restored Home covered it, no Home input sent. Dismissed Home with Back. Network Home from player to published surface at 828 ms, stable at 2038 ms. N04 passed. No re-pairing. N06 recovery is necessary to admit native Root, skip unrelated clean handoff install.
- 08:09–08:12 N06. Restore through No-root CLI, LG from player 267 ms, stable at 1294 ms. Supervised uninstall through Root profile, startup hook absent and installer required restart. Marker gone, uptime 394.15 → 32.60 s. Continuation cleared apps, no active hooks, idle profiles. Network Home from player to LG 300 ms, stable at 1304 ms. Native Root installation needed for changed persistent_health.py, not a Preview retest.
- 08:12–08:17 R02, R03 and R05 cursor. Native Home and Overlay 0.35.0, Updater 0.6.23 and screensaver 0.0.8. CARD active, valid cursor. Selected Ribbon, network Home from player registered Overlay at 1290 ms, stable 2565 ms. Active Standby with Overlay over player, directed wake. Connection dropped. Root CARD with cpcover, then one Overlay above CARD. Uptime 280.70 → 51.81 s. Log contained input-observer-fault read_error profile-rescan at 288.02 s of the preceding boot. No repeat in the new session or observed disabling. Controller and Guardian remained active at 52.80, 53.67, 54.83, 66.43, 67.34, 115.94 and 116.83 s with advancing sequence 21 → 659. Before Back, availability true. Back restored CARD focus, one selection, no delegation, 3840-wide video 53.23 → 55.37 s. Synthetic Magic Home 118 ms, Overlay over player at 1.32 s. Back returned to player. Valid baseline cursor again. RC5 supervisor_error did not recur in this run. No physical input, same-boot wake or mains evidence.
- 08:17–08:19 R02. Synthetic triple Magic Home 664 ms from Media Player. Stock LG at 2.90 s, default restored and override absent. Independent network Home 355 ms, stable 1530 ms. Native uninstall removed the product packages and requested restart. Both Setup packages need the clean C3 condition after signed rollback per RELEASE-FLOW. All three No-root IPKs and the Root installer digest changed from RC5. Scope limited to those package changes, no full theme or Preview repeats.
- 08:19–08:22. Native restart marker gone, uptime 226.18 → 32.54 s. Idle profiles, no apps or hooks, LG from player 272 ms, stable 1516 ms. H02 pinned local catalog. No-root Setup 1.0.10 showed 0/3 then 3/3 after Home, Overlay and Helper each returned status 30. TV hides versions in Setup, manual comparison available. Checked actual versions 1.31.0, 1.31.0 and 0.12.0. Verified all 193/12/97 hashes including icons. Only Overlay hidden. With Helper stopped, removed Overlay (31), Setup correctly reported 2/3 and identified missing component. Reinstalled only Overlay (30), Setup returned 3/3. Rechecked files, identities and stopped Helper. No public catalog delivery inferred.
- 08:22–08:29 H02 removal returned 31 for all four apps. H01 local pinned Root Setup 1.0.8, terminal 30. All checks passed. Installed Home and Overlay 0.35.0, screensaver 0.0.8 and Supervisor 1.2.13 through Setup. Confirmed Home in Chooser, read-only removal interlock refused active launcher. Network Home from player to CARD in 5111 ms, stable at 6312 ms. Selected Ribbon and confirmed Overlay in Chooser, network Home from player to Overlay at 299 ms, stable at 1311 ms, player underneath. Back returned to player. RC6 still lacks supported private generation 2 Root staging. No public feed substitution. Confirmed LG in Chooser. Initial probe still indicated active while the picker was closing. Network Home reached LG at 274 ms, stable at 1283 ms. Rechecked inactive, no choice or mount before removal. All 14 screensaver files in the native Root IPK match RC5. Reuse its Preview measurements.
- 08:29–08:32 H01 recovery. Supported uninstall and required software restart, marker gone, uptime 667.44 → 33.03 s. LG from Media Player 301 ms, stable at 1521 ms. Removed test installer (31). Rechecked stock LG, inactive Chooser, idle profiles, no product apps or startup hooks.

#### RC6 focused session reconciliation

[Original 26 cases](#original-case-plan-and-current-status). 14 observed passes, 3 reused, 8 blocked, 0 current observed failures, 0 approved deferrals and 1 independent outstanding case outside this C3 session (A01 remaining archives). A02 awaits Android input comparison. N02 and R03 lack physical proof, N03 same-boot wake, N05 Developer Mode, R05 mains, R06 C1 and H01 private Root offer. The three RC5 symptoms did not recur in the tested paths. SSAP Home still uses the documented CARD fallback on No-root. No complete release acceptance. The dependency checker must remain open until the artifact audit and unresolved dependencies are reconciled. No public catalog delivery or human approval inferred.

### RC6 remaining checks on 2027-01-02 UTC

- 08:33 UTC handoff. #1419 merged 524ce724. Preserve signed RC6 and all completed checks. A01 needs eight remaining installer inventories. A02 requires the original-signer transition to the exact changed package, using the same-run instrumentation. Reuse the RC6 Android fresh smoke job. No new builds.
- 08:35 UTC. Project C3, 43.21.71, SDK 11.2.0. Quick Start+ off on readback. Earlier N03 tests produced new boots and cannot establish same-boot Overlay preservation above LG. Select only that missing condition with temporary Quick Start+, using the matching pinned No-root files. Restore off after the observation. No new OTA or rollback.
- 08:35–08:39 UTC N03. Verified saved identity, idle profiles and LG Home, enabled Quick Start+ with readback, installed the three matching pinned No-root packages via webOS with local Setup and confirmed pairing. Same FHD Home 1.31.0, Overlay 1.31.0 and Helper 0.12.0. Selected Ribbon and opened LG Home once. Confirmed one Overlay over LG Home. Active Standby and directed wake, then another directed wake while disconnected. Uptime advanced from 491.28 to 520.05 s. Quick Start+ still on. Before any key input, one Overlay was above CYTV CARD instead of LG. The screen does not establish whether LG preserved the initial Overlay throughout standby.
- 08:34–08:45 UTC A02. [Fresh RC6 API 35 smoke](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/53263802230/job/164950690667) already passed. The RC6 signed APK SHA-256 00e2c5ffcc40bef538bdd3e8bd79277e5eb9f227c261b2caa0d642320317c3e5 differs from RC5 in the payload and packaged Python archives. Verified com.cleanyourtv.android 0.32.0 code 71, pinned signer 5434c3eb169a59a1a5ae1f60c443b927601d0c508fd4f41919b0dd2947d14f94. Matching RC6 instrumentation APK SHA-256 aca3cecc707ee55218fd755061d68434bbf02a52a9fd618cc9304c0cdc205f0c. Reused the verified original v1.40.0 APK from the RC5 upgrade after matching its digest. Empty isolated Google APIs API 35 ARM64 userdebug emulator, Android 15 AE3A.240806.043/12960925. Installed code 70 and RC6 instrumentation, seeded synthetic profile, dummy key, preference and pending operation. Force-stopped before adb install -r. Read back 71. Upgrade verification and updated-app native suite passed including preserved state, no automatic replay and duplicate refusal, both editions, Python bridge and interrupted extraction recovery. Emulator stopped. No real device data.
- N03 controller evidence. Suspend at 08:38:30.269, Active at 08:39:01.538. At 08:39:05.013 foreground already identified CYTV Home, followed by resume-already-foreground at 08:39:05.230. No resume-launch event. Same-boot observation confirms no additional Helper wake dispatch. One Overlay visible. The underlying card changed before the decision. Continuous preservation of the LG surface remains unverified. Owned input receipt 0600, one link. Network remote and SSH stopped responding after the initial readback. Following a Wi-Fi reconnect the same identity was reachable at 08:58 UTC, uptime 1680.21 s. No cause attributed. Restored original Quick Start+ off with readback, stopped Helper and verified input release before removal.
- 09:00 UTC. Removed all four temporary packages through the package manager (31 each). No CYTV apps or startup hooks, both profiles idle. Quick Start+ off on final readback. From Media Player the paired network Home reached LG after 463 ms and remained there at 1516 ms. Because the Quick Start+ session lost both control channels until local Wi-Fi intervention, there is no reliable unattended recovery path for another such power transition. Do not extrapolate the Helper observation to native Root.
- 09:03 UTC. All eight outstanding installer audits passed. No new builds or signature requests.

#### Remaining RC6 artifact audit

GitHub archive digests matched before extraction. Each installer inventory was verified against its payload manifest and all five FHD and HD No-root components against the ARM64 delivery receipt. Retain the RC6 selection evidence for the ARM64 CLI, independent reference and Homebrew. [Private signing 53266397894](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/53266397894) finished 07:30:59 UTC with publication and maintenance skipped. Signed archive SHA-256 `214835c535c6df4af7cd9aed35e166f0d920f1a7ca34dba6f7c569995bb2c196`. Verified signature, build pin, provenance and all four variants. Nine package files matched the independent reference. The ARM64 CLI SHA-256 was `40ad8543b0eef4c3056277eec4f78d667c8f966567e403f0d0924eb5784a17c7`, with 678 files verified.

| Actions artifact | Files | Installer SHA-256 |
| --- | ---: | --- |
| [cytv-android-arm64](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/53263802230/artifacts/18450994547) | 678 | `00e2c5ffcc40bef538bdd3e8bd79277e5eb9f227c261b2caa0d642320317c3e5` |
| [cytv-linux-x64](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/53263802230/artifacts/18452891491) | 678 | `e200b92a8afa06234172af66d1d0b57c61408f31514233fe5ef329db84e8b745` |
| [cytv-windows-x64](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/53263802230/artifacts/18452726089) | 680 | `246715ace9848ebfc278bc649fac2810abb8385dc539a296887831d19e872326` |
| [cytv-macos-x64](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/53263802230/artifacts/18452213202) | 678 | `c154542987b275f6a20006f7b6d63efe8b1e2f9aaa9859baaeb2bfcfd8fcc356` |
| [cytv-macos-arm64-desktop](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/53263802230/artifacts/18452073409) | 678 | `13249500d15ff9eadc79a13a6a2cbd23523a1493e22e717a4946cbc8f1a8e846` |
| [cytv-linux-x64-desktop](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/53263802230/artifacts/18452008345) | 678 | `dbe0307d17adbda98da2de97a5ae2c584f07ac5ffc774d603c345dbe671c1569` |
| [cytv-windows-x64-desktop](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/53263802230/artifacts/18451369096) | 680 | `1e8e51b6b36444520da0bed56d6855607a8a7359b80f28103f41f7660a946896` |
| [cytv-macos-x64-desktop](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/53263802230/artifacts/18452695940) | 678 | `6d223a3e366a5496702d77fb6e1e0430228d7dcda3db1310c3b67f1baca0de3d` |

#### RC6 remaining checks reconciliation

[Original 26 cases](#original-case-plan-and-current-status). 17 observed passes, 3 reused (P10, A03 and C3-ROOT-1189), 6 blocked, zero observed failures against the selected assertions, zero approved deferrals and zero independent untested cases. N03 covers the Helper decision and input ownership. It does not certify uninterrupted LG background preservation or reliable Wi-Fi after standby.

- N02 and R03 need physical Home evidence. Synthetic and network input recorded separately. Native same-boot observation also lacks reliable unattended recovery.
- N05 has no Developer Mode target. Do not enable it over the rooted C3. R05 lacks controlled mains and R06 lacks C1 hardware.
- H01 lacks a private generation 2 Root offer. The QA bootstrap accepts only No-root staging. The graph reopens H01 because the available feed flag is shared. Keep this release gate open.

The signed No-root transition record is bound to the exact build and both resolutions. The FHD installation retained Classic, the five-column grid, Russian UI and pairing. Hardware evidence for both Setup applications is separate from approval of the pinned catalog. No general acceptance or public delivery.

### RC6 physical follow-up on 2027-01-02 UTC

Same C3, firmware, SDK, pinned RC6 and Mac as above. Physical remote model unknown. The maintainer confirmed there is no Developer Mode target or C1. N05 and R06 remain blocked until a suitable test device becomes available.

- 09:07–09:10 UTC N02. Physical input became available after cleanup. Installed the matching No-root packages again for that missing observation only. Paired Helper and selected Ribbon. The maintainer confirmed a single physical Home showed Ribbon above Media Player and physical Back returned to it. Readback showed the player alone. Stopped Helper, confirmed input release and removed all four temporary packages. No repeated upgrade or rollback.
- 09:10–09:15 UTC. Installed native Root via the pinned CLI for physical input and cold start. Startup readback passed. Selected Ribbon and saw one Root Overlay over Root CARD. The #1227 collector reported armed before power-off. The maintainer confirmed mains disconnection, power-on by remote and a visible picture.
- R05. One attempt, 62 samples from uptime 54.994 through 174.028 seconds, window ended normally. All showed enabled, active phase, strict Guardian true, fresh pulse and active input lease. No reported log gap. No held-channel event, CHECK, PING or WAIT captured. Earlier live health and the prolonged wait path are unknown. No repeated mains cycle for missing evidence. Before first input the foreground readback showed Root CARD alone with Ribbon visible, no startup cover. Opened Media Player.
- R05 controls. The maintainer confirmed that a single physical Home showed Ribbon over Media Player after the mains restart and physical Back returned to the player. Independently read back the player alone. This covers the planned cold start and controls, without establishing how a prolonged held channel would be handled.
- R03. The previous Root standby reset uptime. With local recovery now available, temporarily enabled Quick Start+ for the missing same-boot observation only. Before standby, one Overlay above the player. Active Standby, directed wake, initial SSAP connection dropped. Reconnected and found an active CARD with an HDR indicator and no Root Overlay. Uptime advanced from 261.48 to 291.02 seconds. Restored Quick Start+ off with readback. Active Root sequence advanced from 2997 to 3007. Opened Media Player before the first physical Home.
- R03 controls. The maintainer confirmed one physical Home opened Ribbon over the player and Back returned to it. Read back Media Player alone. Reuse the RC6 native emergency fallback and independent stock routing observation from R02.

[Original 26 cases](#original-case-plan-and-current-status). 20 observed passes, 3 reused, 3 blocked (N05, R06 and H01), no observed failures, approved deferrals or independent untested cases. The Root generation 2 offer remains unavailable. The shared feed flag still reopens H01. No final acceptance or publication.

Cleanup. At 09:20 UTC Root removal stopped during Python compatibility verification. SSH and SSAP were both unreachable after the Quick Start+ test, as in the earlier No-root session. No causal link established. After the maintainer reconnected Wi-Fi, all four Root packages were still installed. Read-only CLI status offered continue-removal. Resuming the saved removal verified package absence and LG routing and requested a restart. Confirmed the restart by marker disappearance and uptime 32.73 seconds.
At 09:27 UTC the CLI confirmed final cleanup. Both profiles idle, no CYTV apps or startup hooks, Quick Start+ off. Network Home from Media Player reached stock LG after 293 ms and remained there at 1515 ms.

### RC6 publication decision on 2027-01-02 UTC

09:30 UTC handoff. The maintainer chose publication of the existing RC6 without another build and explicitly approved the 17 pinned Homebrew files for 53263802230:1. The maintainer will check Homebrew Root OTA after publication. H01 update and rollback remain unverified until that follow-up. N05 and R06 remain blocked by unavailable test devices. No hardware evidence is inferred from this decision.

[Original 26 cases](#original-case-plan-and-current-status). 20 observed passes, 3 reused, 2 blocked, 1 explicitly deferred, zero observed failures and zero independent untested cases. See the RC6 checks and physical follow-up above for limitations.
