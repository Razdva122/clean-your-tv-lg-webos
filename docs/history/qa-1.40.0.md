# v1.40.0 verification

[Draft #1342](https://github.com/Razdva122/clean-your-tv-lg-webos/pull/1342) · [Inventory](../../release-plan.json) · [Notes](../RELEASE-1.40.0.md) · [Catalog pins](../../homebrew/catalog-candidate.json)

Handoff 2026-12-31 05:39:08 UTC. All times below are UTC. Product cutoff 987afe6a including the catalog gallery. [RC2](#rc2-2026-12-31-utc) superseded by [RC3 52941863897:2](#rc3-live-qa-2026-12-31-utc). [Current reconciliation](#rc3-exit-reconciliation). Acceptance open. This is the single ledger for preliminary and pinned checks. The initial baseline was paired published No-root.

## Preliminary plan and evidence

Project OLED55C3RLA, firmware 43.21.71, SDK 11.2.0, macOS arm64, saved Root SSH and network remote. No physical remote input inferred. Hashes of both original IPKs and the candidate archive are in the [compatibility record](../../native/clean-pair-compatibility.json).

- 05:39–05:45. Integration Tests on b46b9bc8 superseded by [987afe6a](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/52910596494). Recollected 31 PRs and 23 issues. Matched published v1.39.0 Home and Helper to the previous pins and [verified signed delivery](2026-12-29-candidate-1304-verification.md#rc5-freeze-2026-12-30-utc). The versioned local candidate produced identical Desktop and Homebrew FHD Home and Helper IPKs. Verified both Setup packages and 14 catalog entries. #1372 changed get/apps.json alone among these entries. Seven catalog page checks and four README tests passed.
- Engine preflight authenticated v1.39.0 Engine 2.0.3. Desktop 1.2.32 SHA-256 67cd5ee046f579163a110f626fa1e933d7de0811fd88332901f6151a87bb5209 and shared pair 2.0.4 SHA-256 95010905c30e85d4e3bdb39431870a4f5ceb725330007c560833d09867782db8 passed. At 31d30dfb the trusted README check passed with the full SHA after a literal HEAD argument was rejected. Both guardian shutdown tests, all seven synthetic relay paths, 25 bootstrap checks and the offline signed fixture round trip passed. Ten release input and five ledger checks passed.
- 05:43–05:50. Desktop CLI 0.33.0 SHA-256 934b2c33d40724a4544f0c77c4667ab9a55647fefb1e5fa1af90b6a094130813 found active development Root 0.34.2 with verified Recovery. Supported removal required restart. Uptime 2474 to 28 s, unique marker gone. Noninteractive recovery declined confirmation. Resumed the same operation interactively. Verified cleanup, packages absent, no startup hook, both profiles idle. Media Player → network Home → LG in 0.300 s, stable after one second.
- 05:50–05:56. Published Desktop installed Home 1.29.6 and Helper 0.11.31. Saved computer pairing worked. Helper required fresh LG pairing. Confirmed the selected request with the existing paired network remote after checking focus, then verified the running controller. Stop returned Media Player → LG in 0.285 s. Only the Helper IPK changed through the package manager, terminal status 30 in 1.019 s. All 191 Home and 96 Helper static files matched before and after. Helper 0.11.32 started with the panel launch parameters without new pairing. Media Player → LG → CYTV popup at 0.913 s, stable after one second. Stop returned to LG in 0.273 s.
- 05:57–06:02. Preliminary #1232 on the mixed pair. Stop persisted through software restart (589 to 32 s, marker gone). Selected Start in the actual panel. Concurrent capture held the installer lock once. Retried sequentially. During the 06:01 refresh the installer saw a running controller on both samples, PID file present and no blocked marker. Service status returned running=null and blocked=false. Panel diagnostics recorded a rejected Helper call (-1) and a successful enabled Home broker result. Direct broker access from the shell was refused as expected for a different caller. The panel showed CYTV control, without a false stopped indication. Exact original C3 read error unknown. Repeat on the pinned pair because Home also changes.
- 06:02–06:03. Stopped the probe Helper and restored the original 0.11.31 to preserve the signed update starting point. Status 30 in 0.918 s. All 287 files matched. Start retained pairing. Dismissed the still-visible diagnostic panel before sending Home from unobstructed Media Player. Popup at 0.946 s, stable after one second. Both transition validators passed. This was an in-place compatibility probe, not signed OTA or rollback acceptance.

## Selected final cases and pre-dispatch inventory

For every case record run, attempt, applicable hashes, state, time, expected and actual outcome, evidence and remaining gaps. Finish independent forward cases before rollback. After a failure retain the original inventory. Recheck availability and record totals before fixes. A preliminary result never approves publication.

06:06. The first settings harness lacked a preview server. With the workflow preview server, both browser groups passed including 52 localized layouts, remote navigation, recovery and loading. Release parallel workspace test passed. The report checks in [#1342](https://github.com/Razdva122/clean-your-tv-lg-webos/pull/1342) apply separately to browser and phone. No draft may be submitted.

The machine-readable snapshot below records RC3 prerequisites. The RC2 snapshot is preserved at 474c9760. See the [RC2 handoff](#rc2-2026-12-31-utc) for subsequent results and reopened cases. Refresh availability before any fix batch or further dispatch.

RC3 pre-dispatch inventory covers 36 cases. Five preliminary passes, zero current preliminary failures, one reused row, 30 blocked, zero approved deferrals and zero independent untested rows. Pending artifact acceptance remains open. Use the packaged replay in check-rc-qa and the clean workspace rehearsal again because the compatibility manifest changed after 31d30dfb.

```cytv-qa
{
  "source": "be85b8ae3ca6374f54d9f0bb3165dc8c5e3d0fa0",
  "plan": {
    "P01": ["Validate catalog and authenticated engine transition", []],
    "P02": ["Verify removal and LG routing", []],
    "P03": ["Replace Helper alone and verify pairing and Home", []],
    "P04": ["Compare unknown service and live broker state for #1232", []],
    "P05": ["Restore signed update baseline", []],
    "P06": ["Check settings navigation and layout", []],
    "A01": ["Pinned archive, provenance, both resolutions, Helper and engine hashes, signing and recovery baseline", ["@build"]],
    "A02": ["Frozen Windows installer storage estimates, WAM confirmation and rollback fixtures", ["@build"]],
    "A03": ["Signed Android APK version, code and installer smoke on emulator", ["@build"]],
    "N01": ["Signed No-root upgrade with Supervisor from paired baseline, new Engine and stable Media Player Home", ["A01","@feed"]],
    "N02": ["Physical playback Home, Back, new press after app change, emergency triple press and explicit Start", ["N01","@physical"]],
    "N03": ["Live TV exit through LG cover (#1229), popup focus, dismissal and no stale reopen", ["N01"]],
    "N03A": ["Live TV and AirPlay sound isolation", ["N01","@audio"]],
    "N04": ["Standby, wake and first physical Home release", ["N01","@physical"]],
    "N05": ["AC restart and first Home during LG startup (#1264)", ["N01","@physical"]],
    "C3-NR-1232": ["Pinned Stop, software restart, panel Start, service, broker, installer, process and markers in one window", ["N01"]],
    "N06": ["Signed rollback after forward cases, prior versions, pairing, Home and idle receipts", ["N01","@feed"]],
    "N07": ["Frozen Desktop Restore, registered input cleanup, LG Home, supported removal and idle profiles", ["A01"]],
    "R01": ["Managed Root signed upgrade, Recovery, Updater, launcher, Home ownership and startup readback", ["A01","@feed"]],
    "R02": ["Screensaver Preview twice from full screen via Home, progress and Back (#1189)", ["R01"]],
    "R03": ["Active standby wake, first Home and Back without LG cover, slow controller health", ["R01","@physical"]],
    "R04": ["Explicit Off persists after reboot, LG routing then re-enable and verify Home", ["R01"]],
    "R05": ["Mains restart, single Home, release, Back, direction and volume, reader and recovery (#1341)", ["R01","@physical"]],
    "R06": ["Signed rollback after forward cases, prior routing, recovery and no pending transaction", ["R01","@feed"]],
    "H01": ["Private signed Root Setup, Chooser, links, updater and restart after Setup removal", ["A01"]],
    "H02": ["Launcher removal retires owned links only, full removal leaves LG and manager working", ["H01"]],
    "H03": ["Private standalone No-root Setup, package permissions, fresh pairing, Start, Home and Stop", ["A01"]],
    "D01": ["Legacy Beta removal and rollback with matching saved receipts", ["@legacy"]],
    "D02": ["Real cache refusal, confirmed fallback and late LG Home after Root removal on webOS 6", ["@wam"]],
    "D03": ["Standalone pairing without Keymanager3 and webOS 5 ribbon retry on matching firmware", ["@old"]],
    "D04": ["C1 lease timeout during Home reconnect", ["@c1"]],
    "D05": ["G6-specific tuner sound", ["@g6"]],
    "C3-NR-REPORT": ["TV browser draft, readback of device, edition, versions, theme, language and privacy per #1342 without submission", ["N01"]],
    "C3-NR-REPORT-QR": ["Phone scan and same draft checks without submission", ["N01","@phone"]],
    "C3-ROOT-REPORT": ["TV browser draft, readback of device, edition, versions, theme, language and privacy per #1342 without submission", ["R01"]],
    "C3-ROOT-REPORT-QR": ["Phone scan and same draft checks without submission", ["R01","@phone"]]
  },
  "results": {
    "P01": ["passed", "RC3 catalog validation and authenticated Engine transition"],
    "P02": ["passed", "09:06–09:11 verified removal and stock Home"],
    "P03": ["passed", "09:17–09:19 mixed-pair compatibility"],
    "P04": ["passed", "09:17–09:19 marker status, installer and routing. Repeat synchronized broker on final pair"],
    "P05": ["passed", "09:21–09:22 published package hashes and Home"],
    "P06": ["reused", "06:06 browser evidence. Settings flow unchanged"],
    "@build": ["unavailable", "RC2 predates the new Home, Helper and catalog hashes. No matching full RC3 build yet."],
    "@feed": ["unavailable", "Private signed update and rollback feeds require verified candidate artifacts."],
    "@physical": ["unavailable", "Maintainer away. Network input cannot establish physical key or mains behavior."],
    "@audio": ["unavailable", "No local listener or AirPlay sender available."],
    "@phone": ["unavailable", "No phone available for optical QR scan."],
    "@legacy": ["unavailable", "No matching legacy Beta or interrupted pre-rename device state on C3."],
    "@wam": ["unavailable", "No affected webOS 6 removal or cache rejection state available."],
    "@old": ["unavailable", "No webOS 4 or 5 test slot available."],
    "@c1": ["unavailable", "No affected C1 available."],
    "@g6": ["unavailable", "No affected G6 available."],
    "A01": ["blocked", "@build required to verify Pinned archive, provenance, both resolutions, Helper and engine hashes, signing and recovery baseline"],
    "A02": ["blocked", "@build required to verify Frozen Windows installer storage estimates, WAM confirmation and rollback fixtures"],
    "A03": ["blocked", "@build required to verify Signed Android APK version, code and installer smoke on emulator"],
    "N01": ["blocked", "A01 and @feed required to verify Signed No-root upgrade with Supervisor from paired baseline, new Engine and stable Media Player Home"],
    "N02": ["blocked", "N01 and @physical required to verify Physical playback Home, Back, new press after app change, emergency triple press and explicit Start"],
    "N03": ["blocked", "N01 required to verify Live TV exit through LG cover (#1229), popup focus, dismissal and no stale reopen"],
    "N03A": ["blocked", "N01 and @audio required to verify Live TV and AirPlay sound isolation"],
    "N04": ["blocked", "N01 and @physical required to verify Standby, wake and first physical Home release"],
    "N05": ["blocked", "N01 and @physical required to verify AC restart and first Home during LG startup (#1264)"],
    "C3-NR-1232": ["blocked", "N01 required to verify Pinned Stop, software restart, panel Start, service, broker, installer, process and markers in one window"],
    "N06": ["blocked", "N01 and @feed required to verify Signed rollback after forward cases, prior versions, pairing, Home and idle receipts"],
    "N07": ["blocked", "A01 required to verify Frozen Desktop Restore, registered input cleanup, LG Home, supported removal and idle profiles"],
    "R01": ["blocked", "A01 and @feed required to verify Managed Root signed upgrade, Recovery, Updater, launcher, Home ownership and startup readback"],
    "R02": ["blocked", "R01 required to verify Screensaver Preview twice from full screen via Home, progress and Back (#1189)"],
    "R03": ["blocked", "R01 and @physical required to verify Active standby wake, first Home and Back without LG cover, slow controller health"],
    "R04": ["blocked", "R01 required to verify Explicit Off persists after reboot, LG routing then re-enable and verify Home"],
    "R05": ["blocked", "R01 and @physical required to verify Mains restart, single Home, release, Back, direction and volume, reader and recovery (#1341)"],
    "R06": ["blocked", "R01 and @feed required to verify Signed rollback after forward cases, prior routing, recovery and no pending transaction"],
    "H01": ["blocked", "A01 required to verify Private signed Root Setup, Chooser, links, updater and restart after Setup removal"],
    "H02": ["blocked", "H01 required to verify Launcher removal retires owned links only, full removal leaves LG and manager working"],
    "H03": ["blocked", "A01 required to verify Private standalone No-root Setup, package permissions, fresh pairing, Start, Home and Stop"],
    "D01": ["blocked", "@legacy required to verify Legacy Beta removal and rollback with matching saved receipts"],
    "D02": ["blocked", "@wam required to verify Real cache refusal, confirmed fallback and late LG Home after Root removal on webOS 6"],
    "D03": ["blocked", "@old required to verify Standalone pairing without Keymanager3 and webOS 5 ribbon retry on matching firmware"],
    "D04": ["blocked", "@c1 required to verify C1 lease timeout during Home reconnect"],
    "D05": ["blocked", "@g6 required to verify G6-specific tuner sound"],
    "C3-NR-REPORT": ["blocked", "N01 required to verify TV browser draft, readback of device, edition, versions, theme, language and privacy per #1342 without submission"],
    "C3-NR-REPORT-QR": ["blocked", "N01 and @phone required to verify Phone scan and same draft checks without submission"],
    "C3-ROOT-REPORT": ["blocked", "R01 required to verify TV browser draft, readback of device, edition, versions, theme, language and privacy per #1342 without submission"],
    "C3-ROOT-REPORT-QR": ["blocked", "R01 and @phone required to verify Phone scan and same draft checks without submission"]
  }
}
```

## RC1 and test correction, 2026-12-31 UTC

- 06:40:39. Integration Tests passed on 987afe6a, as did Windows. Frozen SHA 44b9f53d8e62074328ce765eeec0a2aeba7d99c1 passed check-rc-qa including both Root presentation paths and a fresh check-pair-workspace (seven relay sequences, 25 bootstrap checks and offline signed transition). Both PR workflows passed again at freeze.
- 06:41:32–06:58:15. [RC1 attempt 1](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/52917659726) failed. Four desktop platforms, Android including emulator, Homebrew, both HEIC jobs, runtime shards and themes passed. All 14 downloaded catalog hashes matched. [Browser core](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/52917659726/job/163830899368) expected Close after Advanced with Developer hidden. The new Report tab correctly received focus. Browser, platform and full-release summaries propagated the same failure.
- 06:53–06:56. Reproduced locally, then checked Advanced → Report → Close for Root SSH and missing connection in [#1373](https://github.com/Razdva122/clean-your-tv-lg-webos/pull/1373). The corrected test and all nine subsequent workflow commands passed locally. No product changes. Review of the five added lines confirmed all previous visibility, focus and service checks remain. No other independent failures in the completed run.
- 06:59. Exit inventory against the original 36 cases above remains six preliminary passes, no failed device cases or reused rows, 30 blocked, zero deferrals and zero independent untested. One separate CI failure corrected locally. No eligible pin or signed catalog. Retain the C3 baseline and carry forward preliminary evidence because only tests/renewal-ui.cjs changed. The test is a release input, so a failed-job retry cannot validate this fix. Repeat the two required dispatch checks on the new frozen source and use one replacement run.

## RC2, 2026-12-31 UTC

- 07:00–07:01. Frozen source 5cd70902d3fd1e48b08ba189a3cfadab23f67c1b, 32 PRs and 23 linked issues. Mandatory clean workspace passed with seven relay sequences, 25 checks and signed offline round trip. Both Root Back replay and pre-dispatch inventory passed.
- 07:01:04–07:19:50. [Full RC2 run 52920096809 attempt 1](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/52920096809), 24 successes, five conditional skips. Browser core passed at 07:13:30. Native macos-15 started at 07:11:44 after 10m04s in queue on the direct route. Pin 87b36537. Branch Tests and Windows passed before and after the pin.
- A01. [Private signing](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/52922650693) at 07:20:38–07:21:43 with publication skipped. Verified archive SHA-256 06b423762f94201bce72ebfb9fa3a82d584cac556bf5a38c7ec0761a12d9f5ef, signature, current pin and all four generation 2 variants by 07:26. Engine SHA-256 matched preflight. All 14 catalog hashes matched. The signed Helper matched P03 byte for byte. Verified all 473 embedded entries in each Mac ARM64 installer and identical Home at both resolutions and Helper across CLI, Desktop and signed data by 07:35. CLI 0.34.0 SHA-256 eade6ee5874766aaa8489aa9388d1079f12f57f2d34268239b7e2c96ecbdc72b, desktop ZIP 84a6355905699bf0ebd3503ab4d02db18bc1c3a2697593a5467741137b7ebebf.
- A02. [Windows](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/52920096809/job/163838115937) ran 2,286 host tests including shared storage estimates, cache-only consent and recovery fixtures. Frozen console encoding and desktop payload, runtime and smoke checks passed.
- A03. Signed Android preview 0.31.0 code 70 SHA-256 c781aa2213ceb35a4605a2c3bdb358ea8bfef90ca1f74970fad9c17da9a4df70, certificate pin, source metadata and 473 payload hashes verified. [API 35 emulator](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/52920096809/job/163840324145) passed both editions, Python bridge and recovery.
- 07:36. Project C3 at LG Home, both profiles idle. Published Home 1.29.6 and Helper 0.11.31 present with live unblocked controller, saved network remote working. System Updater absent. N01 requires the selected CLI to provision the supervisor once on this same pair before private QA. Preserve the existing pairing, no offer window until the live update case.
- 07:37. Provisioned System Updater 1.2.13 using pinned ARM64 CLI enable-system-updates. Exit 0. An initial unbound host probe used legacy app IDs, misreported stopped and rejected app metadata. Discarded that probe. With clean Desktop identity bindings the original pair remained, both profiles were idle, the controller was running on both samples, no blocked marker. Service still reported unknown. Read-only check_device admitted the verified v1.40.0 offer. No offer staged or applied. No physical input required for preparation.

### QA handoff

The pre-dispatch block is historical. A01, A02 and A03 passed on RC2 as detailed above. The generation 2 signed catalog is now available. Of the original 36 cases, 6 preliminary and 3 artifact cases passed. All 27 final TV or model-specific cases remain open. No deferrals or final acceptance. The independent generation 1 Desktop Root update needs its matching catalog. Never present the generation 2 catalog to that installation.

Start N01 on the paired C3 with the signed artifact above. Record current layout, preferences, routing and language before opening the five-minute private window. Use [the supported QA procedure](../development/PACKAGE-IDENTITY-MIGRATION.md#verify-an-unpublished-pair-on-the-project-tv). Complete C3-NR-1232 with the new Home before rollback, plus reporting, exit and physical cases. Preserve the forward state until all reachable observations are recorded. Reconcile all original IDs on each state change. No signed update, rollback, cold boot, wake, audio, phone or physical remote acceptance follows from this handoff.

## C3 live QA, 2026-12-31 UTC

Handoff 07:43:39. [Original plan](#selected-final-cases-and-pre-dispatch-inventory) and [RC2 evidence](#rc2-2026-12-31-utc). All observations below are on OLED55C3RLA, firmware 43.21.71, SDK 11.2.0, macOS ARM64, saved Root SSH, CLI 0.34.0 and installer bindings from the pinned source. Build 52920096809 attempt 1. Network remote unless explicitly noted. Physical remote model unknown.

- 07:44–07:48 N01 passed. Published Home 1.29.6 and Helper 0.11.31, Supervisor 1.2.13. Media Player → one Home → LG → stable CYTV at 3.842 s. Russian Classic layout, five columns, automatic clock, Home enabled and retain source off. Verified generation 2 signature, selected exact 5cd70902 and build in Home and confirmed the update. Transaction preparing → installing → verifying → complete, current v1.40.0. Closed the private offer after completion. FHD Home 1.30.0 SHA-256 db5c5a22c44ce2a2c6912f84174136475c4f2cd94d949b71d438730c5d6e9d68, Helper 0.11.32 e95f511d8c6dfd12c1030e0a8ae9901763ada7ea0676c6d04e375a402f9c4e52, active Engine 2.0.4 archive matched the signed SHA-256 above. Same visible layout, tile order, language, clock and switches. Controller running, idle profiles. Network Home from Media Player reached the popup in 0.945 s, stable after one second. Back dismissed it to LG.
- 07:50–07:54 [C3-NR-1232](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/1232#issuecomment-8248219252). Original false stopped indication did not recur. Ordinary installer Stop persisted across restart (uptime 6781.83 → 32.46 s, unique marker gone). Installer and panel showed stopped. PID absent, Stop marker present, no watchdog. Service returned running=null and blocked=false even with the Stop marker. Explicit Start from the panel succeeded without fresh pairing. Refreshed at 07:53:29.430. Installer running at 07:53:28.934 and 07:53:30.266. Service reply at 07:53:30.084 had running=null, blocked=false. PID present, both markers absent, saved PID matched the controller. Panel diagnostics recorded a rejected Helper call (-1), successful Start and independent Home broker enabled=true. UI showed active control. Unknown handling passed. Service visibility error unconfirmed and blocked flag disagreement remains open.
- 07:55–07:56 N03 passed for network input. Initial overlay prevented a clean start. Dismissed with Back and confirmed tuner alone for 12 seconds. From Live TV one network Home → LG at 0.315 s → single CYTV popup at 0.917 s, stable after a second. Back dismissed the focused popup by 0.309 s. LG and tuner cards remained with LG in front. No stale popup over 12 s. Separate post-restart Media Player Home reached CYTV in 0.923 s.
- 07:56–08:00 C3-NR-REPORT. TV browser opened GitHub sign-in. No credentials entered and no issue submitted. Twice decoded the rendered QR locally from temporary GRAPHIC frames, including after returning from the browser. The repository and issue creation path were correct. Model, firmware, SDK, edition, Home, Classic built-in and ru matched. No sensitive fields. Helper showed unknown despite installed 0.11.32. Both signed Home resolutions target the correct Helper ID. Unknown is the documented missing-data fallback. TV browser form comparison needs an authenticated browser. Local decoding does not verify physical phone scanning.
- Before rollback all accessible forward observations had been taken. No physical remote operator, phone scan, listener, sender or mains access. N02, N03A, N04 and N05 remain open on the forward pair. A subsequent run for those cases must restore that exact update state. No approvals for deferral inferred.
- 08:02–08:05 N06 failed first Home. Recovery reached rolled-back, original Home 1.29.6 and Helper 0.11.31, same paired layout, language, clock and switches. Both profiles idle. First network HOME after a second in Media Player went to LG at 0.311 s, then LG and tuner cards. No popup in 12 s despite a running controller. To distinguish broken pairing from a timing issue, waited five seconds in Media Player. Popup at 0.929 s, stable, no pairing request. Back dismissed by 0.334 s. This does not erase the first miss or prove its cause.
- 08:05–08:09 N07 passed. Full input list changed from registered to absent after pinned CLI Restore. Controller stopped with Stop marker. Media Player → LG in 0.286 s, stable. Supported removal required restart. Uptime 995.55 → 33.29 s and marker gone. Continued the existing request through Recovery to verified completion, matching clean receipt, private cleanup verified, idle profiles, no project apps or hooks. Home stable at LG after 0.307 s.
- 08:11–08:22 H01 local lifecycle passed with catalog-pinned Root Setup 1.0.7. Package manager terminal 30. The generic file reader rejected a large nested member after install. Independent read-only archive hash comparison confirmed 213/213 on-device app files without reinstalling. Setup and bootstrap completed, Chooser selected CYTV, Media Player → stable Root popup at 4.696 s. Back returned to Media Player. Removed only Setup (31), reboot verified 566.30 → 32.68 s and marker gone. Home and Ribbon 0.34.3, screensaver 0.0.8, updater 1.2.13 and executable links 50/52 remained. First post-boot popup had no foreground CARD. Network Back left no foreground windows in two APIs, no cpcover, two black GRAPHIC frames. Video and physical panel unknown. Opening Media Player restored a CARD. Network HOME then showed the Root popup after 318 ms, stable at 1526 ms. Desktop read-only recovery integrity true. Public update information unavailable. Local Recovery correctly showed no prior update and disabled rollback. Public feed availability remains unverified.
- 08:20–08:21 C3-ROOT-REPORT supplemental generation 2 observation. QR locally decoded all expected fields including Root Home 0.34.3 and Helper N/A. TV browser went to GitHub sign-in. No submission.
- 08:22–08:26 H02 supported removal. Selected LG in Home Chooser, verified LG at 0.753 s. CLI removal needed reboot. Uptime 393.89 → 32.58 s and marker gone. Same Recovery request completed. Verified clean and private cleanup, project apps and links absent, profiles idle, Chooser retained, LG at 0.340 s stable. Separate removal of an active managed launcher outside supported cleanup remains untested.
- 08:26–08:37 H03 failed immediate Home. Standalone Setup 1.0.9 and same Home and Helper hashes as N01. Private package manager terminal 30 for each, 8/8, 163/163 and 85/85 static files matched. Checklist 0/2 → 1/2 → 2/2. Confirmed first pairing with the existing paired network remote after checking the focused button and the originating app. No key transfer. Controller logged worker ready with Home enabled and registration. First network HOME on confirmed Media Player reached LG only and timed out at 12 s. Controller saw Media Player then LG 323 ms later and did not log a launch. Control with five seconds on Media Player reached stable CYTV at 0.658 s, with a matching launch event. No causal timing threshold inferred. Native script 0644, relay 0755, state 0770. Stop removed input and LG stayed after 0.300 s. Panel Start succeeded without new pairing. Independent status samples reproduced the Stop marker discrepancy and active unknown service result from #1232. Automated QR comparison identified only the Helper field mismatch. Stopped the standalone pair, verified input absent and removed only the three unsupervised test IPKs (31 each). Stock Home at 0.320 s. Verified current clean receipt, no hooks, no conflicting apps and idle profiles before Desktop.
- 08:37–08:39 R01 partial. Fresh pinned CLI Desktop Root install exited 0 with verified completion. Home and Ribbon 0.34.3, Updater 0.6.22, screensaver 0.0.8, hooks 50 and 51. Guardian and Home enabled, journal present, recovery integrity true and profiles idle. R01 and R06 require a previous Desktop installation and signed generation 1 three-component offer. The available root-candidate-feeds.py clean_pair_qa path signs the generation 2 catalog. No cross-generation substitution or signed Desktop rollback.
- 08:40–08:42 R02 on fresh Desktop. Media Player → network Home popup at 1.067 s and stable at 2.070 s. Preview opened a full-screen clock twice with Media Player, Home and screensaver layers. One Back each time returned focus to Preview. Delayed captures missed the transient progress indicator.
- 08:42 C3-ROOT-REPORT-QR. Local scan of Desktop Root draft matched all checked fields including Helper N/A. No physical phone. Same browser route requires GitHub authentication as observed on this Home version at 08:20.
- 08:43–08:48 R04 on fresh Desktop. Explicit Off, guardian and Home both false before and after software restart (uptime 1311.04 → 33.59 s, unique marker gone). Media Player → LG in 0.303 s, LG remained in front after four seconds. Reopened Root settings, explicitly enabled Home, verified both flags true, recovery integrity and idle operation. Media Player → network Home → Root popup at 1.279 s and stable at 2.287 s. Back returned to Media Player.
- 08:49–08:52 R03 and R05 supplemental #1341. Active Media Player, verified paired identity and idle operations. SSAP Off → Active Standby. Limited broadcast failed, used directed local Wake-on-LAN and verified the returning identity. Uptime 192.87 → 43.25 s means a new boot despite continuous mains. Only LG cpcover and Root popup visible. First network Back removed both and left LG Home alone. First network Home from Media Player reached the Root popup at 1.125 s and stable at 2.288 s. Right changed focus, Left and Back restored Media Player. Guardian, Home and recovery integrity true and operation idle. Same-boot standby still needs a shorter wake interval.
- 08:52–08:54 R03 short interval. Confirmed Active Standby after three seconds. SSAP Power On returned service not found. Directed Wake-on-LAN restored Active, with paired identity verified. Uptime 141.90 → 39.66 s. Same cover and popup, first network Back again left only LG Home. Settled CLI confirmed active guardian, Home enabled, journal, recovery integrity and idle operation. Left C3 on Desktop Root. No power setting changed.

### Exit reconciliation, 08:54 UTC

All 36 [selected IDs](#selected-final-cases-and-pre-dispatch-inventory) are accounted for. The JSON above records the historic pre-dispatch gate. This is the live inventory for RC2, **not acceptance**. The Desktop observations on fresh installation cannot verify behavior across a signed upgrade.

| Disposition | Cases | Evidence or missing dependency |
| --- | --- | --- |
| Passed (9) | P01–P06, A01–A03 | Preliminary and RC2 audit sections above. |
| Passed (4) | N01, N03, C3-NR-1232, N07 | Pinned update, tuner exit, unknown handling and cleanup above. The Helper stop flag disagreement is a separate finding. |
| Passed (3) | H01, R02, R04 | Local Setup lifecycle and fresh Desktop observations above. R02 progress text covered by browser-core tests/screensaver-settings-ui.cjs with delayed replies only. Actual transient text on C3 unconfirmed. |
| Failed (2) | N06, H03 | First network Home missed in both configurations. Waiting longer on a new start succeeded. Preserve both failures for investigation. |
| Blocked (4) | N02, N03A, N04, N05 | Physical Magic Remote playback, key release and triple press unavailable, no listener and AirPlay sender, no physical standby key or mains control. Network Home and software restart do not exercise those paths. |
| Blocked (4) | R01, R03, R05, R06 | Missing signed generation 1 transition and rollback. R03 lacks same-boot wake and physical input. R05 lacks AC interruption, physical release and volume evidence. Network cover checks above passed. |
| Blocked (1) | H02 | Supported cleanup passed. Isolated loss of the active launcher requires out-of-band package deletion outside the supported removal authorization. |
| Blocked (5) | D01–D05 | Respectively no matching legacy receipt, affected webOS 6 cache state, webOS 4/5 hardware, affected C1 or G6. |
| Blocked (4) | C3-NR-REPORT, C3-ROOT-REPORT, C3-NR-REPORT-QR, C3-ROOT-REPORT-QR | Sign-in prevents editable TV draft inspection. No physical phone for optical checks. Local QR results above. |

Totals: 16 observed passes within the stated scope, 2 failures, 18 blocked with partial evidence where available, 0 additional cases by reuse, 0 approved deferrals and 0 independent untested cases on available inputs. Keep acceptance open for the two routing failures, Helper marker disagreement, unavailable Helper version, first Back without a CARD, progress visibility and outstanding dependencies. No release or fix batch authorized by these counts.

## RC3 fix batch, 2026-12-31 UTC

Handoff 09:01:49 UTC. The RC2 exit reconciliation above permits a batch.
N06 ran the published 0.11.31, H03 ran 0.11.32. The 323 ms and 1 s
transitions both missed in an offline replay with an empty saved list and
pending catalog. This reproduces a failure mode, not proof of the C3 cause.
The new controller recognizes the built-in Media Player before inventory
returns. No change to physical Back, emergency Stop or dismissal protection.
A service unable to inspect the directory must report unknown marker state,
not verified absence. Preserve boot logic. Both reproductions failed before
the changes and passed afterwards. 327 controller and panel tests passed.

09:06 UTC. The candidate Helper archive changed to a3ec8efffe024de1164adbd6a53c1b53b02f8c0c296fe7d8a404b1e42eb461d5.
Repeat P02–P05 because the previous compatibility record binds different bytes.
C3 has idle Desktop Root, recovery integrity and guardian verified. Use supported
removal, then the authenticated v1.39.0 baseline. Inspect the old Helper separately
before attributing any N06 change to the new package.

- 09:06–09:11 P02. Same C3, firmware, SDK, macOS and remote as RC2.
  Root uninstall, restart-required, software restart 883.81 → 32.12 s,
  marker gone. Noninteractive Recover refused confirmation. Interactively
  continued the existing request to matching current verified-clean and
  private cleanup. No conflicting packages or hooks, both profiles idle.
  Media Player → LG in 270 ms, stable at 1530 ms.
- 09:11–09:15 P03 baseline with published CLI 0.33.0. Installed the original
  pair, approved the verified Helper request with the paired network remote.
  No apps.json. Observed the first miss even 30 s after startup. Network Back
  closed the popup, Media Player alone for one second, HOME 1.578 s after
  Back reached only LG in 12 s. Controller saw player then LG 1310 ms later.
  Outside the seven-second dismissal guard, an even faster 351 ms transition
  generated return-after-exit and stable Home. Catalog latency alone cannot
  explain this. Separate direct Back over LG from tile dismissal in the new
  pair. Two new direct Back regressions failed before the change, then all
  392 routing, window and bridge tests passed. The published pair remains
  immutable. Check its first Home independently of deliberate rapid reentry.
  The intermediate Helper archive above was never installed. The new
  dismissal handling supersedes it before the mixed compatibility probe.
- 09:17–09:19 P03/P04. Verified 191 and 96 static files on the old pair.
  Ordinary Stop reproduced the marker discrepancy. Helper-only installation
  terminal 30, same file counts matched. Archive 185293cd894cc15c0b50f76aa37df0202405ea28f03e7935fff73d351e562ad6.
  Start retained pairing, network Home from Media Player stable at 2.081 s
  (first 1.050 s). Stop returned LG in 291 ms. Both stopped samples had a
  Stop marker and no PID, running sample had PID alone. Service returned
  null for both fields. Installer confirmed each state before and after.
  Before full dispatch test rapid reentry with both new packages because
  the new direct Back signal requires the new Home. Restore published pair
  for P05 and the selected signed transition.

- 09:19–09:21 rapid reentry. Root packaging rejected a changed Back marker.
  Updated the substitution to retain the same Root back() call. Preliminary
  Home d7e6ec9594e67803498a033bb08b48b4c4e8e6d04a8d7d4b6c95430fdc5db2bf and
  Helper 218724f571a9b8c312f07883ebe97e232286700b6d55953c31bdb7d1d08c7f56,
  287 static files matched. First network Home from Media Player reached
  popup in 2.330 s. Next Home presses 915 and 1529 ms after direct Back
  both reached stable CYTV in 829 and 917 ms. Controller logged both returns.
- 09:21–09:22 P05. Stopped the probe and restored original packages (30 each).
  All static files matched, Start retained pairing, Home reached CYTV at
  2.295 s and stable at 3.324 s. No signed acceptance implied.
- 09:22–09:23 P01. Both Helper transition checks, both catalogs, all four
  packages and authenticated Engine transition passed. Both engine digests
  match RC2. Reviewed Home and recovery instructions. No new controls or
  prerequisites, localized guides unchanged. Updated English release notes.
  Final cases require the new pinned build. N06 must distinguish the first
  post-rollback Home from rapid reentry on the old pair. Its seven-second
  protection cannot be changed by installing a newer package and removing it.
- 09:23–09:39:27 [#1375](https://github.com/Razdva122/clean-your-tv-lg-webos/pull/1375)
  CI passed and the batch merged. The automated candidate refresh correctly
  rejected the prior RC2 pin on 120333aa. Recollected 33 PRs and 24 issues.
  At 09:41–09:43 the frozen source 78ba8eb7cbdb5b4c1a9b6534f997f07e10bf33c7
  removed that pin. README against main and four setup tests, two guardian
  checks, offline pair workspace and all 36 inventory dispositions passed.
  Candidate refresh and integration checks succeeded on that source.
- 09:43:34–10:02 UTC [RC3 attempt 1](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/52941863897/attempts/1).
  GitHub cancelled the unassigned macOS ARM64 job after 15 min. The other
  selected jobs succeeded. 10:02:51–10:19:45 UTC [attempt 2](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/52941863897/attempts/2)
  retried ARM64 only and passed. Verified pin 52941863897:2 at 10:21.
  Device work paused by maintainer. Prepare offline only until resumed.

### RC3 offline audit and device hold

- A01 passed. [Private signing](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/52947159863)
  10:21:26–10:22:46 UTC, publish and post-release jobs skipped. Archive SHA-256
  1fe0f0708afbf8605aa7265ad71ef8895ae04b611cc95b0ea03a1833fb562e3b.
  At 10:26 the offline pair verifier checked the signature, selected pin and
  all four generation 2 variants. Engine 2.0.4 matched P01. Home FHD and
  Helper matched the rapid reentry probe exactly. HD Home SHA-256
  f0fb0917cc586767cda1f4e61385e86a9f1ff6ab02a6f99adbe5ea9a02c15360.
  Both catalogs and all 14 pinned digests matched. At 10:31 verified 473
  embedded files each for macOS ARM64 CLI and Desktop, including identical
  signed Home at both resolutions and Helper. CLI SHA-256
  d21f660555370704dd0913703b2fd5e8974094360c1a0bce6070cc7354647b63.
  Desktop package SHA-256 7be1ddeafa2e04ae29213b35f96c34a472f8e625b0a678b1174a82f2927542b3.
- A02 passed in [Windows build](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/52941863897/job/163910040904)
  and frozen installer CI. A03 passed, signed Android 0.31.0 code 70,
  SHA-256 f177754ae0c138708250bcac97271ca0d6503f870af5c3c844b1168be39c56da.
  Certificate, build source and 473 payload hashes verified locally.
  [Emulator smoke](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/52941863897/job/163911859177) passed.
- The pre-dispatch inventory above is historical. Through 10:31 UTC,
  8 preliminary or artifact passes and 1 reused observation. All 27 final
  TV and model cases remain open. No approved deferrals or final acceptance.
  The maintainer paused TV use during the ARM64 retry. No RC3 update window
  opened. No new TV reads or commands after the pause. Revalidate the paired
  baseline when resumed. Check Supervisor availability before N01. Retain the
  original N06 and H03 misses until independently retested. Compare installer,
  service, broker and markers for [#1232](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/1232#issuecomment-8251272068).
  Unknown is distinct from verified marker absence. Physical actions and
  generation 1 feed requirements remain separate.

## RC3 live QA, 2026-12-31 UTC

11:01:17 handoff. [Selected cases](#selected-final-cases-and-pre-dispatch-inventory)
and [offline proof](#rc3-offline-audit-and-device-hold). Use 52941863897:2.
RC2 had different Home, Helper, and Root installer bytes. Recheck N01, #1232,
rapid reentry, N06 and H03 on the selected pair. No Supervisor on the restored
Home 1.29.6 / Helper 0.11.31. Controller running on both samples, no markers.
Provision only the missing Supervisor from RC3 for the signed transition.
- LG OLED55C3RLA, 43.21.71, SDK 11.2.0, macOS ARM64 CLI 0.34.0,
  saved Root SSH, paired network remote. Physical remote not used.
  11:02–11:07 N01. Supervisor 1.2.13 provisioned through enable-system-updates.
  Baseline Media Player Home reached CYTV at 4.329 s. Matched RC3 source and run
  in the five-minute signed offer. Confirmed update on TV. Engine completion
  preceded package replacement, so discarded the early file comparison.
  Observed preparing, backed-up, verifying and complete on the package
  transaction at 11:06:39. All 191 Home and 96 Helper static files matched
  the signed FHD pair. Offer closed. Same Russian five-column layout, order,
  clock, Home enabled and retain source off. Controller running. Direct Back
  to Media Player then HOME 1.013 s and 1.487 s after Back reached popup at
  0.832 s and 0.850 s, stable after another second each. Both launches logged.
- 11:08 C3-NR-REPORT and QR. Local QR matched model, firmware, SDK, edition,
  Home, Classic built-in and ru. Helper unknown despite 0.11.32 installed.
  Verified exact fallback, no extra fields. GitHub sign-in blocked TV draft.
  No submission. No phone for optical confirmation.
- 11:09 N03. First tuner attempt stopped before input while layers changed.
  Once tuner alone, one network Home reached LG at 0.275 s and a stable
  popup at 0.804 s. Returned to Report settings. Back restored grid/settings
  focus, next Back dismissed the popup in 0.279 s. LG remained in front
  of tuner, no stale reopen for 12 s. No tuned channels for listening.
- 11:10–11:13 C3-NR-1232. Ordinary Stop, PID absent and Stop marker only.
  Software restart verified by uptime 7373.66 → 32.63 s and unique marker
  gone. Stop persisted with the same markers, installer stopped both sides
  of the service call. Helper panel showed stopped. Explicit Start with
  saved choice succeeded without new pairing. At 11:12:38.071 installer
  running. Panel refresh at 11:12:38.108 UTC. Sample from 11:12:38.108 to
  11:12:39.087 confirmed installer running twice, PID present and neither
  marker. Direct service returned running=null and blocked=null on both
  sides of restart and after Start. Panel reported Helper call rejected
  (-1), start_request success, independent Home enabled=true, control
  active. No false stopped or unblocked claim. No claim of marker visibility.
- 11:14 N02 supplemental. Verified browser tile focus before selecting.
  Browser alone after handoff. New network HOME reached popup at 1.413 s,
  stable at 2.670 s. Physical playback/hold/triple press remain distinct.
  No mechanical actuator, listener, sender, phone scan or mains control.
  Run N04 network observation before rollback as wake behavior can change
  when entering Home via the new dismissal path.
- 11:15–11:16 N04 network. Verified Media Player, no cleaning warning,
  idle profiles. Network Off → Active Standby → directed Wake-on-LAN.
  Same boot (276.65 → 348.64 s). Popup and active Helper after wake.
  First network HOME 762 ms after Back with Media Player alone reached
  stable popup at 810 ms. No physical key release evidence.
- Forward-state exit review. N01, N03, C3-NR-1232 observed. N02/N04 network
  observations above, physical actions unavailable. N03A lacks listener,
  sender and tuned channels. N05 lacks AC control. Report TV and phone
  blockers above. No other accessible signed forward checks before N06.
  RC2 failure requires first press on the actual RC3 rollback path.
- 11:17–11:20 N06 FAILED. Update center showed completion but public
  update information unavailable. Selected Recovery and confirmed previous
  system. Rolling-back → verifying-rollback → rolled-back at 11:19:12.
  Published Home 1.29.6 and Helper 0.11.31 matched 191 + 96 original files.
  Same layout, settings, language and switches, both profiles idle. First
  network Home from verified Media Player (one second dwell, 1.546 s after
  Back) reached LG at 0.279 s and timed out at 12 s. Live controller saw
  player then LG 1321 ms later with no return event. Later control from Media
  Player reached CYTV at 1.075 s, stable at 2.297 s without pairing again.
  Consistent with prior dismissal guard. Do not patch the rollback archive
  or count a later retry as a first-press pass.
- N07 requires the RC3 installer Restore and removal to clear the managed pair
  before the independent H03 standalone case. No further reachable checks
  require the rolled-back state. Keep signed rollback failure open.
- 11:20–11:25 N07. CLI Restore succeeded, registered input 1 → 0, stock
  Home from player stable at 269 ms plus dwell. No-root uninstall required
  Root access (exit 2). Supported Root removal, restart-required, uptime
  727.54 → 31.93 s, unique marker gone, interactive Recovery completed.
  Both profiles idle, current verified-clean and private cleanup confirmed,
  no packages or hooks. Stable LG Home again (272 ms plus dwell).
- 11:25–11:31 H03. Private Setup 1.0.9, Home 1.30.0 and Helper 0.11.32,
  terminal 30 each, 9/9, 191/191 and 96/96 files matched. Home read channel
  closed after install, verified separately without reinstall. Checklist
  0/2 → 1/2 → 2/2. Open Helper, confirmed fresh LG pairing via existing
  network remote, worker ready. First HOME 617 ms after Back with Media
  Player alone, LG at 321 ms then CYTV at 921 ms stable another second.
  Controller saw player then LG 289 ms later, return-after-exit after 1 ms
  then launch. RC2 missed at 323 ms between apps. native.js/relay/state
  modes 644/755/770. Stop removed input, stock Home from player 266 ms.
  Panel Start reused choice, both installer samples running, PID, no
  markers and one registered input. Final Stop confirmed twice, input gone.
  Removed only standalone test packages (31 each), no hooks or pending
  profiles, clean receipt preserved. H01 requires changed Root Setup 1.0.7
  and bundled Home. Check Setup removal and persistent startup before H02.
- 11:31–11:36 H01. LG stable at 289 ms plus dwell after H03.
  Installed catalog-pinned Root Setup 1.0.7 (terminal 30). Generic reader
  rejected a nested member after install. Independent archive comparison
  matched 214 files without reinstall. Installer and bootstrap complete,
  links 50 and 52 executable, profiles idle. Selected Clean Your TV Home
  in Home Chooser. Media Player → stable Root popup at 4.588 s plus dwell,
  no cpcover. Back left Media Player alone. Removed only Setup (31).
- 11:37–11:39 H01 restart 848.29 → 37.69 s, unique marker gone. Home and
  Ribbon 0.34.3, screensaver 0.0.8, updater 1.2.13, links 50/52 and complete
  bootstrap retained. First popup alone without CARD. First Back reproduced
  RC2 empty foreground in two APIs, no cpcover, two black GRAPHIC frames.
  Panel and video unknown. Opened Media Player to restore a CARD. HOME
  reached stable Root popup at 291 ms plus dwell. Recovery integrity true,
  idle. H02 requires supported cleanup of this install before Desktop tests.
  No separate removal of active managed launcher outside supported workflow.
- 11:39–11:43 H02 supported removal. Chooser switched to LG, stable stock
  Home at 626 ms plus dwell. CLI requested restart. Uptime 232.08 → 32.68 s,
  marker gone. Interactive Recovery verified complete cleanup. Current
  verified-clean, private cleanup confirmed, idle profiles, Chooser retained,
  no project apps or startup hooks, LG at 270 ms plus dwell.
- Desktop Root uses different startup links and Updater. RC3 differs from
  RC2 in the embedded Root Home ribbon companion app.js. Exercise the new
  pinned Desktop Root package for Home, Preview, routing switch and wake.
  Same missing generation 1 three-component signed offer as RC2 prevents
  R01/R06. Do not mix catalog generations or claim upgrade coverage.
- 11:43–11:45 R01 partial. Frozen Desktop CLI fresh Root install exit 0.
  Home and Ribbon 0.34.3, screensaver 0.0.8, Updater 0.6.22, hooks 50/51.
  Controller active, journal, recovery integrity and Home true, idle.
- 11:45–11:46 R02. From full-screen Media Player, network Home reached Root
  popup in 1.074 s, stable at 2.295 s. Opened Preview twice. Early GRAPHIC
  captures confirmed the opening progress text on C3 both times. Full-screen
  clock twice and one Back each restored focus to Preview.
- 11:46–11:47 C3-ROOT-REPORT and QR. Local QR matched model, firmware, SDK,
  Root, Home version, Helper N/A, theme and language. Open form reached
  GitHub sign-in. No submission. No phone for independent optical scan.
- 11:47 R04. Explicit Off opened LG and CLI confirmed guardian inactive,
  Home disabled, journal and recovery integrity true and no pending operation.
  Restart 451.21 → 32.36 s, marker gone. Same inactive flags persisted.
  LG from player at 266 ms plus dwell. Re-enabled through Root Home settings,
  CLI confirmed both active, journal, recovery integrity and idle operation.
  Player → stable Root popup at 1.323 s plus dwell, Back returned to player.
  R03/R05 need first Back and Home on wake with the new Root package.
- 11:51–11:53 R03 and R05 supplemental. Media Player, idle profiles and
  no cleaning warning. Network Off, Active Standby, directed Wake-on-LAN,
  same boot (152.28 → 214.73 s). LG cpcover then Root popup over cpcover.
  First network Back removed both and left LG Home alone. First network
  HOME from player reached Root at 562 ms, stable at 1780 ms, no cpcover.
  Right moved focus, Left and Back restored player. Settled CLI confirmed
  guardian, Home, journal, recovery integrity and idle operation. Both
  profiles idle. Left Desktop Root active on C3. No physical input inferred.
- Live window 11:01:17–11:53 UTC, about 52 minutes, including restart waits.
  [#1232 evidence](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/1232#issuecomment-8252806517)
  remains awaiting release. Live test about three minutes within this window.
  Separate analysis and implementation durations unknown. No user wait in
  the live window.

### RC3 exit reconciliation

All 36 [selected cases](#selected-final-cases-and-pre-dispatch-inventory)
retain their original scope. The historical JSON is the pre-dispatch record.
The following results apply to 52941863897:2. Acceptance remains open.

| Result | IDs | Scope and dependencies |
| --- | --- | --- |
| Observed pass (8) | P01–P05, A01–A03 | RC3 preliminary work and pinned artifact audit above. |
| Reused (1) | P06 | Unchanged preliminary settings evidence as recorded above. |
| Observed pass (8) | N01, N03, C3-NR-1232, N07, H01, H03, R02, R04 | Signed No-root, standalone lifecycle and fresh Desktop checks above. H01 covers persistence. First Back without an underlying CARD remains a separate finding. R02 and R04 do not establish upgrade behavior. |
| Failed (1) | N06 | Original pair restored, first Home missed. Later success does not resolve it. |
| Blocked (4) | N02, N03A, N04, N05 | No physical playback keys, triple press or release, listener, tuned channels, AirPlay sender or mains control. Network checks above. |
| Blocked (4) | R01, R03, R05, R06 | Missing signed generation 1 baseline transition and rollback. Physical release, volume and mains unavailable. Wake observations above. |
| Blocked (1) | H02 | Supported cleanup passed. Isolated loss requires removing the active managed launcher outside supported cleanup. |
| Blocked (5) | D01–D05 | No matching legacy receipt, affected webOS 6 cache state, old webOS 4/5 device, C1 or G6 respectively. |
| Blocked (4) | C3-NR-REPORT, C3-ROOT-REPORT, C3-NR-REPORT-QR, C3-ROOT-REPORT-QR | Sign-in prevents editable TV draft checks. No phone for optical scans. Local decoding above. |

16 observed passes, one reused, one failure, 18 blocked, zero approved
deferrals and zero independent untested cases on available inputs. Do not
publish on this evidence. Preserve the rollback miss, unknown Helper version,
service visibility limit and empty foreground observation for follow-up.

### Maintainer decision, 11:56 UTC

For 1.40.0 the maintainer accepts the empty GRAPHIC layer after first Back
when Root starts without an underlying CARD (H01). Leave that behavior
unchanged until the planned routing rework. It does not block this release.
The observation stays in the record. No selected case was removed or
deferred. This decision does not cover the N06 rollback miss or other gaps.

### Desktop Root admission review, 2026-12-31 UTC

12:03:24 handoff. The maintainer accepts N06 for 1.40.0 as an old-version
limitation. Retain the failed result. The original published pair also
missed this rapid Home before the upgrade (P03). No rollback bytes changed.
R01/R06 still need an eligible Desktop offer. Check the actual release
inventory and trusted signing admission before any change to the C3.

- 12:04–12:05. Rechecked the selected CLI against its audit digest. The
  protected generation 1 System preparation refused the canonical Root
  installer with the instruction to use clean_pair_qa. That path signs
  generation 2 only. The Desktop package needs protocol 3, which the
  full-build Root-only route cannot sign. The [publication inventory](../../homebrew/transition/public.py)
  explicitly excludes Desktop Root. No Desktop TV offer, no C3 mutation.
- 12:06–12:10. [Host rehearsal](https://github.com/Razdva122/clean-your-tv-lg-webos/pull/1374)
  used released 1.39.0 macOS ARM64 CLI SHA-256
  934b2c33d40724a4544f0c77c4667ab9a55647fefb1e5fa1af90b6a094130813
  and the pinned RC3 CLI above. The initial generation 2 browser profile
  was rejected as expected. Used a generation 1 profile and the actual
  three-component sets for 1080p and 720p. Test-only ephemeral signatures,
  checked-out coordinator, fixed engine slot and simulated device actions.
  Both transitions from Root 0.34.2 / Updater 0.6.21 to 0.34.3 / 0.6.22
  reached complete, then rolled-back with transport disconnected.
  Original files, companions and profile restored in both cases.
  These results do not verify production delivery, engine activation or
  physical R01/R06. The release key and TV were never used in this rehearsal.
- 12:10–12:13. [RC3 runtime checks](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/52941863897/job/163910192104)
  include evdev recovery, short IR release, held Home, emergency triple Home,
  explicit Start, watchdog, wake retries, LG/tuner/AirPlay transitions,
  legacy ribbon retry and C1 lease expiry. [Standalone storage](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/52941863897/job/163910040912)
  passed. No acoustic, physical button or other-model claim.
  Six offline Chromium checks of packaged Root and No-root at both
  resolutions matched decoded QR, intercepted browser target and exact
  field list with simulated replies including unavailable Helper.
  No browser submission. H02 host simulation used the packaged startup
  guard, hook, installation, identity and store files matched to Root Setup.
  All 16 setup-loss cases passed including the recovery case after adding
  its missing fixture. No destructive launcher deletion on C3.

### RC3 acceptance, 12:13 UTC

The maintainer approved the 14 pinned catalog files and both Setup packages
and explicitly accepted RC3 52941863897:2 with the disclosed limits.
The [original inventory](#selected-final-cases-and-pre-dispatch-inventory)
and [observed outcomes](#rc3-exit-reconciliation) remain unchanged.
Of 36 cases, 16 passed within scope, one was reused, N06 failed with an
accepted old-version limitation, and the unavailable portions of all 18
blocked cases were explicitly deferred. No independent untested case remains.

Deferrals cover N02, N03A, N04, N05, R01, R03, R05, R06, H02, D01–D05
and all four REPORT cases. Dependencies are listed in the reconciliation.
Keep the unknown No-root Helper version in the report, service visibility
limit and empty foreground observation visible. The stable later Home
after rollback establishes restored routing only. The first press still
missed. Acceptance covers release preparation, with publication pending.
