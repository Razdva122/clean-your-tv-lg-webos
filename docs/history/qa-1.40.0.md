# v1.40.0 verification

[Draft #1342](https://github.com/Razdva122/clean-your-tv-lg-webos/pull/1342) · [Inventory](../../release-plan.json) · [Notes](../RELEASE-1.40.0.md) · [Catalog pins](../../homebrew/catalog-candidate.json)

Handoff 2026-12-31 05:39:08 UTC. All times below are UTC. Product cutoff 987afe6a including the catalog gallery. Selected [RC2 52920096809:1](#rc2-2026-12-31-utc) for QA. Acceptance open. This is the single ledger for preliminary and pinned checks. The C3 has a paired published No-root baseline. Keep it until signed update, all forward cases and rollback are recorded.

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

The machine-readable snapshot below records prerequisites at the RC2 dispatch gate. See the [RC2 handoff](#rc2-2026-12-31-utc) for subsequent results and reopened cases. Refresh availability before any fix batch or further dispatch.

Pre-dispatch inventory at 06:07 against the plan below covers 36 cases. Six preliminary passes, zero observed failures, zero reused rows, 30 blocked, zero approved deferrals and zero independent untested rows. Pending artifact acceptance remains open. Use the packaged replay in check-rc-qa and the clean workspace rehearsal again because the compatibility manifest changed after 31d30dfb.

```cytv-qa
{
  "source": "1055eed2e73f1853a19f5facef6d57d1207a20b2",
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
    "P01": ["passed", "Catalog and Engine preflight above"],
    "P02": ["passed", "05:43–05:50 removal"],
    "P03": ["passed", "05:50–05:56 package readback"],
    "P04": ["passed", "06:01 synchronized panel observation on the mixed pair"],
    "P05": ["passed", "06:02–06:03 readback and stable Home"],
    "P06": ["passed", "06:06 browser evidence below"],
    "@build": ["unavailable", "RC1 failed browser validation. No successful full run eligible for pinning."],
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
