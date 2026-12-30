# v1.39.0 RC1 verification

[Draft #1304](https://github.com/Razdva122/clean-your-tv-lg-webos/pull/1304) · [Inventory](../../release-plan.json) · [Notes](../RELEASE-1.39.0.md)

Freeze handoff 2026-12-29 16:16:07 UTC. Product cutoff 9e6b326b. 25 PRs since v1.38.3.
One full run after preflight. Keep new features out until publication.

## Preflight

- P01. Authenticate v1.38.3 FHD Home and Helper against the signed system catalog and ZIP. Build Helper 0.11.24 because #1309 and #1311 changed handoff and press handling. #1267 used different bytes.
- P02. Check C3 identity, installed editions, outstanding operations and recovery before changing routing. Only use an available isolated slot. Preserve existing installs.
- P03. Observe installation of Home 1.29.1 and new Helper. Confirm static files and paired Start, network HOME from Media Player to stable popup over LG.
- P04. Stop, confirm stable LG without popup, restore starting state, verify transition against exact packages and recorded approval.
- P05. Check signed Engine transition because startup support changed. Validate README with both policies and verify inventory and catalog selection.

P01 passed. Signed v1.38.3 system No-root catalog and ZIP members matched Home 1.29.1 and Helper 0.11.23. Candidate Helper IPK SHA-256 914e8d9dd9b60426ce93ac229589e0698d1a2757822e789fcabf25f98444e9ca.
P05 Engine passed. Published 1.2.30 SHA-256 3b0931d0992894a4fcc8b54f353549fb7d045556b7978b2dbbe30b1c6c58696f. Installer Engine 1.2.31 SHA-256 786e0fec8d5d38c9c308563f0094238c1d7d60f471e03e087fd7ad9a6edaaf2a.
Neither previous Homebrew approval targets this tag. Build private catalogs for review only. The final #1327 behavior replaces #1326.

## Original final artifact plan

All rows pending. Use the verified full run and attempt, record extracted hashes per case, observation time, result, evidence, problems and remaining gaps here. Target project OLED55C3RLA, 43.21.71, SDK 11.2.0, macOS ARM64, Magic Remote model unknown. Other devices explicitly named below. Check recovery and pending receipts before each transition. Preserve the existing Home Chooser install until authorized to change it. Finish independent observations on each state before rollback or cleanup.

| ID | Changed path and starting state | Minimum expected observation |
| --- | --- | --- |
| A01 | Frozen CI and packaged payloads | All required jobs pass, pin provenance, verify both resolutions, Android and desktop versions, Helper archive, Engine, signing and recovery baseline before TV delivery. |
| R01 | Root update from confirmed prior installation, appropriate manager and signed source | Verify versions, Recovery, Updater and intended routing from Media Player. Preserve Home Chooser ownership. Check startup and migration diagnostics against actual state. |
| R02 | Screensaver Preview from a fullscreen app then Root Home | OK shows progress, preview opens, Back exits, second launch works. Use async refusal fixture for the negative path. |
| R03 | CYTV-managed Home on eligible Root installation, active before standby | Wake, first Home and Back work, controller healthy after slow reply. Verify intentional Off survives restart separately in R04. |
| R04 | Root deliberately Off, software restart | LG remains selected, diagnostics identify Off. Re-enable explicitly and verify Home. |
| R05 | Active managed Root after full mains cycle | First Home, release, Back, direction and volume each respond once. Check reader channel and recovery status. No stuck key or duplicate routing. |
| R06 | Signed Root update and supported rollback after other Root cases | Prior version usable, original routing restored, no unresolved transaction. Busy and rejection traces via fixtures, no induced power loss. |
| N01 | Published managed No-root to candidate, existing pairing | Confirm versions and new Engine, one network HOME from Media Player yields one stable popup. Compare with P03 only for matching bytes. |
| N02 | Physical Home from playback and a fresh press after switching apps | Single usable popup, Back returns to source. No stale reopen, stuck key or duplicate. Check emergency Stop and explicit Start. |
| N03 | Live TV with audible sound, then AirPlay with a sender | Open and dismiss Home, start AirPlay. Check tuner audio, focus and prompt dismissal, no background mixing. C3 does not resolve G6-specific evidence. |
| N04 | Paired No-root after standby | Wake and use first Home. Verify relay, popup and release. |
| N05 | Paired No-root after mains cycle | Check cold startup and first Home separately from resume. |
| N06 | Supported Home rollback with candidate Helper | Verify previous usable Home, Stop and LG routing. Reuse P03/P04 only for matching package and state, verify actual update transition separately. |
| N07 | No-root Restore with registered input | LG Home stable, input absent on readback. An uncertain reply must stay unconfirmed across retry. |
| H01 | Private Root Setup on a clean eligible slot with Home Chooser | Check install, Home, updates and boot links. Delete only Setup after approval. Verify Home and updater still work after restart. |
| H02 | Dedicated removal check after H01 and recovery review | Verify loss of actual launcher retires only owned 50/52 links. Check supported full removal separately, LG Home and retained manager. Never delete an existing user installation as a shortcut. |
| H03 | Private standalone No-root on clean compatible slot | Verify Setup, both package IDs, fresh pairing, Start, Home and Stop. Verify packaging and permissions. No transfer from managed pairing. |

### Device-specific evidence

- D01 W17M private recovery callback and legacy interrupted Beta removal require matching Node and state. Use offline evidence for guards. Do not stage a broken installation on C3.
- D02 webOS 5 stock ribbon restoration and webOS 6 WAM79 late popup require matching firmware. Check first and subsequent Home separately.
- D03 C1 slow wake and G6 tuner audio require affected hardware for a claim on those models.
- D04 Standalone webOS 4 without Keymanager3 needs a real installation, pairing persistence across restart, Stop and credential cleanup. Existing factory replay is limited to APIs. A TV without root is separate coverage.

Existing PR fixtures cover intermittent Windows reads, missing optional input, late SAM rejection, interrupted C3 receipt mismatch, uncertain EIM responses and busy rollback. Review full test results. No synthetic fault injection on the project TV. No theme, unrelated HDMI, or phone UI regression on TV because their interaction paths did not change. Run the Android installer check on an emulator. Keep private catalogs outside public acceptance until separately reviewed.

Reconcile each selected ID before the fix batch, preserving blocked dependencies, explicit deferrals and independent untested counts. Owner input only for selection, pairing, physical keys, visual/audio observations and power.

## Preflight results, 2026-12-29 UTC

- P02. Owner selected LG Home in Home Chooser. At 16:32 the C3 had Root 0.34.1, Setup 1.0.4 and no managed No-root pair or input. Neither installer profile had a pending operation. The Root status service rejected the read after switching. The two retained recovery manifests matched, no Root journal or active Chooser selection file was present, and one network HOME from Media Player reached LG at 0.615 s and held through 4.618 s. Root service behavior remains outside this No-root result.
- P03. 16:33–16:34. The standard No-root observer installed the exact published FHD Home and candidate Helper via Root SSH with existing pairing. Both versions and 288 static files matched. Helper was running. Discarded the first routing observation because a popup already existed. Closed it and confirmed Media Player alone. One network HOME reached LG at 0.357 s, with the CYTV popup at 3.668 s and still present at 4.854 s.
- P04. 16:34–16:35. Stop confirmed. One network HOME from Media Player reached stock LG at 0.335 s, no popup through 4.562 s. The [archive approval](../../native/helper-rollback-compatibility.json) passed verify_helper_transition against the actual candidate and both authenticated prior packages. No physical input or final artifact acceptance inferred.
- P05. All 25 PRs and linked issues verified. Four README tests passed. Main policy passed for the frozen metadata. The previous ZIP digest matched GitHub. A01 still requires a full run and extracted artifact verification.
- After rechecking the temporary pair, observed removal completed. Both temporary IDs and their input were absent. The original Root packages remained installed. LG Home was active. Home Chooser was opened for the owner to restore the previous selection.

## RC1 build and artifact audit

P04 return to baseline at 16:37 UTC. The owner reselected CYTV in Home Chooser. Root status again reported the expected Home. From Media Player, network HOME opened the original Root popup after 3.641 s. A foreground-only assertion timed out because the underlying app remained Media Player. Two independent compositor samples 1.1 s apart confirmed the popup remained visible. No additional keypress. The initial paired-client read had no foreground and the first probe had an existing overlay. Neither is counted as a pass. P01–P05 passed for preflight only.

[Run 52565371573](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/52565371573), source ee1c5f2a0e8afb612d2fbf58b143f139c0a95a1c, 2026-12-29 UTC.
Attempt 1 ran 16:36:17–16:57:59. Hosted capacity cancelled the ARM64 job before allocation. Attempt 2 retried only that job at 16:58:52 and ended 17:13:53 for the same reason. Attempt 3 queued at 17:14:31, started on a Mac at 17:24:36 and passed at 17:34:24. All 24 executed jobs passed across attempts. Three conditional jobs skipped. The project pin verifier accepted 52565371573:3.

A01 build and host audit through 17:41:07 UTC. Verified 11 artifact archive digests and 5,782 embedded file checks across nine installer packages, including both graphics variants. Android signer report, APK digest, embedded source and CI API 35 emulator smoke passed. The Apple Silicon CLI Helper matched the C3 IPK byte for byte and passed the transition verifier. The Android and Linux CLI Helper file differences were limited to the two host-rendered pairing bitmaps. Neither replaces the shipping archive. Engine matched the preflight digest across four CLI targets and Android. Private catalogs passed inventory, source and checksum review. Root Setup matched the independent ARM64 reference. No public promotion or signing. Signed system admission and final device acceptance are pending.

### C3 baseline and remaining decision

Root 0.34.1 is generation 2 under Home Chooser with no separate edition Updater. The desktop catalog targets generation 1. [Generation rules](../RELEASE-FLOW.md#root-only-candidate-signing-for-maintainer-qa) prohibit an in-place desktop update here. R01 and R06 require a matching source, explicit authorization and owner presence. R03–R05 require CYTV-managed routing. Do not remove the working installation to force eligibility. No final TV case is marked passed. Retain all original cases including the clean Homebrew sessions and model-specific gaps above.

### GitHub archive hashes

| Artifact | SHA-256 |
| --- | --- |
| cytv-android-arm64 | `b28541fab461784020101ef0f5a59d330e64c6c0f3fae53982f9ce3a32d494f0` |
| cytv-catalog-reference | `e5ce09e64fed0871afaafd001a59c6a6e76ed74a6b348865254cddb6600d8ec6` |
| cytv-linux-x64 | `dd7c0790f05fb16677e0e8e21bff259c4fd223db757f2f5f429ddb259cc9d5e0` |
| cytv-linux-x64-desktop | `070e013b1a695f6c544df66bd287c31b4827c8048898551ea8128ba13e800a7d` |
| cytv-macos-arm64 | `3337c1d8d07923cb34b4af6af9be6cc8ee0752b70886e1096d381baa2558ceac` |
| cytv-macos-arm64-desktop | `8993c72543e424a37416a001652c5d0b572a42a8b90fad09348bd64838cb3eb2` |
| cytv-macos-x64 | `496ebc3955b6a960bb60e4f353858527203fa9d2fc1b75a56aac54a631a95922` |
| cytv-macos-x64-desktop | `0228beee29f4b6e0b06f4ea7a1a6d5d4119480a3b2b2f6ff2e462ea41fccf87c` |
| cytv-windows-x64 | `5f2d4437481bd2765ab83eab89de69c27d19e792af1a75e5011b3b83f53254b2` |
| cytv-windows-x64-desktop | `899f98422759fa042e6c49a540caaebcb4bedc21fa9480430ac75313c3749912` |
| homebrew-catalogs | `c9c3963c067e4d12e1afe5a74fbf88dcb4816fafa8c3537110fac0e099312b93` |

### Selected Apple Silicon payload and private catalog hashes

| Component | SHA-256 |
| --- | --- |
| helper | `914e8d9dd9b60426ce93ac229589e0698d1a2757822e789fcabf25f98444e9ca` |
| archive | `3943a685fc6cb31ccf0b0d2fe18ea7a82cd01351c809bd1af5ae02154ffb1d0a` |
| engine | `786e0fec8d5d38c9c308563f0094238c1d7d60f471e03e087fd7ad9a6edaaf2a` |
| launcher.ipk | `3e523791c8a533f802b446f3d155905754732b844d003ba720e0bce24fbc2605` |
| launcher-720p.ipk | `6f79c79ca049d9c897eaf894283a151f5913080a05ad2812c59be9f3f8d8cc07` |
| updater.ipk | `02be15fa3e118b96e66083ee79ed8e3fa09fd5a53406140e59c36adb705c3bcf` |
| root/com.cleanyourtv.root.preview_0.34.2_all.ipk | `8992e2b48d53457bff88c820975499033b4490c3e62c7557fa8fca49df52059a` |
| root-720p/com.cleanyourtv.root.preview_0.34.2_all.ipk | `e455401a661b54e51bc0c260872056bafa7d51281349c776f2c8cfe3c0664cde` |
| packages/click.cytv.helper_0.11.29_arm.ipk | `4eb626baaf9c0d2bb4b4524631a810569fe3c9e9c8725e5ab2871fa11d0458a4` |
| packages/click.cytv.home_1.29.4_all.ipk | `23ada5d4981f2cbe8b2624cd26c996f3d2baf9b0d72cb7d9f3449f476bdd3639` |
| packages/click.cytv.installer_1.0.6_all.ipk | `5c2829c28d00b139b406dc94a7a9067c042a8cc972f0b422ea12feff590274e8` |
| packages/click.cytv.setup_1.0.8_all.ipk | `7e54d65a0a889d124f977926a88d46c28ba4be4057dcb7f2102f067f31513eab` |

## C3 session, 2026-12-29 19:08:03 UTC

Owner present. Homebrew Root first, then supported removal and desktop candidate. Existing Setup 1.0.4, Root 0.34.1 generation 2 under Home Chooser, both 50/52 links present, no pending desktop operation. H01 requires clean Setup 1.0.6 because the deployed tile cannot test new embedded 0.34.2 lifecycle behavior. Verify stock routing and complete removal before changing generation. Use the existing approval and artifact hashes above. Keep physical and network observations separate.

- 19:10–19:14 UTC. Setup 1.0.4 still displayed the earlier CYTV selection after switching to LG. Confirmed LG independently. Full product removal requested restart. Uptime dropped from 10440 s to 34 s and marker vanished. Continued through the original UI. Verified removal, removed the tile through Setup, checked empty product inventory and LG Home from Media Player at 0.358 and 4.592 s.
- H01. Transferred the pinned private Root Setup 1.0.6 IPK via saved Root SSH. Verified the digest on TV. The webOS package manager returned terminal status 30 in 11.254 s. All 333 application files matched. This does not test the public catalog UI. Eight setup checks passed. Installed through the TV UI, selected CYTV in Home Chooser, verified the first Recovery launch without permission denial. No previous update available. Network Home from Media Player showed Root 0.34.2 at 1.946 and 3.101 s. Both executable links present with System Updater 1.2.13. Removed only the Setup tile via webOS. Both hooks and Root popup still present. A software restart is needed to exercise the changed hook behavior without Setup.
- H01 after restart. Uptime reset from 505 to 52 seconds and the temporary marker disappeared. Both startup links survived with Setup absent, Root popup already visible. After closing that popup, network Home from Media Player reached Root at 5.156 s, still present at 6.389 s. Physical Home also produced a stable popup. The owner reported normal settings navigation and Back, held arrow release and volume steps, repeated return from Media Player and standby/wake Home control. First wake surface and exact physical timing not reported. This was Home Chooser mode, not the native key filter. No mains cycle.
- Home settings showed Home Chooser ownership. Update Center failed to verify update information. The published v1.38.3 asset list lacks system-update-v2-root.json required by generation 2. That blocks public OTA, and the message alone cannot prove its cause. Recovery still returned no previous update, as before tile removal. No live rollback tested.
- H02. Local Desktop RC arm64 0.33.0 verified all 642 public files. Read-only Root status exited 0. Selected LG in Home Chooser. Network HOME reached LG at 0.413 s and remained there at 4.590 s. Use supported computer removal because Setup is absent. This path does not simulate direct external launcher loss.
- H02 supported removal. Desktop RC requested a restart. Confirmed uptime change from 482 to 37 s, temporary marker gone and original pending receipt unchanged. Continued the same removal. At 19:30:42 UTC desktop reported verified completion, both profiles idle. No CYTV apps or startup links remained. Network Home reached LG after 0.360 s and held through 4.584 s. Home Chooser retained. External launcher deletion is outside the authorized supported removal procedure.
- Desktop phase. After verified clean removal use the pinned multi-tile macOS ARM64 console for a fresh Root install with default CYTV control. This is the independent generation 1 starting state for R02–R05. It cannot establish R01 upgrade or R06 rollback. The Homebrew compositor and owner checks cannot validate the native input hook.
- **Desktop Root fresh setup failed** on 2026-12-29 at 19:31:15 UTC. Pinned macOS ARM64 console 0.33.0 SHA-256 `e76d6b26512cbbd07feb49eb052ac34bda446e08d9da0659d4db3b3c556db57a`. Expected installation of Root 0.34.2 with CYTV-managed Home. Exit 2 at inspect-installation, reason root-home-interfaces, home-settings invalid-reply and home-profiles readable. Both bulk and single-key reads returned an explicit null defaultApps.home. System Profile reported LG Home. The Chooser selection file was absent. No installer operation pending or Root package submitted.
- Replayed the archived cytv.root_capabilities valid and route functions from the same PyInstaller executable under Python 3.12.16 using synthetic sanitized data. Explicit null and empty string rejected, missing home key and explicit LG Home accepted. Stock profile fixture passed. The [previous C3 observation](2026-12-24-candidate-1193-verification.md#removal-failure-before-root-setup) concerned a different operation. A direct setting change is a separate owner decision. No setting written by the test harness. Retain the unassisted failure even if an assisted run succeeds.
- Partial session only. R02–R05 depend on installed desktop Root. R01 and R06 require an eligible prior version, signed artifacts and the owner. The Homebrew standby and key observations do not cover desktop Root. N01–N07, H03 and D01–D04 remain outside this session. Keep the original plan open. No product changes, acceptance or release.

## Desktop continuation, 2026-12-30 UTC

Resumed at 04:53:23 on the same C3 and pinned macOS CLI. Saved address and SSDP initially could not identify the TV. After power-on, verified the existing identity, no pending operations, no product apps, stock Home and idle profiles, no Chooser selection and explicit null through both Settings selectors.

- With owner approval, saved the original map privately and temporarily set only Home to LG. Both readbacks matched and profiles were unchanged. Root admission advanced to confirm-reinstallation (exit 2). No package was submitted. The verified-clean record still had private cleanup verified and routes mode chooser-stock. The clean-removal verifier requires explicit null for this proof. An explicit LG override invalidates that proof. Declined to repeat removal or discard recovery. Restored the exact original map and profiles, including null. Network HOME from Media Player reached LG at 0.354 s and held through 4.588 s.
- RC1 therefore fails the desktop Root transition even with the workaround. Preserve the clean handoff and require independent stock profile and inactive Chooser evidence before setup initializes a stock setting. Do not relax compositor, runtime or cleanup proof.
- N01 requires the published managed pair before the candidate. P03 used a different Helper and no desktop update. Use the existing No-root connection and check the verified removal handoff with the published CLI first.

### Managed No-root

- Published macOS ARM64 CLI v1.38.3 SHA-256 26912b922cb818c59d97454e2728219116d11e205777a86dc84613418749bbc1 matched GitHub. From 04:59 UTC installed via saved Root SSH. Verified completion, Home and ribbon 1.29.1, Helper 0.11.23 running, input registered. N01 update with the pinned CLI completed at about 05:04. Home and ribbon 1.29.2, Helper 0.11.24 running, input registered, both profiles idle. The multi-tile installer does not provision System Updater automatically. Execution approval denied the additional persistent enable-system-updates step. Engine 1.2.31 verified in package only.
- N01/N02. Discarded pre-existing popup. Network HOME from Media Player alone opened one popup over LG at 0.856 s and held through 1.862 s. Back left LG alone at two seconds, popup present again at later read. To distinguish an underlying LG Home effect, repeated with a longer dwell. Popup at 0.828 and 2.055 s, still present for all 12 samples after Back. With Media Player underneath instead, Back left Media Player alone for five samples. Three network HOME events 450 ms apart left Helper running. These network observations cannot establish physical key routing, emergency Stop or playback behavior.
- Explicit Stop verified stopped. From Media Player LG reached at 0.349 s and held through 4.596 s. Helper UI initially could not verify stopped status. Selected and confirmed Start in Helper. UI showed active Home control, controller running, input registered. Network HOME from Media Player brought the popup back at 0.913 through 2.054 s. N07 now needs Restore with the registered input.
- Root fix investigation assigned at 05:03:04 UTC. No product edits before exit reconciliation.
- N07 passed. Desktop restore exited 0, both profiles idle, Helper stopped, registered input absent. Network HOME from Media Player reached LG at 0.363 s through 4.579 s. Reuse the passed candidate installer suite for [uncertain removal and retry](../../tests/cytv/test_operations.py#L998). No synthetic device fault. Keep the managed pair stopped for the remaining physical scenarios, without disturbing the retained recovery records.

### Exit reconciliation, 2026-12-30 05:08 UTC

[Original 21 final cases](#original-final-artifact-plan), excluding P01–P05 already passed. Evidence above in [build audit](#rc1-build-and-artifact-audit), [Homebrew session](#c3-session-2026-12-29-190803-utc), [desktop transition](#desktop-continuation-2026-12-30-utc) and [managed pair](#managed-no-root). Count each case once including partial observations under its outstanding dependency.

- N07 observed pass. H01 observed failure for update information after tile removal despite successful install, boot and Home. Public generation 2 feed missing, causality unconfirmed.
- A01 blocked for signed system admission without owner-present authorization, reuse full CI and extracted payload checks. R01 and R06 lack a matching previous generation 1 installation, signed QA authorization and owner-present rollback. R02–R05 blocked by the observed desktop setup failure above. R03 and R05 additionally need physical wake and mains evidence.
- N01 blocked only for on-device Engine by denied persistent updater provisioning. N02 requires physical playback, key release and triple press to distinguish the observed network behavior. N03 needs audible tuner output and an AirPlay sender. N04 and N05 require local wake and mains respectively. N06 lacks a retained supervisor rollback baseline and signed transition, P03/P04 cover only compatibility.
- H02 supported removal passed, external launcher deletion falls outside authorized supported removal. H03 requires a clean standalone slot and fresh owner pairing, unavailable during unattended QA. Package checks reused above.
- D01 needs W17M and interrupted Beta state, D02 webOS 5 and 6 firmware, D03 C1 and G6 hardware, D04 an unrooted webOS 4 TV without Keymanager3. Project C3 cannot supply those observations.
- Totals 21 selected, 1 observed pass, 1 observed failure, 0 entirely covered by reuse, 19 concretely blocked, 0 approved deferrals, 0 remaining independent untested. Additional failure outside numbered rows is desktop Root setup. Investigate network Back and emergency Stop separately from hardware results. This closes the initial failure inventory only. Revisit blocked cases when dependencies change. No release acceptance.

### N01 reopened, 2026-12-30 05:10–05:12 UTC

After the owner authorized installer operations, enable-system-updates returned exit 2 at setup. Normal and read-only status both returned waiting-for-evidence. No supervisor package, bootstrapped Engine or new ownership. Staged manifest is generation 1 Engine 1.2.31. Snapshot requires Home, Helper and com.cleanyourtv.updater. The desktop pair lacks the latter's app and package. This independently prevents snapshot completion. SSH exit 1 did not identify its first failed check. Existing supervisor directory still contains only the cancellation-admitted marker and two locks from prior removal. No-root operation remains the completed owner. Preserve the setup receipt while reconciling. LG Home active, input absent, Helper stopped.

N02 sanitized controller events confirm return-after-exit and a second launch via resume-retry 5.096 and 5.011 s after first launch. Network input cannot establish physical Back or [emergency release](../development/TV-DEVELOPMENT.md#network-readiness-and-home-routing).

Updated inventory of the same 21 final cases above. N01 now fails on-device provisioning. 1 pass, 2 failures (N01 and H01), 0 wholly reused, 18 blocked with the same dependencies, 0 deferrals and 0 independent untested. Additional desktop Root setup failure remains. Start focused No-root recovery work at 05:13 UTC. No repeated submission or manual receipt removal.

### Focused corrections, 2026-12-30 05:15 UTC

- [Root #1332](https://github.com/Razdva122/clean-your-tv-lg-webos/pull/1332), 337fccc8. Regression tests reproduced both gates. Require a verified Chooser predecessor and stock observations. 666 tests passed, three platform skips. No corrected Root artifact installed yet.
- [No-root #1333](https://github.com/Razdva122/clean-your-tv-lg-webos/pull/1333), 53c3b9d0. Refuse missing edition Updater before generation 1 staging. The corrected source status on C3 confirmed supervisor absence while preserving the original receipt in read-only mode. Normal status then reconciled system-updater-not-started. No on-device receipt edits. Both installer profiles idle. No-root 1.29.2 and Helper 0.11.24 retained, Helper stopped, input absent, LG Home foreground. 82 focused tests and 25 localization checks passed. This resolves the pending host operation only. Engine installation and signed rollback remain unverified.
- Retain the RC1 counts and failures. Both PRs need review and CI before batch integration. Recheck affected cases on the corrected candidate before release.

### No-root follow-up on project C3, 2026-12-30 UTC

Same OLED55C3RLA, 43.21.71, SDK 11.2.0, macOS arm64, remote model unknown. Additional evidence after the 21-case reconciliation above. Retain the RC1 failures and scope.

- 05:16:43 handoff, 05:19–05:21 focused N01 check. [#1333](https://github.com/Razdva122/clean-your-tv-lg-webos/pull/1333) de5dd392 with the extracted RC1 payload provisioned the missing edition Updater 0.6.21 alongside Home 1.29.2 and Helper 0.11.24. System Updater 1.2.13 and Engine 1.2.31 active. All three generation-one cache digests matched, current matched baseline and Engine matched the bundled manifest after a verified software restart. Helper stopped and input absent. Network Home from Media Player reached LG Home before and after restart. No OTA or rollback executed.
- 05:22 migration direction changed to fresh installs. 05:25 removal with RC1 required the Root profile. Despite stock profiles and inactive Chooser, explicit null failed Home readback after No-root System Updater bootstrap. Preserved both pending operations. Around 05:31 temporary explicit LG Home allowed the same removal to proceed. Verified the requested reboot and absence of all six packages. RC1 reported verified clean and both host profiles cleared. [#1332](https://github.com/Razdva122/clean-your-tv-lg-webos/pull/1332) 6ec25411 covers null and empty string with checked Chooser and completed No-root bootstrap evidence through audit compaction. Local tests only for this fix. The workaround does not establish corrected artifact acceptance.
- 05:35–05:37 separate [#1334](https://github.com/Razdva122/clean-your-tv-lg-webos/pull/1334) source experiment 1c2bf108 with Root SSH. Existing installation refused before cleanup. On the clean slot Desktop installed shared click.cytv.home 1.29.4 and click.cytv.helper 0.11.29 using the RC1 payload plus the separately built unified directory. Verified packages and no pending operation. Restored original explicit null and unchanged profiles. Network Home from Media Player reached LG Home in 0.359 s and remained through 4.564 s. Helper first reported status unavailable. Refresh showed the LG pairing action. No host key or layout transfer. Separate from frozen RC1 and signed update acceptance.
- 05:38–05:39 owner confirmed LG pairing. Helper reported active Home routing. Discarded the first observation because a popup already covered Media Player. From unobstructed Media Player, network Home reached LG at 0.356 s and the click.cytv.home popup at 0.875 s, stable at 2.059 s. Late network Back left LG alone for 12 s. Early network Back reproduced the return on the shared pair. From Home key time, popup at 0.74 s, LG alone at 2.29 s and popup back at 6.29 s. Physical Back, AC startup, update and rollback remain unverified on this pair. No change to frozen acceptance.

### Early Back and package identities, 2026-12-30 UTC

- 05:40:38 handoff for N02 follow-up. [#1336](https://github.com/Razdva122/clean-your-tv-lg-webos/pull/1336) 4ac565f5. Same project OLED55C3RLA, 43.21.71, SDK 11.2.0, macOS arm64, network remote. No physical input was inferred. The earlier stale reopen required new Home and Helper bytes. Verified software restart after the Helper change. Stop and explicit Start preserved pairing. An installer pause on a subsequent Home change left Helper running, so the guard refused replacement. Used ordinary external Stop and confirmed LG before continuing.
- 05:47–05:55. A launch hint alone still allowed reopening 3.84 s after Back. A concurrent screensaver status read could occupy the channel. Giving dismissal priority over that read still failed on its own. Using the live popup subscription passed 1.05 s and 6 s, but 100 ms Back could arrive before the first reply. Each follow-up changed only Home and kept the verified Helper. Added bounded acknowledgement after immediate hide with invalidation on a newer activation.
- 05:57–05:58. Final focused Home 1.29.4 SHA-256 68de0322fb19282dc05c76a99e363de7e0296bf4eccf25a333db41da9c323384 and Helper 0.11.29 SHA-256 405c0a59ec9244634cd55c2f7059fea6e077d2cada0c773ae7a8875fabc1b1ad. Checked 194 and 96 static files respectively. Each test started on unobstructed Media Player. Network Home showed a popup over LG after 0.94, 0.76 and 0.95 s. Network Back 0.10, 1.05 and 6 s after observing the popup left LG alone within 0.46, 0.39 and 0.43 s respectively. No reopening in 12 s per case. Matched Helper acknowledgement in the earliest case. This is focused evidence only. Keep the 21-case reconciliation and N02 physical requirements unchanged.
- 05:42–05:55 parallel [#1334](https://github.com/Razdva122/clean-your-tv-lg-webos/pull/1334) 18644922. Separate fresh click.cytv builds. Desktop and Homebrew No-root pair byte equality, Root package identity, permissions and baseline checks and macOS arm64 CLI offline checks passed. Old recovery identities stay separate. These builds do not include #1336. No combined RC, Root device test, signed OTA or rollback acceptance.

### Shared No-root OTA, 2026-12-30 UTC

- 06:05:33 handoff, focused N01/N06 investigation requested after the original failure inventory. Same project OLED55C3RLA, firmware 43.21.71, SDK 11.2.0, macOS arm64, saved Root SSH. No remote input in this pass. Initial readback found the earlier Back fixture and no active System Updater. Its earlier routing result cannot cover an OTA transition.
- 06:11–06:15 [#1334](https://github.com/Razdva122/clean-your-tv-lg-webos/pull/1334) cbe934c8. The first offline baseline failed because retired Ribbon marker files required an absent companion. Removed the inert markers and standalone package recipe while retaining embedded screensaver assets. Private Home 1.29.5 and Helper 0.11.30, System Updater 1.2.13, Engine 2.0.2. Both resolutions passed package and supervisor byte comparisons, four-variant unsigned catalog validation and offline update / rollback through the packaged coordinator. Simulated prior version, TV installation, launch and health. Browser profile and synthetic Helper preference, Stop and local pairing fallback survived both legs. No actual LG pairing or live OTA inferred.
- 06:13 C3 read-only admission check with the fresh Desktop source. Expected refusal before provisioning on pre-protocol Home 1.29.4 and Helper 0.11.29. Both markers absent, admission refused as expected. No packages, settings or pairing changed. Live OTA and rollback blocked. The installed pair cannot restore a schema 2 transaction, RC1 and the published signed catalog identify the older three-component product, and the private inputs have neither authenticated delivery nor a newer offer over a supported baseline. Require compatible baseline and newer signed pair through a supported delivery channel. Verify layout, Helper preferences, pairing without a new prompt and routing on both legs. No change to the original 21-case disposition or RC selection.

### Replacement candidate preflight, 2026-12-30 UTC

- 09:03:32 coordinator handoff. RC1 remains selected. [Windows failure](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/52686247771/job/163052291511) in #1333 came from executing the TV's POSIX script on a Windows host. 09:04 [4b832a64](https://github.com/Razdva122/clean-your-tv-lg-webos/pull/1333) now compiles the TV program on every host and exercises actual ownership locks on POSIX. All 23 local bootstrap tests passed. [Windows fixtures](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/52717401234/job/163154518213) passed 09:05:51 with 147 discovered and 18 skipped. Both [Desktop platforms](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/52717401192) passed.
- 09:04–09:08 local integration rehearsal only. Current release/next cc6c46fd plus #1332 6ec25411, #1333 4b832a64 and #1336 4ac565f5. No product merge or new pin. #1334 fec9cde3 remains a separate private build with a conflicting No-root maintenance path. Its experimental pair is outside the frozen default packages. #1336 has four passing Ubuntu runtime jobs. The hosted macOS job did not acquire a runner. Aggregate checks failed. No additional intermediate macOS retry. Require the complete final suite.
- Combined bootstrap, Root reinstall, cleanup and stock initialization suites passed (343 discovered, 3 skipped). Controller 166 and popup 61 passed. Home control bridge passed outside the sandbox after a file watcher error. README validated at main 17cdccce and combined source, four setup tests passed. The frozen inventory matches all 25 merged PRs. No linked issues on the three proposed corrections. Homebrew approval files still select the previous catalogs and Installer.
- Local payload-only build verified 642 files, component versions and four System Update manifests, with signed published v1.38.3 Engine 1.2.30 and candidate 1.2.31 matching P05 above. The release-input comparison correctly requires a new candidate for changed installer, Home, Helper, renewal and Root inputs. No signing or distribution.
- P01 reused the authenticated prior packages after checking both original digests. Only native.js differs inside the new managed Helper compared with the RC1 probe. The isolated Helper compilation and the complete local payload both produced the same managed Helper 0.11.24 IPK SHA-256 61cef8054effffa5511ccc07a5cd7570a0eb7572427ab28bf92fa42abc09fc94, canonical 78ee466896747ec7b3d64ef46811749a25dff5476be08a5306bf3b2421580ced. verify_helper_transition correctly rejected the RC1 archive approval. P02–P04 require a supported change from the current test pair on the C3 and a fresh published Home 1.29.1 compatibility observation. No device action in this pass. Retain the original case inventory and outstanding acceptance gaps. No dispatch until the selected scope, corrected paths and archive evidence are confirmed.
- 09:13:06 [#1333 Tests](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/52717401234) all four Ubuntu runtime jobs passed. macOS runtime queued at observation. The workflow was incomplete.

### Shared pair on C3 and installer parity, 2026-12-30 UTC

- 09:38:38 handoff. The maintainer selected new click.cytv identities for fresh installs and authorized replacement of the C3 test pair. N01/N02/N06 needed a protocol-capable baseline because both previous packages lacked the marker. Project OLED55C3RLA, 43.21.71, SDK 11.2.0, macOS arm64, Root SSH, network remote. Magic Remote model unknown. Owner powered on the TV.
- 09:41–09:45. Both host operations idle, stock default null. Verified 194 Home and 96 Helper static files on 1.29.4 and 0.11.29. Installer pause did not stop the controller. After selecting LG routing and using external Stop, verified no workers and a persistent stop. Network Home from Media Player reached LG at 0.355 s and held through 4.588 s.
- Local combined source 33cccd28 including #1332, #1333, #1334 and #1336. In-place replacement by the webOS package manager over Root SSH. Both status 30, Home 1.29.5 FHD SHA-256 8c8c284fb311c41ab77524d31d66c843c9b4496f0561b95c6e6828656626cef1 and Helper 0.11.30 b198e59084e92fe304d361d6569bf8688c67b8456336e4d047523b7f78b636b7. Verified 191 and 96 static files. Helper control preferences and stop generation unchanged. Stopped state visible. Explicit Start restored CYTV routing with no pairing prompt.
- 09:47–09:48. From unobstructed Media Player network Home reached the expected click.cytv.home popup over LG at 0.744 and 0.726 s. Network Back 1.1 and 0.1 s after appearance left LG alone for 12 s each. Both protocol markers 1, pair admission passed, Helper running, both host operations idle. No physical input result inferred. No live System Updater transaction. The old signed catalog targets a different component set. A newer authenticated offer and supported delivery remain necessary to test settings, layout, pairing, routing and rollback.
- 09:52–09:54. Local combined installer with synchronized release metadata passed macOS arm64 CLI and GUI runtime checks. Both archives passed all 383 embedded hash checks and component verification. Android staging matched all 91 shared Python files. Independent Homebrew reference matched both Home graphics packages, Helper and the shared supervisor. FHD Home hash now 711ffa7a3ff3d8cdf935bbe5b3a2100d14910fdf1986dcd5346e5ce466c80234 because appinfo now uses the current version for the theme engine. Helper unchanged. This distinction prevents exact artifact reuse of the earlier C3 result.
- Isolated [#1334](https://github.com/Razdva122/clean-your-tv-lg-webos/pull/1334) d3fb31c6 passed the clean payload entry point and 66 focused tests. Integration worktree passed 54 Android tests. Parallel review handoff at approximately 09:55 UTC for catalog preparation, compatibility and host CI. No change to the original 21-case exit reconciliation or RC1 pin. Full acceptance remains open.
