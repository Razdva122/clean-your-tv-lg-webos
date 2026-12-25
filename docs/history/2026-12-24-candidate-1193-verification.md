# Candidate #1193 verification, 2026-12-24

[Draft release PR](https://github.com/Razdva122/clean-your-tv-lg-webos/pull/1193) · [Integration rules](../RELEASE-FLOW.md#verification-ledger-and-repeat-rules)

The published base is [v1.35.0](../RELEASE-1.35.0.md) at `f7938e98`.
Integration began on `492239df`. The [release plan](../../release-plan.json)
owns the PR and issue inventory. All times below are UTC+00:00.
The [versioned preparation](#versioned-preparation-on-24-december) below
includes the later pre-dispatch TV check and the plan for the selected artifacts.

The first ten implementation heads are ancestors of [`d9b78284`](https://github.com/Razdva122/clean-your-tv-lg-webos/commit/d9b78284edc33ed6760d2ef9e9f40df2d55fff8e).
The collector and first-parent history agree on ten merges and seven issue
links. The [nine-PR integration](https://github.com/Razdva122/clean-your-tv-lg-webos/commit/f4406398e29d41c49969c0974a063a6a0ba17d3a)
matched the first rehearsal. The final tree `5d96e3e94c4fccfc5431480092724e5928969cd4`
differs from the ten-PR rehearsal only in the upload test fixture. No shipped
code, package inputs or language resources changed in that correction.

## Integration evidence

| Case | Expected behavior | Observation |
| --- | --- | --- |
| RC1193-CI | Keep shared coverage on Linux and run native Mac checks on the relevant hosts. | [#1192](https://github.com/Razdva122/clean-your-tv-lg-webos/pull/1192) passed its PR checks. All nine native tests ran and passed on a Mac as a regular user with the combined desktop changes. |
| RC1193-PROFILE | Accept reviewed Home readers at both resolutions and retain previous targets. | [Linux failure](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/51234004136/job/158254377998) reproduced with both generation 2 packages. Removing the single Hungarian locale line restored the prior digest in each. `a0c4b365` admits that complete reader set. Eight profile checks and the expanded package test passed after separating the 720p migration target from the legacy feed fixture. |
| RC1193-OVERLAY | Settings must never supply a player transition to the opt-in recording. A confirmed Settings overlay can still dismiss the current popup. | At `b40129e8`, 285 Node tests across controller, watchdog, watcher and window behavior passed, as did 19 Home diagnostic tests. The new regression exercises both ends of a card change with Settings visible. |
| RC1193-BOOT | Suspended startup waits for active power, respects Stop and retains the existing fallback for an unresolved launch. | The nine-PR tree passed 254 controller and watchdog cases. Home, IR, keep-source and resume replays passed. The file watcher initially returned `EMFILE` in the sandbox. The same bridge passed on the host. Compiled Helper startup and watchdog passed on Node 23.11.0. |
| RC1193-DESKTOP | Retain the original launch failure, distinguish current timeout evidence and keep recording failures unconfirmed. | On the same tree, 226 tests passed across desktop recovery, GUI, translations, diagnostics, Home diagnostics and Root gate activation in offscreen Qt with Python 3.14.2. |
| RC1193-WINDOW | A rejected or superseded Settings launch cannot close the wrong Home instance. | Packaged 1080p Home passed the Chromium window suite, including accepted, rejected and stale replies, external handoff, Back and resident relaunch. Only the browser and package were real. TV services, notifications and window operations were simulated. |
| RC1193-RUNTIME | Preserve runtime selection, explicit consent on Node.js 0.12.2, installation proofs and recovery after integration. | [#1076](https://github.com/Razdva122/clean-your-tv-lg-webos/pull/1076) at `0cbff4d0` preserves the installer refusals for W17M and W17P. The missing payload metadata test was reproduced and fixed. Desktop preparation now refuses unsupported product updates. All 257 updater tests passed. Packaged services passed with host Node.js 0.12.2, 8.12.0 and 23.11.0. The offline 0.12.2 update fixture used disposable signatures, cached packages and simulated TV operations. |
| RC1193-PAYLOAD | Verify both runtime inventories and language transfer after merging the profile and diagnostics changes with #1076. | The combined tree passed the payload build. It contained 642 inventoried files. Both Home resolutions, eight Root IPKs and the No-root updater included Magyar. Six packaged updater profile readers matched the source. Helper contained both the diagnostic and the Settings guard. All 19 Home diagnostic tests passed with the merged desktop report code. |
| RC1193-LANGUAGE | Changing language in Home settings must survive reload and return to the system locale when Automatic is selected. | Chrome preview covered all 15 languages on both editions with the merged Root settings. A five-minute local harness timeout interrupted the run after the Russian Root case. The two remaining Chinese Root locales and the clock and 720p sections passed separately. |
| RC1193-UPLOAD | Cover all three upload routes on POSIX and Windows and retain early refusal on unsupported Root setups. | [Linux 2/4](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/51552587299/job/159330356282) exposed a missing simulated TV reply. [`06fac996`](https://github.com/Razdva122/clean-your-tv-lg-webos/commit/06fac996eaa28f37236132fea3092ebcc9da61b1) added the System Profile reply. All six path and route combinations passed locally, as did related recovery staging and unsupported setup checks. Unknown commands still fail. |
| RC1193-GUIDES | Retain visible published metadata and localized anchors. | Four README checks passed. See the [integration record](https://github.com/Razdva122/clean-your-tv-lg-webos/pull/1193) for the documentation review and link checks. |

The nine-PR rehearsal used tree `a02460bb133047274d53963b2c85912d57258e67`
before adding #1076. Its development Home IPK used the unchanged manifest
version 1.26.0 and SHA-256 `51edb3599c1129582c76b6ddba269b5bda118d946899b163fd545b419177fa8a`.
It is unsuitable for delivery or reuse as a published baseline.

The ten-PR rehearsal used tree `e01fd8f4a2eadf6b7877d35ea58b6f607072f388`.
The additional package check covered the intersection of #1076, #1166 and
#1183 that each separate PR build lacked. Reproduce the build with
`python scripts/build-cytv.py --payload-only`. Run
`node scripts/sync-home-profile-languages.cjs --check` for the four source
lists and `python -m unittest tests.cytv.test_home_diagnostics` for the report.
Changed JS, CSS and HTML passed Prettier. Five formatting findings from the
repository-wide run on #1076 were on unchanged files. The [firmware replay](2026-12-12-root-firmware-parity.md)
documents the earlier verifier checks and their limits.

## Scope of the reports

- #1089, #1161 and #1167 gain more precise feedback. The original activation,
  launch and Home routing problems remain open. No new reporter run is needed
  for integration. The previous request for #1161 still stands.
- #1136 is closed. The separate CARD feedback result does not verify popup
  handoff. #1166 only adds evidence during an opt-in recording.
- #1179 and #1182 cover specific Home, wake and Settings paths. The original
  performance, black-screen, power-on and remote observations still require
  device evidence. Neither PR confirms compatibility for an entire model.
- #1180 covers the shared Home language selector and catalogs. Installers and
  separate edition-specific or screensaver text retain their existing languages.
- #1181 has no associated issue. The earlier custom build's ordinary cold
  boot did not reproduce the intermittent suspended launch.

## CI and release limits

The affected Linux checks passed on the updated
[#1183](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/51550365724)
and [#1166](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/51550568085)
heads. The earlier macOS jobs on #1177, #1178 and #1181 were abandoned
by the runner service. Only failed jobs were retried. #1192 moves these shared
checks to Linux while retaining platform-specific macOS checks. GitHub
reported that some retries and the #1183 Mac jobs never acquired an ARM64
runner. On [#1076 before the fixture fix](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/51552587299),
Linux groups 1, 3 and 4 and the browser suite in `browser-core` passed.
See the [latest #1076 checks](https://github.com/Razdva122/clean-your-tv-lg-webos/pull/1076/checks)
and [release timings](https://github.com/Razdva122/clean-your-tv-lg-webos/pull/1193).
Pending or cancelled checks do not count as successes.

The eleven integration cases above passed within their stated development
scope. The browser check used `tests/i18n/browser.cjs` with the preview
server, an isolated screenshot directory and a filter on the retry. Full CI
and hardware acceptance remain separate. For #1076,
the standard signed product update path requires System Profile on Node.js 8+.
Node.js 0.12.2 needs explicit confirmation. Compositor setup is fresh-only.
Both experimental paths expose recovery without a product feed check.
Startup migration preserves the application version.

## Before freeze and device acceptance

The integration plan leaves versions open. No installer is selected for
distribution. Keep the public release and component tags unchanged until
freeze. Prepare new versions and manifests together. The Helper builder
pins historical 0.6.16, 0.6.17 and 0.6.19 IPKs. The current 0.11.14 is
outside that list but is already published and cannot carry different bytes.

| Case | Dependency | Evidence required |
| --- | --- | --- |
| RC1193-PAIR | Final Helper archive and authenticated v1.35.0 packages | Pair the new Helper with published Home, check Home and the inverse on a project TV, record hashes, then run `verify_helper_transition`. The previous 0.11.14 approval covers a different pair. |
| RC1193-ENGINE | Versioned installer payload and authenticated bootstrap catalog | Compare the actual Engine archive with the previous release, check the supervisor, bump changed versions and verify the transition before dispatch. |
| RC1193-HOME | Selected packages and matching TV inputs | Check physical Magic Home from playback and Live TV, Settings from Advanced, short and long Settings presses, Back, audio, input release and triple Home. Keep network Home evidence separate. |
| RC1193-POWER | Selected Helper and a reproducible power state | Distinguish an automatic refusal while suspended, ordinary standby, software restart and AC cold boot. Check that Stop persists. |
| RC1193-ROOT | Selected runtime, Home backend and retained installation state | Follow the [Root acceptance plan](../superpowers/plans/2026-12-12-root-unification.md#device-acceptance-and-rollout) for each affected combination. Preserve explicit consent and verify refusal, routing, emergency release, recovery, supported update and rollback paths. |
| RC1193-DELIVERY | Versioned installers and verified catalogs | Check fresh installation, profile transfer including Magyar, existing-client updates, interrupted recovery and rollback on the applicable paths. Verify that legacy and compositor Root cannot fetch an unsupported product update. |

`acceptance-report` selected controls, startup, UI controls and update
recovery for planning. No device run was selected or performed during
integration. Model, firmware,
remote, final versions, installer, hashes and observed hardware outcomes are
unset. The candidate still needs a frozen plan, pre-dispatch evidence, one
complete verified build and acceptance tied to its run and attempt.
Do not infer a device result from any of the development checks.

Active minutes per issue were not measured separately. CI intervals are in the
[release timings](https://github.com/Razdva122/clean-your-tv-lg-webos/pull/1193) and overlap local work.
No owner action was requested.

## Additional integration on 24 December

Work on #1194 through #1218 began at 10:59:19 UTC on `4c8d0083`.
The original ten PRs and their evidence above remain part of the draft.
The additional 25 PRs link to 26 more issues. #946 has two related changes
and so does #1072. The release plan contains 35 implementation PRs and
33 distinct issues. No build is selected. All timestamps below use UTC.

### Combined checks

The first rehearsal of this batch used tree `36be62f7357cad836b46e239e09aea1d038033c2`.
Resolving #1202 retained both the standard Root upload limits and the
passive check for an earlier submission without a local receipt. The
updated diagnostics distinguish TV observations from local checkpoints.
That change affected only `cytv/diagnostics.py`
and `cytv/recovery_state.py` in the rehearsal. The diagnostics guide retains
the sections on both matched requests and interrupted submissions.

The reviewed tree `99b0c79a83becfafdfec621c57063f08a50da7e7` and
[the merged result](https://github.com/Razdva122/clean-your-tv-lg-webos/commit/f7509406818e0458e945bb701e3d5c26b2898dcd)
differ only in the observer test described below. All 35 reviewed heads
are in the history. The collector and the first-parent merge list agree.

| Case | Expected behavior | Observed development evidence |
| --- | --- | --- |
| RC1193-INPUT | Preserve IR Home across repeated LG Home reports, reject stale Pause requests and recognize genuine exits after short Back taps. | Controller, watchdog, Helper diagnostics and screensaver suites passed 284 tests in one run. Additional Home, IR, resume, keep-source and compiled Helper replays passed on Node 23.11.0. |
| RC1193-WINDOW2 | A closed window and a stale launch failure must not affect a newer Root Home. | All six entries in the packaged Root window suite passed with Chrome, simulated TV services and a synthetic profile. Root window and update dialog checks also passed. |
| RC1193-ACCESS | Keep recovery available after the Homebrew access denial without submitting another request. | The Homebrew browser fixture passed the denial, saved operation, navigation and diagnostics cases. The installer settings fixture passed for both editions. |
| RC1193-REMOVAL | Distinguish a visible overlay, missing Home reply and a failed final foreground read. Preserve the completion receipt across observer shutdown. | 347 Root tests passed across the removal, key filter and installation driver modules. Direct module loading initially omitted the test helper directory. Only the 39 import errors were retried with that directory on the Python path. Another 22 recovery cases passed. |
| RC1193-DESKTOP2 | Report setup, local checkpoints, storage limits and removal outcomes without assuming an unobserved result. | 872 cases across the affected desktop and support modules. 870 passed on the first run. The full-partition case passed after adding the fixture directory to the import path. The exact legacy Node case was skipped. |
| RC1193-RECEIPTS | Keep the local checkpoint and the observed TV submission distinct, preserve upload limits and require matching receipts. | After [#1202](https://github.com/Razdva122/clean-your-tv-lg-webos/pull/1202) changed, 122 focused cases passed on `499b3a20`. On the combined tree, 60 of 61 related cases passed. The same optional Node.js 0.12.2 test was skipped. [#1211](https://github.com/Razdva122/clean-your-tv-lg-webos/pull/1211) records a separate legacy runtime replay. These sets overlap. |
| RC1193-RETRY | Retry an incomplete claim once after 100 ms. Keep a persistent empty claim unresolved. | [Linux shard 4](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/51570559179/job/159388360317) counted subprocess polling delays. Two simulated pauses of 1 and 2 ms reproduced the failure. [The test fix](https://github.com/Razdva122/clean-your-tv-lg-webos/commit/6f9095cf59419bb756a891f9c7b52d53f887cd74) limits the clock mock to the observer module. The simulation and both ordinary cases passed without changing the product or the assertion. |
| RC1193-PACKAGES2 | Include the updated Helper, launch handling, Preview and rollback UI in the development packages. | `python scripts/build-cytv.py --payload-only` passed. Inspection found the changed JavaScript in all eight Root IPKs and the expected input checks in Helper. Both Updater bootstrap files matched the reviewed source. The early completion callback remains conditional on standard Root. |
| RC1193-MAC2 | Check native Mac behavior after integrating the installer changes. | All nine cases in `python -m scripts.test_macos` passed locally. A [hosted job on #1196](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/51552190247/job/159384432401) received HTTP 429 downloading a font for two package fixtures. Both are in the local suite. Some other hosted Mac jobs could not acquire runners. |
| RC1193-GUIDES2 | Retain localized anchors and installation guidance. | Checked the 13 localized guides for Root update choices, attaching the JSON report and the Ribbon warning. Browser fixtures checked the TV Installer in 13 languages at both resolutions. Reviewed the completion screen guidance and [offline Ribbon evidence](2026-12-24-no-root-ribbon-reinstall.md). |

### Remaining evidence

The 26 additional issues have distinct outcomes. #1189 awaits release and
still needs repeated Preview checks with the physical remote. #116 tracks
separate Homebrew distribution and acceptance. #997 retains the earlier
confirmed result. #1206 documents the choice of update or reinstall for
#133. The later #1219 integration covers a lost removal reply. The
diagnostic changes for #946, #1072 and #1185 preserve evidence without
establishing the original package outcome. The offline replay for #863 and
#1105 cannot establish which package failed on either reporter's device.
Keep requests for outstanding device results on their original issues.

Retain the six dependencies above. Add IR Home, repeated Back, stale Pause,
repeated screensaver Preview, closing and reopening Root Home, delayed
Root upload, an interrupted Updater receipt, unconfirmed rollback and
the Ribbon reinstall guard to the corresponding affected scenarios at
freeze. The physical scope report still selects controls, startup, UI
controls and update recovery. No release artifact, Homebrew promotion,
TV session, acceptance or publication was selected during this extension.
The [release timings](https://github.com/Razdva122/clean-your-tv-lg-webos/pull/1193) track the hosted checks
and retries separately. Time per issue remains unknown. There was no
owner wait.

## Versioned preparation on 24 December

The maintainer requested #1219 and #1077 and the next build at 15:53:43 UTC.
The scoped C3 authorization covers the Helper compatibility test and rollback.
The final two merges match rehearsal tree `4bfbdc64a8b3e80060a94aec319af6c8ccbc1719`.
The 37 PRs in [the plan](../../release-plan.json) have 37 links to 33
distinct issues. The version target is v1.36.0. No Homebrew catalog
promotion is selected. #1077 is included in source. Its Homebrew hardware
matrix and human review remain separate.

### RC1193-PAIR pre-dispatch plan

The Helper now contains new IR Home, Pause and Back handling. The previous
P00 approval covered Helper 0.11.14 and cannot establish compatibility for
0.11.15. Test only this transition on the project OLED55C3RLA, firmware
43.21.71, SDK 11.2.0, using the macOS ARM64 source installer 0.30.0 and
its existing No-root connection through Root SSH. Physical remote unknown.
Both saved profiles have no pending operations. LG Home was in front and
no CYTV applications were registered. No initial removal or reboot needed.

| Case | Required observation |
| --- | --- |
| P00-A | Verify the signed v1.35.0 Home and Helper, the new Helper archive and the paired companions. Install published FHD Home 1.26.0 with Helper 0.11.15 and compare the static application and service files. |
| P00-B | With Helper running, send one network Home from Media Player. Expect the CYTV Home popup to remain for at least one second. Check the surface separately. |
| P00-C | Restore through the installer. Expect stopped Helper and one network Home from Media Player to reach stable LG Home. |
| P00-D | Return to published Home 1.26.0 with Helper 0.11.14. Recheck files, retained Stop, pending operation state, stock Home from Media Player and the transition verifier. |

P00 precedes release assembly. It cannot cover the separately versioned
Home 1.27.0, physical keys, standby, AC restart or an update over the air.

### Pre-dispatch results

Both new PRs passed Integration policy. All four Linux jobs passed on
each PR. The #1219 Mac runner did not acquire the job and the aggregates
failed. Only failed jobs were retried. The combined tree passed 87 desktop
and recovery checks, nine native Mac checks, Home Chooser browser fixtures,
the TV Installer in 13 languages at two resolutions and changed-file Prettier.
Of 421 combined Root and installation checks, 418 passed. Two require an
exact legacy Node and one needs Linux process file descriptors. All three
were skipped locally. Both edition package sets were checked for FHD and HD.
Guardian shutdown inputs match main. Ten release input and four README
tests passed. The [release notes](../RELEASE-1.36.0.md) record the bumps.

The source of the stable v1.35.0 ZIP matched `f7938e98`. Verified the
signed System catalogs for both editions, the additional HD No-root
catalog and the hashes of Home, Helper, Updater and both Ribbon projections.
The supervisor IPK matched the published bytes. Screensaver 0.0.8 had the
same 18 app files as the signed projection and equivalent package metadata.
The installer Engine 1.2.27 matched the archive checked by
`python scripts/check-engine-transition.py` against signed 1.2.26.

| Input | SHA-256 |
| --- | --- |
| Published Home 1.26.0 FHD | `57de82d8fa0225e88507404b7e87e97ef3c632710dca2cf793c44eeb93644d76` |
| Published Helper 0.11.14 | `994315c7c4cd8c40c5c74b044f1fe7248e77f2ec6db88542a9f44a6a569ba668` |
| Helper 0.11.15 IPK built locally | `039c3957374e960a71cdde3c883dcd97e7af4f3b0983b2d4c7b6e28f97597f19` |
| Helper 0.11.15 canonical archive | `783e6f2da999bec1679fcb511e0da32f65084ef0d0610701040a0dee008d9fce` |
| Published Engine 1.2.26 | `84f78326a5e33fedf594dc980c89ccf0c11d4778063b102fee91dd6c2fa107e6` |
| Installer Engine 1.2.27 | `432a996c8e395152cc258562c1553ec98e1ad56f2fd7f268d89043a33d71ceaa` |

- P00-A, 16:04:46–16:06:45. The ordinary install completed. All 310
  static application and service files matched the prepared set. Excluded
  personalized inventories, mutable state and package records. Helper was
  running. No operation was pending.
- P00-B, 16:07:01–16:09:02. SSAP timed out waiting for CYTV as a card.
  Two compositor reads showed its popup above LG Home. The popup was
  still present over Media Player on preparation for a controlled test.
  A network Back did not clear it. Neither setup attempt sent another Home.
  Closing only that window through the application manager left Media
  Player alone. One network Home reached LG Home, then the compositor
  reported the CYTV popup at 2.126 seconds and through 3.376 seconds.
  SSAP continued to name LG Home. The popup transition passed. Foreground
  ID alone could not verify it. Focus and physical Back remain unverified.
- P00-C, 16:09:10–16:09:30. Ordinary Restore stopped Helper with no
  pending operation. Closed the previous popup before the independent
  stock check. One network Home from Media Player reached LG Home at
  0.355 seconds and remained there through 1.545 seconds.
- P00-D, 16:09:40–16:11:54. The installer returned to Home 1.26.0 with
  Helper 0.11.14. All 310 static files matched. The installer correctly
  offered Start. Helper was stopped and no operation was pending. Network
  Home from Media Player reached LG Home at 0.383 seconds and stayed
  there through 1.541 seconds, without a CYTV overlay. The real-package
  `verify_helper_transition` check passed with the
  [archive approval](../../native/helper-rollback-compatibility.json).

[Pre-dispatch plan](#rc1193-pair-pre-dispatch-plan) reconciliation
at 16:11:54 UTC covers four selected cases. Four observed passes,
zero final failures, zero reused, blocked, deferred or independently
untested cases. The SSAP-only timeout and unsuccessful popup dismissal
are retained above. The pre-dispatch cases establish the Helper transition
only. They cannot establish final release acceptance.

### Selected artifact checks for v1.36.0

Keep the dependencies in [the original plan](#before-freeze-and-device-acceptance).
Apply these checks to the exact selected run and attempt. Record each
artifact digest, input state and result here. Product changes remain on
hold. No acceptance or publication is implied by dispatch.

| Case | Changed input and minimum evidence | State before dispatch |
| --- | --- | --- |
| RC1193-ENGINE | Changed shared updater code could prevent recovery. Verify signed bootstrap, canonical installer Engine and supervisor identity. | Preflight passed. Compare packaged bytes after download. |
| RC1193-DELIVERY | Version and launcher changes could drift across installers. Validate full Linux, browser and native jobs, ARM Python, Android and four desktop artifacts. Check package hashes, versions and locales against the manifest. | Needs the complete workflow and artifact audit. |
| RC1193-HOME | Controller, IR, Back and Pause changes can lose focus or audio. On the final No-root pair verify Media Player, playback, Live TV, physical Home, Settings handoff, Back, audio, input release and triple Home. | Needs final Helper and Home. P00 used the previous Home. Network input cannot verify the hardware path. |
| RC1193-POWER | Suspended activation can suppress Helper. Exercise standby, restart and cold power-on separately. Verify Stop is preserved. | Needs final pair, reproducible power states and physical input. |
| RC1193-ROOT | Changed installers, window and private startup hooks can break routing. Check setup, closed-window relaunch, repeated Preview, Home Chooser ownership, emergency release and clean removal. Use the supported runtime and backend matrix. | Needs the final Root payload. Keep legacy and compositor product update refusal tests separate. |
| RC1193-PROFILE | New language and migration readers could discard preferences. Verify Magyar, preserved settings and the firmware-specific Ribbon reinstall guard. | Host checks above cover the guard. Verify settings on the selected package. |
| RC1193-UPDATE | Engine and package receipts affect both editions. Check the unchanged published client, both update directions allowed by the feeds, interrupted receipt recovery, own-package recovery, rollback and usable Home after the transition. Include the unconfirmed rollback UI. | Needs verified signed artifacts, retained state and eligible devices. Never submit twice on an unknown result. |

The opt-in Homebrew Installer is outside the public delivery set. Retain
[its separate review and hardware cases](../development/HOMEBREW-INSTALL-ACCEPTANCE.md#home-chooser-integration).
For #133, #1219 addresses resuming an interrupted reinstall. The cause
of the original disconnect and the reported Home behavior remain open.
The original Home Chooser result in #997 stays separate from the TV-only
installer work.

## Candidate build 51622575349

24 December 2026, UTC+00:00. [Full candidate, attempt 1](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/51622575349)
from [59062329](https://github.com/Razdva122/clean-your-tv-lg-webos/commit/590623290ce3ccdf6bd166e340cc7bcab9817827) ran
16:14:34–16:39:18 (24m44s). All 23 selected jobs passed. The separate
Windows fixtures, weather-only job and unselected Homebrew promotion
were skipped. No second dispatch or failed-job retry was needed for
this run. The two Mac builds, Windows, Linux, ARM32 Python, the four
runtime groups, Android API 35, browser and HEIC checks all passed.
The release coordinator verified the source and required jobs at 16:40:00.
See [release timings](https://github.com/Razdva122/clean-your-tv-lg-webos/pull/1193) for individual jobs
and the earlier #1219 hosted runner cancellation.

### Installer audit

This is the first audit of these selected artifacts. The earlier local
preflight could not establish the contents of the uploaded installers.
The Actions ZIP digest and exact filenames were verified before reading
each artifact. The APK transfer resumed in byte ranges after a slow
initial connection. The artifact digest matched. Times show availability,
completed download verification and the component comparison. Hashes
refer to the inner files before public release packaging.

| Installer | Available | Download | Compared | Files | SHA-256 |
| --- | --- | --- | --- | ---: | --- |
| [Windows CLI](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/51622575349/artifacts/17782818995) | 16:30:38 | 16:43:30 | 16:43:35 | 644 | `98572e2a17cee5e788df7b28c97839790267a9049648882b8359e50f63c03c45` |
| [Windows desktop](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/51622575349/artifacts/17782699213) | 16:30:52 | 16:40:28 | 16:40:34 | 644 | `a6ae4d967f865fdad7feacae15ae8dac6537f6470a55eba81083140b9aab37c2` |
| [Intel Mac CLI](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/51622575349/artifacts/17784566379) | 16:29:40 | 16:35:59 | 16:37:34 | 642 | `04e0b554faf911f35917717ed440d235cf45a89bbb47f70ef98267dec427ee92` |
| [Intel Mac desktop](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/51622575349/artifacts/17784242640) | 16:30:08 | 16:43:04 | 16:43:11 | 642 | `084d9a780e58e428a2fa63b192fe95de1fc0fbbcf49e772e11432b041babc33c` |
| [Apple Silicon CLI](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/51622575349/artifacts/17784202906) | 16:30:12 | 16:38:21 | 16:38:50 | 642 | `8a6b386a0fb89d9ef2554439fc874272be64e204cd72137b7dcf2a0436b4c920` |
| [Apple Silicon desktop](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/51622575349/artifacts/17784910053) | 16:30:27 | 16:42:52 | 16:43:11 | 642 | `603589e8b9229cb7de5a05623c80bbe9b98e6aec3ddb18598640045f84c9284b` |
| [Linux CLI](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/51622575349/artifacts/17784167530) | 16:38:59 | 16:47:16 | 16:47:22 | 642 | `fa04dc1c5d38a3dc85ef8453efa8911120a069eaeaaeb0f875a60a4eecb47dbe` |
| [Linux DEB](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/51622575349/artifacts/17784352080) | 16:39:14 | 16:45:51 | 16:46:13 | 642 | `22c324e8a076507c742e7944f6f752562c880104e6fddaeeecaf3fb158b26242` |
| [Android APK](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/51622575349/artifacts/17783278868) | 16:21:13 | 16:25:42 | 16:26:36 | 642 | `1fd6588c89e3d93e0d57e6a46b561a7743b8b17690df73fbb65db3d7e41b2736` |

All four Mac payload inventories matched the 642 local file digests.
Windows includes two additional license files. The other Windows
differences are in notices and bundle metadata, including line endings
and the dependent hashes. The TV IPKs match the Mac build.
All nine installers passed the Engine 1.2.27 archive comparison against
the preflight against the signed baseline, with the same supervisor IPK. Checked
the 15 language codes and Magyar catalog in both Home resolutions
and the eight Root runtime, backend and resolution combinations.

The initial Android comparison at 16:25:47 rejected the APK's Helper
as a substitute for the compatibility pin. At 16:26:02 the archive
comparison isolated the changes to the pixels in `pair-en.bmp` and
`pair-ru.bmp`. The installer draws these panels on its build host.
A local check initially matched localized app descriptors as well as
the main descriptor. Selecting the application ID verified both
editions at 16:26:36. Both Linux installers matched the Android
Helper. For those three artifacts the remaining 641 manifest entries
matched the local payload. The comparison covered all archive metadata
and content outside the two bitmap pixel arrays. It did not extend the
C3 result to those variants. See the [earlier platform observation](2026-12-11-candidate-1053-verification.md).

The Apple Silicon CLI supplies the update packages. Its Helper IPK
and canonical archive matched P00 exactly. The unchanged
`verify_helper_transition` passed on this release input against published
Home 1.26.0 and Helper 0.11.14. No device operation was repeated.

The first local assembly (started at 16:47:23, failure observed by
16:47:46) verified all installer manifests. The System bundle reader
rejected the macOS temporary directory because its parent was a symlink.
No staged output survived. A direct, private temporary directory fixed
the host path. The unchanged assembly script ran 16:47:51–16:48:19
using the same downloads and produced 26 files, including SHA256SUMS.
No installer rebuild, source change or policy exception.

The release plan pins `51622575349:1` (16:48:27–16:48:30).
At 16:48:32 the local candidate check verified all 25 checksum entries,
the nine installers with 5,782 payload hashes, the Android signer report
and embedded source, both Home resolutions and exact Helper in the
No-root ZIP. Local packages precede the final merge and public signing.
Outer archives include the then-current documentation and will be
assembled again for the actual publication commit.

| Local preview | SHA-256 |
| --- | --- |
| No-root ZIP | `509351c9b50ebe125d661888100d3356780205ced23daa98e4cca7ac5b87414e` |
| Root source and payload archive | `fd372c245bc549f6a0eafcbc8f9471045176e6b93c43be1a7f56e613e962eebc` |
| SHA256SUMS | `e3973b3111fc3ea8c2b8ad87c1c7ecd3020601391f59c305cc795569bd4d5fb7` |

### Build scope and remaining acceptance

At 16:48:32 UTC the [original plan](#before-freeze-and-device-acceptance)
and [frozen checks](#selected-artifact-checks-for-v1360) retain eight
distinct IDs across the two stages. RC1193-PAIR passed P00 and matches
the release input. RC1193-ENGINE and the installer and CI checks of
RC1193-DELIVERY passed. The device and update portions of the original
DELIVERY case remain open alongside HOME, POWER, ROOT, PROFILE and
UPDATE. This records the build audit only. It is not a QA exit check.

The C3 window was authorized for P00 only. HOME, POWER and PROFILE
need the final pair and a new testing window. Physical controls, audio,
standby, mains power and settings retention remain unverified. ROOT
needs authorization for the relevant setup, backend and recovery
paths. UPDATE and the delivery scenarios need protected candidate
signing, retained installation state and eligible devices. Hardware
acceptance remains empty. No deferrals, publication or notifications.
The separate Homebrew review and HC-T1 through HC-T5 remain outside
the distribution set.

## C3 acceptance session on 24 December

Handoff 16:56:47 UTC. The owner authorized the project C3 session,
then confirmed presence and consent for edition changes, restarts,
private signed update and rollback. The original cases and earlier P00
evidence remain in [the plan](#selected-artifact-checks-for-v1360).
Use [51622575349:1](#installer-audit), Apple Silicon CLI 0.30.0
`8a6b386a0fb89d9ef2554439fc874272be64e204cd72137b7dcf2a0436b4c920`
and its verified FHD packages for all final installer cases. Keep
signing and retained-client evidence separate. All times are UTC.

Project OLED55C3RLA, firmware 43.21.71, SDK 11.2.0, macOS ARM64,
existing Root SSH connection. LG Magic Remote, exact model unknown. First
SSAP readback at 16:57:39 matched the saved TV and LG Home.
At 16:57:56 Home and Ribbon 1.26.0, Helper 0.11.14 and Screensaver
0.0.8 were installed. Neither profile had a pending operation. Read-only
candidate status confirmed Stop at 16:59:48. P00 used the prior Home.
It cannot cover the new UI, private hooks or Helper integration.
The release scope report selected controls, startup, UI and recovery.

### Device cases before installation

| ID | Input, failure and expected evidence |
| --- | --- |
| RC1193-DELIVERY / N1 | Upgrade the published pair using the real installer. Check receipts, retained Stop and stock Home. Hash the installed static files. |
| RC1193-PROFILE / N2 | Changed readers could discard settings. Verify retained values and Magyar in the final UI. Reuse SDK 4.10.0 guard fixtures only for refusal logic. |
| RC1193-HOME / N3 | After deliberate Start, verify network Home from clear Media Player using the compositor. Check physical short Home from playback and Live TV, focus, pause, Back, audio, Settings handoff and release. |
| RC1193-HOME / N4 | Triple physical Home followed by stock Home. Check actual Helper state and input release. Network Home alone cannot trigger the hardware relay. |
| RC1193-POWER / N5 | Updated power-policy, screen-watch and controller could latch Stop on wake. Check active standby, software restart, AC startup and persistence of explicit Stop separately. Restart cleanup differs from abrupt loss of power on this C3. |
| RC1193-ROOT / RU-01 | Retain W17 and unsupported backend refusal evidence within its host scope. The C3 cannot establish those firmware paths. |
| RC1193-ROOT / RU-02 | Supported stock backend setup, retained integrity, launch after closing, device and physical Home, Back, focus, repeated Preview, sound and ownership of existing hooks. |
| RC1193-ROOT / RU-03 | Check emergency release, watchdog evidence and Off persistence without creating an uncontrolled key grab. |
| RC1193-ROOT / RU-04 | Check routing and health across restart, standby and power loss for selected changed startup paths. Keep each starting state distinct. |
| RC1193-ROOT / RU-05 and RC1193-UPDATE | Compare protected signed bytes, unchanged published client admission, both eligible editions, receipts, settings, supported recovery, Engine repair, rollback and usable Home. Keep interrupted and unconfirmed results distinct. |
| RC1193-ROOT / RU-06 | After independent tests, ordinary removal, recovery or confirmed reinstall where affected. Check clean readback and stock Home. |

The opt-in TV Installer remains outside promotion. Keep its ownership
scenarios distinct from standard desktop setup. Do not select an
experimental backend on unsupported hardware or interrupt an active
transaction to manufacture a recovery result.

### Signed candidate and No-root update

At the owner's request, omit listening checks in this pass for both
editions. This is one approved deferral for audible sound, including
volume as an audio observation. Playback, physical key release and
foreground routing remain selected. The owner identified a Magic Remote.

[Private System signing](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/51629773155)
ran 16:58:55–17:00:07 with publication disabled, on
`a7709f31b653108570d2f0d3346d6ade350ca663`.
[Artifact 17786116351](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/51629773155/artifacts/17786116351)
ZIP SHA-256 `671fd97c6b91e4e1548fb97bb8fb386e3934ab35e23979e83aad3dee9534262d`.
The original Actions download rejected the release-asset media type
(HTTP 415). The standard Actions request completed at 17:05:00.
The v1.35.0 policy verified the signed bootstrap and product proofs at
17:05:44, including Engine 1.2.27 and three components for each of
four variants. All eleven hashes, source, versions, attempt and CLI
artifact identity matched. Only QA notes differed in the two unsigned
descriptors. Envelope SHA-256
`aa7c614799b41e66ceac350f235579684ad97564ca5c194c1c8b558d30f25b84`.
The unchanged v1.35.0 ARM64 client was retained at 17:06:24,
SHA-256 `9b3f50276f71d87934b2161188b29fbe7cde0cdd863f2d212722643a57564723`.
No public channel was changed.

- N1, 17:01:13–17:03:24. Installed from 1.26.0 with Helper 0.11.14
  stopped to FHD Home and Ribbon 1.27.0, Helper 0.11.15 and Screensaver
  0.0.8. Installer returned Start Helper required. No pending operation.
  All 310 static files matched the pinned CLI payload using the P00
  exclusions. Network Home from Media Player reached LG Home at 0.262 s
  and stayed through 1.263 s. Explicit Stop was preserved.
- N3, 17:03:39–17:04:14. Explicit panel Start launched the controller.
  The blocked marker cleared. No watchdog marker. Confirmed the
  Media Player card was clear. One network Home reached LG Home
  with CYTV popup at 1.792 s through 3.054 s. SSAP alone reported LG.
- N2, 17:07:04–17:10:33. The initial graphic layer showed the clock.
  Directional input returned to cards. Navigated to Language using
  the network remote. Automatic showed Russian. Selected Magyar, verified
  a Hungarian screen after reload, dismissal and a later launch. Focus
  remained on the saved language. Returned to Automatic and confirmed
  Russian. The existing card layout remained visible. A byte-for-byte
  pre-upgrade browser profile was unavailable. The SDK 4.10.0 Ribbon
  preflight guard has host evidence only on this SDK 11.2.0 TV.
- N3, 17:08:54–17:10:02. One short network Back removed the popup.
  From the confirmed Live TV card one network Home reached CYTV over
  LG Home at 1.042 s through 2.278 s. Advanced → TV settings dismissed
  CYTV. The LG settings panel received two Down presses from Picture
  to General. Back removed that overlay. QMENU displayed quick settings.
  No LG preference was changed.
- N3 playback, 17:11:41–17:14:51. Direct media opening failed and
  the first browser transport did not fetch the test movie. A temporary
  loopback source played a silent moving pattern in the LG browser.
  Confirmed playing at 29.8 s. The owner pressed Magic Home once.
  At 17:14:04 the full CYTV popup appeared over the browser.
  Playback continued at 30.8 s and 32.8 s. A separate direct Pause
  returned success with the popup present, yet the counter advanced
  from 52.9 s to 54.9 s. After one network Back dismissed the popup,
  the same Pause command stopped the test movie at 73.3 s. The source
  then closed. Routing passed. Playback did not pause behind full Home.
  This identifies a focus-dependent observation on this player. It does
  not establish which command the Helper sent, a regression from 1.35.0
  or audible output. Keep this finding in the failure inventory.

### Live TV, physical settings input and power selection

- N3. The starting card was Live TV without an overlay at 17:15:10.
  The controller logged physical Home at 17:15:25. The CYTV popup
  appeared at 17:15:26 over the tuner. The compositor continued to
  show this combination through 17:16:55. Seven paired Back down/up
  events, no unmatched Back in that interval. The owner reported
  unexpected entry into a category and a toggle while holding the gear.
  At 17:20:31 the graphic layer showed CYTV settings, Home button
  category, Home enabled and keep-source on wake disabled. The controller
  was running, without a Stop or watchdog marker. No specific preference
  change can be inferred from this final state. One network Back closed
  settings and returned to the Home gear. Another returned to the Live TV
  card at 17:21:46. Keep network QMENU separate from physical input.
- N5. Compared the [release delta](https://github.com/Razdva122/clean-your-tv-lg-webos/compare/f7938e98...59062329)
  with the earlier [C3 startup results](2026-11-11-release-1.17.1-candidate.md#c3-software-restart-versus-ac-power-cycle).
  Helper 0.11.15 changes automatic startup after a refused launch,
  including waiting for the active power event, settling and bounded
  retries. Earlier automatic launches used different startup logic.
  A same-boot wake cannot establish a fresh automatic launch. Software
  shutdown previously latched Stop, unlike power loss. Check the
  selected active paths independently before the emergency Stop case.

The owner clarified that the held input was the central OK wheel on
the on-screen gear. Settings opened, focus entered the first category
and the focused switch toggled during the same hold. Treat this as a
separate unintended activation failure. No deliberate second activation
or repeat with a potentially state-changing control. The final state
above does not show how many times the control fired.

At 17:22:23 a network Home while preparing the physical gear check
from Live TV exposed LG Home and then both LG and tuner cards. No
CYTV popup in 12 seconds despite a running Helper. Retain the failed
observation alongside the earlier success. From a clear Media Player
the popup was present at 0.765 s through 2.014 s at 17:22:57.
At 17:23:22 the separate physical Settings button dismissed CYTV
and showed an LG overlay. Physical Back removed that overlay at
17:23:29. Holding Settings from LG Home opened the full LG panel
at 17:23:36. Verified its graphic layer. Network Back returned to LG
Home. No audio check. Hardware input was Magic. The IR-only path
has fixture coverage, no dedicated IR remote in this session.

### No-root power and Stop

- Active standby. LG Home idle at 17:23:59, uptime 8007 s, running
  Helper and no pending operation. The owner used power on Magic with
  mains connected. Controller recorded Active Standby 17:24:19 and
  Active 17:24:46, automatic resume launch at 17:24:48 and CYTV popup
  visible at 17:24:50. First physical Home at 17:24:53, launch one
  second later. At 17:24:58 the same boot had reached 8068 s, popup
  visible and Helper running. No blocked or watchdog marker.
- Active software restart at 17:25:15. Idle, helper running before
  restart. Uptime 8082.19 to 39.97 s, temporary marker gone.
  At 17:25:51 the Helper observed Active at startup. Worker ready and
  CYTV popup present, no Stop or watchdog marker.
  The previous observer disconnected on restart. From clear Media
  Player at 17:26:37 a network Home reached the popup in 1.261 s
  through 2.281 s. This boot never showed a suspended startup refusal.

- At 17:26:55 staged the volatile marker for the AC case. At 17:27:47
  it remained on the same boot, uptime 96 to 146 s. The owner ended
  hands-on checks for the night before a confirmed AC cycle. No remaining
  button sequence, AC or signed device transition may be inferred.
  N5 AC and N4 require a human at the TV. Preserve the final No-root
  pair for those checks. Ordinary Stop still needs independent evidence
  of persistence across a software restart.
- N3 exit. Verified the Media Player tile in the running UI before
  pressing OK. First navigation stopped one row short, so no unrelated
  tile was launched. From the selected tile the player reached a clear
  CARD at 17:28:53. Network Back displayed the LG exit confirmation,
  which remained for 12 seconds. Two short Back taps 460 ms apart
  first removed the dialog and then reopened it. Confirmed Exit via
  network OK at 17:29:38. LG Home appeared at 1.266 s, CYTV popup at
  1.761 s, stable through 3.270 s without a further key. This verifies
  the dialog and foreground route, not a physical Back burst.

- N5. Ordinary CLI Restore from 17:30:00 to 17:30:09 returned
  checked, disabled startup and stopped the worker. A presentation
  close warning was followed by the terminal UI request and controller
  exit. Stop marker present, no watchdog marker, no pending operation.
  Software reboot at 17:30:24 reset uptime from 304.41 to 39.47 s and
  removed both the reboot marker and the unused AC probe marker.
  At 17:31:12 LG Home was visible with Stop preserved. One network Home
  from Media Player reached LG Home at 0.293 s through 1.539 s.
  This covers ordinary Stop only. Check explicit panel Start next for
  the post-reboot permissions repair path, which an active restart
  cannot establish.

- At 17:31:41–17:31:50 Start through the ordinary panel cleared
  Stop and returned Helper to running, with the expected private file
  mode restored. No watchdog marker. The original C3 pair is still
  needed for the physical tests before cleanup. At 17:32:42 the
  packaged CLI read-only Root status returned checked with no action,
  no resumable setup. This does not constitute a Root installation.

### Packaged OK hold and retained-client checks

The owner-reported OK hold could unintentionally disable Home control.
Earlier settings navigation fixtures used distinct presses. At
17:32:30–17:32:41 replayed the same settings transition in headless
Chrome with the installer IPKs, real packaged handlers and synthetic
app inventory and service responses. Started with Home enabled and
focused the header gear by keyboard. Sent three Enter keydowns 140 ms
apart before keyup. Compared flagged repeats, unflagged repeats and
three separate presses. No live switch was changed in this replay.

| Apple Silicon installer payload | Flagged repeats | Unflagged repeats with no release | Three separate presses |
| --- | --- | --- | --- |
| Home 1.27.0 `773221e643e4d4fcad380b190d4c6ef28332df47d2698ad5b4ef80c649ee30db` | Entered the first control, no write | Clicked Home and requested Off | Requested Off |
| Home 1.26.0 `57de82d8fa0225e88507404b7e87e97ef3c632710dca2cf793c44eeb93644d76` | Same | Same | Same |
| Root 0.32.0 `304a02be2ddf53a68b183896268ab46ca3978160fcbcdba5ac08313b0c5e6b53` | Stayed in the category | Stayed in the category | Entered and clicked a control |

No-root opens the panel with no held-key guard at the category boundary.
Root passes the opening hold into its release guard. The comparison
reproduces a mechanism also present in the published No-root launcher.
The actual repeat flag on the owner's remote is unknown.

The signing check verified signatures and catalog identities. It did
not exercise Engine staging and reopening, own-package inspection or
a retained client choosing all four variants with the signed bytes.
Use the published client offline and disposable state for those checks
while live activation, recovery and rollback need a supervised run.

At 17:33:27 downloaded the signed bootstrap, Engine and Root
infrastructure for published v1.35.0. Verified both catalogs, both
Engine archives, and all 39 bootstrap files from the retained installer.
Reused the original signed QA ZIP and the earlier CLI for the IPKs.

- 17:34:50–17:34:52. The retained bootstrap accepted the catalog for
  both editions at HD and FHD. Replaced only the offered transport,
  path to host Node and the installed-state response in the host test.
  Both signed Engine slots staged, verified and reopened with the
  published code. Engine 1.2.26 to 1.2.27. Both slots and the client
  included the same verified supervisor IPK 1.2.13, SHA-256
  `38262ae19da238951737444e80fc8b592823543ea896321a05a9888b0a061e5c`.
- 17:35:20–17:35:31. Used the staged Engine to inspect the two real
  signed component sets and recover a disposable journal between each
  step. Both No-root variants passed. The first Root fixture omitted
  its prior infrastructure cache, causing a safe abort before mutation.
  Provided that signed cache through the normal atomic writer and ran
  only the two remaining Root variants. All four simulations completed
  a three-component update and reverse-order rollback with one
  transaction and the original profile. Both FHD variants stopped in
  recovery after an unknown package result, with one simulated submission,
  no retry and no rollback. A synthetic Russian setting survived the
  transition. The new reader accepted Hungarian separately.
- At 17:35:43 an activation timeout with terminal evidence resumed the
  original same-version supervisor repair and completed with one
  submission. A missing terminal remained in recovery and never began
  activation. Separately, cancelling a trial before handoff restored the
  verified 1.2.26 slot. All installer, service, health and routing effects
  were simulated on the host. This establishes no live LS2, feed download,
  installation or rollback result.

### Device pause and remaining coverage

- At 17:36:21 the C3 reported Node.js 20.12.2, modern runtime, Home
  Chooser installed without an active launcher and both installer
  profiles idle. No Root or System Updater was installed. No-root Home
  control and automatic start were enabled. The service reported
  `running=false` even though the installer detected the Helper. This
  discrepancy was [previously seen on this C3](2026-11-11-release-1.17.1-candidate.md).
  The follow-up matched the saved controller process and confirmed
  no Stop or watchdog marker. No manual preference or marker changes.
- The owner paused hands-on QA. The initial local probe stopped on a
  quoting error before the standby request. The paired client had no
  power subscription and skipped its first call. Both power readbacks
  still showed the idle LG screensaver. After reading current power
  into the client, one network standby request reached Active Standby
  at 17:38:40. No wake or AC result inferred. Leave the selected
  No-root installation in place for the remaining hardware cases.
  The [Root hardware gates](../../root-edition/TESTING.md#hardware-gates-user-present)
  and [signed live transition](../development/SIGNED-ROOT-CANDIDATE-ACCEPTANCE.md)
  require the owner present. Prior permission remains in scope.

### Pinned controller and other fixture evidence

- The development controller runs above predate the final Helper
  compilation. Replayed suspended boot, Stop, Live TV, IR, stale
  Pause and short Back cases against the Apple Silicon installer’s
  actual Helper 0.11.15 and Home 1.27.0 files. The first run at
  17:41:11 passed 28 of 30. Two preload cases could not load the
  omitted Home service fixture. Added the matching packaged renewal
  service to the temporary test directory. At 17:41:25 the two cases
  and 13 Back cases passed. Total 43 distinct passes in
  [controller tests](../../tests/controller-resume-home.cjs) and
  [watchdog tests](../../tests/controller-watchdog.cjs). Virtual time,
  mock transport and synthetic remote input. No claim that this C3
  booted while suspended.
- Reuse the [frozen validation](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/51622575349)
  and its [test selection](../../scripts/test.sh) for unchanged inputs.
  Root 0.32.0 contains the exact tested
  [update dialog](../../root-edition/ui/test-updates.cjs) implementation,
  including the unknown rollback result and status-only checks.
  The service includes the same Preview registration, controller and
  preferences sources as the
  [repeat Preview fixtures](../../root-edition/service/test-screensaver-register.cjs).
  This does not measure focus or input latency on the TV.
- RU-01 uses [runtime refusal tests](../../tests/cytv/test_root_runtime.py)
  for both measured installer identities before upload or reinstall
  cleanup, the [B9 migration fixtures](../../root-edition/tests/test_beta_startup_migration.py),
  [embedded Home checks](../../tests/embedded-home.cjs) and the earlier
  [firmware replay](2026-12-12-root-firmware-parity.md). The host
  results do not qualify a legacy or compositor product feed, a
  factory ribbon device or another model. The real C3 has the modern
  runtime. [Installer and receipt fixtures](#additional-integration-on-24-december)
  cover interrupted replies, slow transfers, handoff and original
  submission checks. No forced interruption on the TV.

### QA reconciliation at the owner pause

Use the [original scope](#before-freeze-and-device-acceptance),
[frozen checks](#selected-artifact-checks-for-v1360) and
[device cases](#device-cases-before-installation). Build 51622575349,
attempt 1, same C3 and [CLI digest](#c3-acceptance-session-on-24-december)
throughout. Retain the previous results and these dependencies at resume.

| Case | Result at pause | Evidence or specific missing dependency |
| --- | --- | --- |
| N1 | Pass | [Upgrade and static files](#signed-candidate-and-no-root-update), stopped Helper and stock Home. |
| N2 | Pass within selected UI scope | [Magyar persisted](#signed-candidate-and-no-root-update), Automatic restored, visible layout retained. Exact pre-upgrade browser data unavailable. Reuse the [SDK-specific guard](2026-12-24-no-root-ribbon-reinstall.md) for refusal only. |
| N3 | Fail | [Playback](#signed-candidate-and-no-root-update), [gear and Live TV](#live-tv-physical-settings-input-and-power-selection), [held OK](#packaged-ok-hold-and-retained-client-checks) and [exit](#no-root-power-and-stop). Keep failed and successful routes distinct. |
| N4 | Blocked | Physical triple Home and following stock Home require the Magic Remote. Network presses do not exercise emergency release. |
| N5 | Blocked in part | [Active standby, restart, Stop and deliberate Start](#no-root-power-and-stop) passed. True mains loss requires someone at the C3. Preserve the active state until readback. |
| RU-01 | Reused | [Offline admission and migration](#pinned-controller-and-other-fixture-evidence). No hardware claim. |
| RU-02 | Blocked | No installed Root. Finish state-dependent No-root checks first. Owner presence required for setup, physical input, repeated Preview, window and routing checks under Root. |
| RU-03 | Blocked | Requires RU-02 active controls, a physical emergency sequence and observed stock routing through restart. Host watchdog checks cannot show the TV released input. |
| RU-04 | Blocked | Requires active Root, the owner-supervised startup window, remote standby and a separate AC cycle. The No-root power results cannot substitute. |
| RU-05 | Blocked | Requires the approved supervised session with an eligible retained installation, live Home profile, update and rollback receipts. [Local signed simulation](#packaged-ok-hold-and-retained-client-checks) only. |
| RU-06 | Blocked | No Root installation to remove or reinstall. Preserve it until its independent cases and recovery readbacks have been checked. |
| RC1193-UPDATE | Blocked in part | Signed bytes, offline admission, rollback and recovery fixtures available. No live prior-client supervisor on this installation. Need the matching retained baseline and supported private signed transition for each edition. No live repair, rollback or public OTA result. |

Twelve rows selected, two observed passes, one failed row, one covered
by matching evidence and eight with concrete blockers. No whole case
deferred. Audible output is the sole owner-approved subcase deferral.
No independent untested row remains available without the listed
dependencies. The eight parent IDs roll up to ENGINE and PROFILE
passed within scope, PAIR reused, HOME failed, and POWER, ROOT,
UPDATE and the device portions of DELIVERY blocked in part. This is
an interim inventory, not release acceptance.

Keep three distinct observations open for review. Held OK can issue an
unintended Home control change. One network Home transition from Live TV
missed the popup, while the physical path worked. Silent browser playback
continued behind full Home despite a successful direct Pause reply.
Do not classify the latter as audible playback or assign a cause without
evidence. The service reporting discrepancy above remains a readback
limitation. No product edits or fix batch during this pass. On resume,
check the active No-root cold start before emergency Stop, then finish
the owner-supervised cases before replacing either installation.
No acceptance token, merge to main, public delivery or notifications.

## C3 acceptance resumed on 25 December

Handoff 03:46:21 UTC. The owner returned with the Magic Remote. Same
project TV, device authorization, pinned build, CLI and selected cases
as on [24 December](#device-cases-before-installation). At 03:49:11
the saved C3 was active with the selected No-root versions, Home control
and Helper running, no pending operation and no active Chooser launcher.
A short uptime alone cannot establish loss of mains. N5 needs a confirmed
AC cycle with active controls before N4 stops the Helper. N4 needs the
physical triple Home followed by the stock route.

### No-root cold start and emergency exit

- N5. A volatile marker was written at 03:49:29 with 220 s uptime.
  The owner performed the standby, unplug and restart sequence. SSAP
  was initially unavailable. The marker was absent at 35 s uptime in
  Active Standby, Helper running. At 03:51:34 the saved identity matched
  again, Active, no Stop or watchdog flag, pairing file mode 0640.
  Single network Home from clear Media Player went via LG Home to CYTV
  popup at 3.562 s, still present at 4.562 s. Back and Media Player
  restored a clear starting surface. N5 passed with the prior results.
- N4. Three physical Magic Home events at 03:52:25–26. Cleanup logged
  presentation-close-failed and accepted LG launch with homeClosed false.
  At 03:52:28 the popup was still over LG Home. At 03:52:30 only LG Home
  remained. Owner confirmed normal stock navigation after a further
  press and arrows. Stop latched, watchdog absent, no pending operation.
  At 03:53:00 one network Home from Media Player reached LG Home at
  286 ms, retained through 1544 ms. N4 passed with the transient above.
- N1, N2, N4, N5 passed and N3 remains failed. Audible output deferred
  as before. No further independent step needs this installed pair.
  No System code, infrastructure or transaction was present. A retained
  older client and matching component set are needed for RC1193-UPDATE.
  Both CLI and signed ZIP hashes match the [retained inputs](#signed-candidate-and-no-root-update).
  Independent SSH and original packages available. Chooser installed
  with no other launcher selected. Proceed to ordinary removal and a
  fresh standard Root install for RU-02, preserving Chooser ownership.

### Removal failure before Root setup

03:53:19–03:54:06 UTC. The pinned CLI failed No-root removal at
`original-writers-fenced`, before package removal. Read-only status
03:54:33 retained the original cleanup, offering continuation.
The installer recorded `home-settings / destination-unverified`.
Both System Profile values were LG Home. Settings explicitly returned
`defaultApps.home = null`. Chooser present and inactive, no external
manager receipt, no profile override or active launcher. The retained
No-root record matched the original cleanup, with eligibility true
and no prior route proof. Helper remained stopped, all packages present.

Offline replay on the two byte-identical packaged modules
`clean_removal.py` and `install_device.py` reproduced this rejection
with the same observations. The same profile values with explicit
LG Home instead passed the route read. This is a separate failure from
the [A1 report](2026-12-19-issue997-a1-removal.md). An inactive Chooser
without a prior Root manager receipt does not establish a managed Root
install. Preserve the refusal and the original operation. Do not retry
against unchanged inputs or treat a later workaround as a clean pass.

### Active Root power selection

RU-04 remains selected on the supported desktop route. Compared all 89
files in each signed-input Root infrastructure archive (0.31.0 and
0.32.0). Eighteen differed, including `updater/startup_hook.py`.
Desktop provisioning calls `startup_hook.install` and the Updater
uses `install_link`. Version 4 points at a private guard that runs
the package check in the background. Version 3 used a foreground
wrapper. A missing target or a startup ordering failure could leave
Root disabled when the boot services and developer storage first
become available. A same-boot wake never reloads these hooks, a
controlled reboot includes clean shutdown and a fixture cannot verify
the actual mount and service order on AC restoration. Older cold-start
evidence does not cover this startup path. Check active intent, pulses
and effective Home after each selected transition, only when idle.

### Owner-approved LG Home selection and continuation

The owner separately approved saving the value, explicitly selecting
LG Home, continuing the same removal and reverting that preference
when safe. No write during the screen saver. Dismissed the screen saver
using Right. At 03:59:04 saved the original selection privately. One
Settings request set Home to LG Home, with exact independent readback
of the other defaults and unchanged profiles. Chooser remained inactive.
No original journal, marker or package was edited. At 03:59:08–04:00:20
the ordinary installer continued the same removal to restart required
(process idle unverified). This is an assisted continuation. Retain
the failing unassisted case for release review.

04:00:26–04:01:10. Verified software restart by marker loss and
uptime from 581.72 s to 34.57 s. Home settings and both profiles
still LG, no registered CYTV packages, inactive Chooser. At 04:02:06
same installer and original operation verified applications, services,
startup and private cleanup, no temporary files retained and neither
profile pending. At 04:02:15 one network Home from clear Media Player
reached LG at 272 ms, retained through 1274 ms. This cleared the
dependency for RU-02. Started fresh standard desktop setup at 04:02:20.

### Standard Root on C3

RU-02. At 04:04:05 the pinned macOS ARM64 installer completed setup
with package verification, accepted launch and verified startup.
This followed the explicit LG Home workaround above. Root Home and Ribbon
0.32.0, Root Updater 0.6.18 and Screensaver 0.0.8. No pending operation.
At 04:04:19 standard Root was active with verified recovery integrity,
both System Profile destinations and SAM pointing to Root. Guardian
active, both recent pulse files present on four successive samples.
Chooser still installed and inactive, no external manager receipt.
No claim for the separate Homebrew installer. Ordinary launch over
clear Media Player produced a Root popup at 0.275 s through 2.027 s.
Back cleared the popup. One network Home from clear Media Player
showed the Root popup at 0.291 s through 1.513 s. The first UI reader
confirmed a rendered launcher but used an unavailable presentation
controller. Distinguish the window proof from its actual mode.

The Magic Remote sequence began from clear Media Player. At 04:05:39
Root Home appeared in full mode. The correct readback was the document
presentation attribute. Focus moved to Wi-Fi then Settings, panel open
04:05:47 and closed by 04:05:55. Owner reported normal operation for
the requested controls (arrows, pointer, OK, Back and volume indicator).
A system overlay appeared briefly. No separate volume value was read
and no audible assessment requested. No sticking reported.

Three network OK presses on the enabled Preview button showed the real
popup at 2.503, 1.506 and 1.619 s. Back, OK, Back respectively dismissed
it after 0.316, 0.154 and 0.173 s. Focus returned to Preview after each.
At 04:07:13–24 explicit app close removed the window. Ordinary launch
from Media Player showed full rendered Home after 2.519 s, visible
through 4.270 s. One Back left clear Media Player.

### Root power transitions

RU-04. With active verified controls, idle profiles and no System
transaction, one software restart at 04:07:36. The initial paired
read timed out. At 04:08:24 uptime fell from 423.23 to 44.80 s and
the unique marker disappeared. Both pulse files were recent through
four samples and the active routing proof passed. One network Home
from Media Player opened full Root Home at 0.278 s through 1.283 s.
Back and clear Media Player confirmed at 04:08:38.

First remote power cycle. At 04:08:48 the starting card was Media
Player, uptime 68 s. Active Standby at 04:09:11. SSH dropped at
04:09:33. The saved TV briefly did not accept SSH and SSAP could not
establish foreground. At 04:10:15 the first restored session showed
a Root popup with recovery integrity, startup still in progress at
39 s uptime. By 04:10:37 at 63 s the guardian was active, both pulse
files were recent on four samples, active route verified. This power
cycle involved a fresh boot. The initial foreground and first-press
timing were not available during the connection gap.

Second remote power cycle. Active Standby at 04:10:40 with the Root
popup previously visible, SSH dropped at 04:11:02. The owner was asked
to wait two minutes before waking. Exact button time not instrumented.
The first restored readback at 04:13:02 showed a new boot at 32 s
uptime with a Root popup, initially still starting. By 04:13:25 at 53 s
the guardian, effective routing, integrity and four pulse samples all
passed. Owner confirmed CYTV opened in both physical Home sequences.
Both intervals reached standby and resumed via a fresh system boot.
No same-boot Root wake, Quick Start configuration or cause for either
restart inferred from these observations.

AC startup with active controls. No pending operation. Marker created
at 04:13:38, 69 s uptime. Active Standby at 04:14:34. Owner performed
the mains cycle. Root popup visible at 04:15:22 with 32 s uptime.
At 38 s uptime the marker was gone. After startup, active intent and
recovery integrity were true, but the normal installed readback still
reported guardian inactive. The initial local pulse reader failed. A
read-only check of the matching transaction showed both pulse files
advancing, input still `waiting-input`. At 04:16:51–04:17:03 network
Home from clear Media Player presented full Root at 0.550 s through
1.769 s, then Back and clear Media Player. Still waiting for input.
Do not infer a healthy active guardian from the window or pulse age.
RU-04 remains failed for this active health criterion.

RU-03. After preparing Media Player the underlying card was no longer
visible at the first monitor sample. A short Magic Home showed Root at
04:17:43. Owner reported expected navigation and triple Home with
working arrows and stock LG Home after the next press. No transition
to active input was observed before the emergency. The LG Home card
appeared at 04:18:02. At 04:18:11 disabled intent, guardian off, all
three destinations LG. Both the emergency recovery and bound exit
decision recorded escape for this transaction. At 04:18:43 network
Home from Media Player reached LG at 273 ms through 1528 ms. A
successful escape while waiting for input does not establish ordinary
active health.

### Update and rollback gates on C3

Use the [signed inputs](#signed-candidate-and-no-root-update) and unchanged
production clients. First check same-version Engine repair on the fresh
Root candidate. This covers self-replacement with Home control disabled.
The earlier receipt recovery was simulated. RU-05 and RC1193-UPDATE
also require a real retained baseline per eligible edition. Keep original
client, profile, deposit receipts and rollback caches. An unpublished
catalog requires the separate authorized private transport. Recheck
pinned infrastructure, signatures, packages and actual installed state
before reservation. Only the installed worker can submit products.
Continue a supported recovery when indicated by receipts. No forced
interruption, public channel changes or retry of uncertain submissions.

RU-03. Software restart 04:18:55–04:19:57 verified by loss of the
volatile marker and uptime 247.06 to 46.81 s. Intent still disabled.
All selectors LG, guardian off, recovery intact. Single network Home
from Media Player reached LG at 0.275 s through 1.510 s.

- 04:20:11–04:21:02. Standard installer enabled whole-edition updates.
  Verified Engine 1.2.27, code inventory, installed files and three local
  rollback caches. No Engine or product transaction.
- 04:21:10–04:21:55. Private preflight verified the signed catalog,
  engine archive and three target packets against the installed verifier.
  Same-version repair available, no product update offered.
- 04:22:23–04:24:31. Captured the actual running Root profile. Used the
  receipt-authenticated production bootstrap and its own engine worker
  with private signed catalog and archive transport in an isolated QA
  process. No change to the installed code or feed for testing. The
  worker verified the original proofs and produced the actual migration.
  Reservation at 04:23:25, activation 04:23:35, migration with terminal
  04:23:41, both complete by 04:23:48. Ordinary service reported
  complete Engine-only repair, no product transaction or rollback offer.
  Prior cache and all installed component checks matched, same profile
  digest and Home still off. This does not test the public download path.
- 04:25:09–04:25:55. One network OK on the visible Change Home switch
  changed Off to On. Verified active control with guardian. One further
  OK on the same known active switch closed the window connection.
  Readback confirmed disabled intent, guardian off, intact recovery
  and all three destinations LG without another activation. Verified
  repair terminal and idle installers before restarting.

04:25:52–04:26:52. New boot verified by marker and uptime 413.32 to
44.24 s. Normal Off persisted. All three profiles still stock. Network
Home from clear Media Player reached LG at 278 ms through 1278 ms.
Reuse the [frozen controller checks](#pinned-controller-and-other-fixture-evidence)
and the matching escape decision for watchdog coverage. No forced live
observer fault. RU-02 passed within the selected controls, RU-03 passed
with watchdog fault tests on the host. RU-04 retains the failed active
health criterion. Engine repair passed. No remaining independent check
requires this fresh installation. RU-06 needs ordinary removal of the
actual candidate with its repaired supervisor. The retained upgrade in
RU-05 requires the prior published client. Use the supported computer
transition. Do not disconnect SSH intentionally or manufacture a pending
reinstallation. Keep #1219's interrupted transport coverage on fixtures.

RU-06. Official removal 04:27:02–04:28:05 requested restart because
process idle could not be established. Software restart 04:28:14–04:29:02,
uptime 134.92 to 40.10 s, marker gone. All three destinations LG.
Chooser installed and inactive. The same operation completed at
04:29:13–04:30:09. Application, service, startup and private cleanup
verified, no temporary files left or pending operation on either profile.
Network Home from Media Player reached LG at 273 ms through 1517 ms.
No separate stock ribbon on this C3. This was ordinary removal and a
separate retained-version install, not the interactive reinstall wizard.
No live loss of the SSH reply was induced.

### Signed Root update and retained rollback

RU-05 and RC1193-UPDATE, same C3 and trusted macOS ARM64 connection.
Published v1.35.0 CLI 0.29.0, unchanged SHA-256 from the [initial
verification](#signed-candidate-and-no-root-update). Installation
04:30:19–04:32:08. Root and Ribbon 0.31.0, Root Updater 0.6.17 and
Screensaver 0.0.8. Recovery and active guard verified. One network Home
from Media Player opened full Root after 514 ms through 1.760 s.
Back returned control. At 04:32:38–04:33:25 the original CLI installed
System Updater with Engine 1.2.26. Verified pinned infrastructure,
installed files and the three original local rollback hashes below.
No Engine or product transaction pending.

| Local component | Version | SHA-256 |
| --- | --- | --- |
| root | 0.31.0 | `770852ad275e4ed51947e0c9a921a7110666c08119f780c3070b404c04e1fcc1` |
| root-updater | 0.6.17 | `1f99b51e25a7ab747189c93132313b6ca29267066ed152f66116cfbd4aa48fd9` |
| root-infrastructure | 0.31.0 | `52909173ca378eefb4182a9d7a32f2d7e9bcbc2a61ff81ecc6d8e5876c50e456` |

The installed v1.35.0 client accepted the signed offer at 04:34:19.
The private QA transport supplied only the verified offer and signed
archive bytes. Prior and candidate packages passed original inspection,
existing cache conflicts were not permitted. The original exclusive
cache writer published missing signed packages under its ownership lock.
The original bootstrap reserved the transaction with the live profile
at 04:35:33. The worker used private transport with its standard input
closed to TV commands. Installed policy, proof checks, journals, worker
logic, launch health and recovery service stayed unchanged.

At 04:36:03 the supervisor migration was complete. The descriptors
were identical, so the verified unchanged branch required no supervisor
package submission. Product backup at 04:36:47, installing 04:37:12,
three successful terminals observed by 04:38:15. Verifying 04:38:46,
product and Home complete by 04:39:29. Same operation throughout.
At 04:40:07 verified signed component hashes, installed files, original
rollback caches, same profile digest, active guard, Engine 1.2.27 and
the service rollback offer. A host routing wrapper stopped before sending
a key. The corrected observation at 04:40:28 showed full Root Home after
one network Home from clear Media Player at 793 ms through 2019 ms.
Back cleared the popup.

| Signed Root component | Version | SHA-256 |
| --- | --- | --- |
| root | 0.32.0 | `304a02be2ddf53a68b183896268ab46ca3978160fcbcdba5ac08313b0c5e6b53` |
| root-updater | 0.6.18 | `b46fcae0f7b501be4b10eb66cff5d55e1dc0a636d1e6c5d3e39d114f0a400398` |
| root-infrastructure | 0.32.0 | `8249120e6ae02dcaf37fb4a4dc4e0b356ae65abdcb698254a1e6d3e976a073a6` |

Owner confirmed normal Magic controls on the live signed upgrade.
Full Home at 04:40:47, navigation to Settings at 04:40:54, panel open
04:40:55 and closed 04:40:56. Reuse the identical candidate controls
for escape and volume indicator from RU-02 and RU-03. No claim for
sound. No other independent selected check needs this updated state.
Interrupted-reply fixtures cover the forced interruption branch. Keep
the TV on and request one ordinary retained rollback. Read its original
journal even if the UI cannot recover the reply.

04:41:27–04:41:49. The running Home service showed rollback
available. Called its ordinary rollback once. The UI RPC reported an
error, an unconfirmed outcome. At 04:41:59 readback showed rolling
back. No resubmission. At 04:43:33 all three rollback terminals were
present. Verifying at 04:43:58. Product rolled back at 04:44:23 and
Home rolled back by 04:44:35. This exercises the service response and
real operation, not an assertion about the wording of a visible dialog.

At 04:45:14 verified the same operation, six successful terminal
records, original active component hashes, cached files, installed
files, profile digest and active protection. Root 0.31.0, Root Updater
0.6.17 and infrastructure 0.31.0 returned. Engine stayed at 1.2.27,
as expected. No further rollback offered. Screen saver dismissed.
At 04:45:29 one network Home from clear Media Player showed full
Root 0.31.0 at 515 ms through 1763 ms. Back cleared the popup.

Owner confirmed working Magic Home and controls after rollback.
Observed full Home at 04:45:44, navigation, Settings open 04:45:49
and closed 04:45:50. RU-05 passed on this Root route with the lost
rollback acknowledgement recorded. No further independent check
requires the retained Root state. For RC1193-UPDATE, the No-root
transition needs the earlier published Home, Helper, matching Home
Updater and a No-root supervisor baseline. The Root operation cannot
supply those. Use the same verified installer to retire the restored
Root set before switching editions.

### Returning to the No-root update baseline

04:46:05–04:47:09 UTC. The ordinary candidate installer required a
restart during removal of the restored Root set because idle state
was unverified. Restart 04:49:17–04:50:08, marker gone, uptime
1258.76 to 42.75 s, no CYTV packages, three LG selectors and Chooser
still installed and inactive. Continued the same removal at 04:50:17.
By 04:51:10 private cleanup and clean removal verified, no pending
operation. Network Home from Media Player reached LG at 313 ms,
retained through 1531 ms.

RC1193-UPDATE needs the [published No-root setup](../UPDATES.md)
on the rooted C3. Preserve the actual Home profile, installation fence
and matching rollback caches. If ordinary install omits the matching
Home Updater, use the verified published installer payload and its
independent terminal observer before supervisor setup. Check usable Home
both ways. Keep the same transport and interruption limits as for Root.

- 04:51:18–04:53:14. Published macOS ARM64 CLI v1.35.0, No-root
  over existing root SSH. Verified Home and Ribbon 1.26.0, Helper
  0.11.14 running and Screensaver 0.0.8. No pending install. No
  Home Updater in this installation.
- 04:53:34–04:55:36. The QA wrapper failed to compile before
  submission. Confirmed absent package, reproduced the indentation
  error locally, corrected the wrapper and checked the completed
  transition fence without a package. Dismissed the screen saver.
  One install of the verified v1.35.0 Home Updater 0.6.17 IPK
  (`12990230ae12f9a2cde83f954fae272b2484045ae9911dbc8513e07b490ce4e3`).
  Verified the independent terminal and unchanged installation fence.
- 04:55:43–04:56:28. Published System setup, Engine 1.2.26, installed
  set and three matching original caches verified. No update journal.
  One network Home from clear Media Player went via LG to the Home
  popup at 784 ms, retained through 2011 ms.

### Signed No-root update and rollback

RC1193-UPDATE, same project C3, FHD, selected macOS ARM64 installer
and [private signed bytes](#signed-candidate-and-no-root-update).
At 04:56:34–04:56:59 the published verifier admitted v1.36.0 and
checked all three packages. Captured the actual running profile.
One verified private update at 04:57:06, preparing by 04:57:39.
Engine migrating 04:57:46, Engine complete by 04:58:05. Supervisor
unchanged. Three install terminals at 04:58:36. Product and Home
complete at 04:58:48. At 04:59:06 confirmed the same transaction,
proof, active files, intact original cache, identical profile digest
and Engine 1.2.27. Rollback offered. Helper running, no Stop or
watchdog marker. Network Home from clear Media Player went via LG
to CYTV at 1009 ms, retained through 2271 ms.

| Signed No-root component | Version | SHA-256 |
| --- | --- | --- |
| home | 1.27.0 | `773221e643e4d4fcad380b190d4c6ef28332df47d2698ad5b4ef80c649ee30db` |
| helper | 0.11.15 | `039c3957374e960a71cdde3c883dcd97e7af4f3b0983b2d4c7b6e28f97597f19` |
| updater | 0.6.18 | `d6aebb16e80d78877c7e3474e71b62dee6559a8b9eab19e59af4eb962e8645e4` |

This checks reactivation after the signed update. Keep physical
controls and power evidence from N3–N5 for the same FHD Home and
Helper, including failed observations. The owner deferred listening.
The [interruption fixtures](#packaged-ok-hold-and-retained-client-checks)
remain limited to their inputs. No independent selected check still
needs the updated installation. Use one ordinary rollback from Home.
Inspect the original journal if the UI loses the reply.

At 04:59:37–04:59:47 the running service offered rollback and
returned rolling back on one request. Three rollback terminals at
05:00:14. Both product and Home rolled back by 05:00:26. At 05:00:43
the original installed files, rollback cache, live profile digest,
all six terminal records and signed transaction matched. The unchanged
supervisor required no additional submission. Home 1.26.0, Helper
0.11.14 running and Home Updater 0.6.17 restored. Service no longer
offered rollback. Network Home from clear Media Player went via LG
to the CYTV popup at 761 ms, retained through 1774 ms. This route
used network input. No new physical or sound claim.

### Restore the project C3

No remaining independent selected case needs this No-root installation.
The product rollback left Engine 1.2.27 and the optional update services
on the C3 by design. They were absent [before final acceptance](#c3-acceptance-session-on-24-december).
The owner authorized ordinary removal, restart and return to the
published pair. Preserve the observed results, use normal removal
for the test Engine, reinstall only the published set, restore
explicit Stop, check the saved Home preference and verify stock
routing. This is cleanup of the private update environment.

05:01:11–05:01:19. With System Updater present the No-root
installation requested the saved Root connection before removal.
The retained goal was `root-access-required`. The standard Root
workflow recognized the same TV and related No-root goal. At
05:01:48–05:02:31 it required a restart for resident installer
evidence. Restart 05:02:47–05:03:38, marker gone, uptime 806.33 to
42.66 s. Verified LG selectors and stopped Helper. Packages still
present at that point. Continued at 05:03:43. By 05:05:00 the
installer confirmed verified clean, including private cleanup and
both pending operations cleared. No temporary files retained. One
network Home from Media Player reached LG at 276 ms through 1277 ms.

Reconciliation also found a separate physical Preview observation
in the [integration notes](#remaining-evidence). Three measured
network repeats covered the intermittent service symptom in
[#1189](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/1189).
The Magic controls check in RU-02 covered the Home and Settings
surface. The earlier conclusion that no additional Root input
remained overlooked the distinction for Preview. No claim for
repeated Magic activation on this build from the network results.

At 05:06:39 there was no installed test Engine or CYTV package.
Other default settings and both profiles matched the saved values.
At 05:08:03–05:09:58 the published v1.35.0 CLI restored No-root
Home and Ribbon 1.26.0, Helper 0.11.14 and Screensaver 0.0.8. The
ordinary Restore action at 05:10:06–05:10:14 stopped Helper.
No new Root installation was made while awaiting the Preview decision.

At 05:10:25 the screen saver stopped the preference check before a
write. Verified the retained value, inactive Chooser, both profiles
and stopped Helper. Dismissed the screen saver and remaining popup.
At 05:11:04–05:11:10 a single Settings request restored the original
null Home value. Checked the other defaults and both profiles for
exact equality. At 05:11:19–05:11:22 one network Home from clear
Media Player reached plain LG Home at 271 ms through 1535 ms.
At 05:11:35 no CYTV overlay, no pending operation in either profile,
Stop marker present, no watchdog marker, LG Home in both profiles,
Chooser installed and inactive, no optional updater in the installed
set. The restored null setting still has the removal risk above.

### QA exit reconciliation for 51622575349 attempt 1

Use the [original scope](#before-freeze-and-device-acceptance),
[frozen checks](#selected-artifact-checks-for-v1360) and all
[12 device rows](#device-cases-before-installation). Same project
OLED55C3RLA, firmware 43.21.71, SDK 11.2.0, Magic Remote (model
unknown), macOS ARM64, existing Root SSH. See the [installer
digest](#c3-acceptance-session-on-24-december), [signed inputs](#signed-candidate-and-no-root-update)
and the [24 December checkpoint](#qa-reconciliation-at-the-owner-pause).
Results apply to this C3 and the specified input paths.

| Case | Result | Observations and limits |
| --- | --- | --- |
| N1 | Pass | [Upgrade and static files](#signed-candidate-and-no-root-update), retained Stop, stable stock Home. See the separate removal failure below. |
| N2 | Pass within scope | [Magyar persisted and Automatic restored](#signed-candidate-and-no-root-update). No original browser snapshot. [Ribbon refusal](2026-12-24-no-root-ribbon-reinstall.md) is a host result. |
| N3 | Fail | [Playback continued](#signed-candidate-and-no-root-update), [one Live TV route missed](#live-tv-physical-settings-input-and-power-selection), [held OK advanced to a switch](#packaged-ok-hold-and-retained-client-checks). Physical short Home, Back and Settings handoff worked. |
| N4 | Pass | [Physical triple Home](#no-root-cold-start-and-emergency-exit), transient overlay, Stop, release and subsequent stock Home verified. |
| N5 | Pass | [Standby, restart, deliberate Stop and Start](#no-root-power-and-stop) and [AC startup](#no-root-cold-start-and-emergency-exit). Suspended rejection branches also have controller fixtures. |
| RU-01 | Reused | [Runtime, W17, migration and adapter evidence](#pinned-controller-and-other-fixture-evidence). No hardware promotion outside the modern stock backend. |
| RU-02 | Fail | [Setup, integrity, relaunch, Magic controls and three network Preview repeats](#standard-root-on-c3) passed. [Two physical Preview attempts](#ru-02-physical-preview-follow-up) produced no popup in a different foreground state. |
| RU-03 | Pass | [Physical emergency release](#root-power-transitions), [stock Home and explicit Off through restart](#update-and-rollback-gates-on-c3). Watchdog fault coverage on host. |
| RU-04 | Fail | [Active restart and both standby intervals](#root-power-transitions) recovered via new boots. After AC restoration, controls responded but active guardian verification failed. |
| RU-05 | Pass within scope | [Signed Root and retained rollback](#signed-root-update-and-retained-rollback), profile, terminals and owner-confirmed controls. One lost rollback acknowledgement. Interrupted replies on fixtures. |
| RU-06 | Pass within scope | [Clean removal and LG Home](#update-and-rollback-gates-on-c3), [retained setup](#signed-root-update-and-retained-rollback) and [second cleanup](#returning-to-the-no-root-update-baseline). No injected live disconnect. |
| RC1193-UPDATE | Pass within scope | [Engine repair](#update-and-rollback-gates-on-c3), [Root](#signed-root-update-and-retained-rollback) and [No-root](#signed-no-root-update-and-rollback) signed transitions and rollback. [Retained client simulations](#packaged-ok-hold-and-retained-client-checks) and [interruption fixtures](#pinned-controller-and-other-fixture-evidence) supplement private transport. No public OTA test. |

Twelve rows selected. Eight observed passes, three observed failures
and one covered by matching evidence. No blocked rows, no whole-case
deferrals and no remaining independent untested cases. Audible sound
is the sole approved subcase deferral. In RU-02 the first Preview
never appeared, so closing and reopening that popup was impossible
in the physical sequence. Count the failure. Keep the successful
network repetitions as separate observations. The failure inventory
is complete. These counts do not establish an all-pass result.

Across the eight original RC1193 parent IDs, PAIR reuses the
[P00 transition](#pre-dispatch-results), ENGINE and PROFILE passed
within scope, POWER passed the selected cases and UPDATE verified
the private transitions. HOME and ROOT retain the N3, RU-02 and RU-04
failures. DELIVERY passed its [build and installer audit](#installer-audit)
but retains an additional unassisted removal failure. This cross-cutting
finding remains separate from N1's upgrade and RU-06's Root removal.
The opt-in Homebrew installer and unqualified backends remain outside
promotion.

### Consolidated findings for release review

1. N3. The owner observed a held Magic OK opening a category and
   toggling a setting. Unflagged repeated keydowns reached a write in
   both packaged No-root versions. The actual repeat flag and final
   value of the affected setting are unknown.
2. N3. One network Home from Live TV had no CYTV popup within 12 s.
   An earlier network attempt and the physical press succeeded.
3. N3. The silent LG browser movie progressed behind full Home.
   A separate Pause reply indicated success but the movie only stopped
   on a further command with the popup dismissed. No inference about
   audible output or other players.
4. RC1193-DELIVERY. [Unassisted No-root removal](#removal-failure-before-root-setup)
   failed with null Home, two LG profiles and an inactive Chooser.
   [Explicit LG selection](#owner-approved-lg-home-selection-and-continuation)
   let the same removal finish. This assisted outcome leaves the
   original refusal unresolved.
5. RU-04. After mains restoration, fresh pulses and visible Root Home
   coexisted with `waiting-input` and an inactive guardian readback.
   Emergency escape still worked. Actual protection remains unconfirmed.
6. RU-02. Physical Preview did not open with two LG cards behind the
   Root popup. Track this state separately in [#1222](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/1222).

Track the [Root rollback response](#signed-root-update-and-retained-rollback)
separately. The request lost confirmation while the operation proceeded.
The recorded terminal state, matching files and Home verified recovery.
Do not infer the on-screen dialog wording or count the reply as a
second rollback. Preserve the earlier status readback limitations and
transient emergency overlay. No public feed, new Homebrew promotion,
other firmware or legacy hardware claim. Timing is in the
[release PR](https://github.com/Razdva122/clean-your-tv-lg-webos/pull/1193).
Active time per issue was not measured.

### RU-02 physical Preview follow-up

05:13:33 UTC. The owner selected the physical check now and confirmed
presence at the C3. This resolved the earlier scope question. The three
network attempts cannot demonstrate physical Magic OK and Back input
on repeated previews. The published No-root service cannot exercise
Root's Preview session lifetime. This specific missing observation
requires the pinned standard Root installation again. Use the already
approved temporary LG selection with exact matching backup, ordinary
removal and the same pinned CLI. Keep the prior power and signed update
results. Do not repeat those cases. During the transition the owner
requested that the TV stay in its final test state. This supersedes
the earlier return plan for this follow-up.

At 05:14:08–05:14:14 confirmed the exact original selection and
both profiles before one explicit LG selection. No other default
changed. The ordinary No-root removal at 05:14:18–05:15:05 requested
restart for resident installer evidence. Screen saver prevented the
initial restart check. After Right, one software restart at 05:15:49,
uptime 777.35 to 38.88 s, marker gone at 05:16:36. Helper stopped.
At 05:16:51–05:17:56 the same operation completed, application,
service, startup and private cleanup verified. No outstanding install
on either profile. Checked the pinned CLI digest again before setup.

Installation 05:17:56–05:19:44 with macOS ARM64 CLI 0.30.0 from
51622575349:1. Verified by 05:19:54 on the same C3. Standard
Root Home and Ribbon 0.32.0, Root Updater 0.6.18 and Screensaver
0.0.8. Both installers idle. Active intent, routing, guardian and
recovery integrity verified in this fresh state. This does not
resolve the separate RU-04 cold-start failure.

Dismissed the LG screen saver, opened Settings with network keys
and focused the enabled Preview button at 05:20:14. Full mode,
live Root 0.32.0. Kept the installed scene and settings unchanged.
The Clock only card was not selected. This targets physical input,
repeat activation and dismissal on the same Preview service. The
original report used Clock only. Began passive window and focus
observation at 05:20:21. No synthetic OK or Back during the manual
sequence.

Owner reported two attempts using Magic, neither showed Preview.
The observer registered no Screensaver popup or LG screen saver
transition during that interval. At 05:21:46 and 05:22:17 Settings
remained visible with the enabled Preview button and document focused.
No matching preview-unavailable message at the second sample. No
instrumented keydown or click trace for these attempts. No conclusion
about exact key timing or a transient error message.

At 05:22:44 the installed read-only screensaver status showed active
healthy ownership, enabled saver, positive lifetime and popup installed,
but `foregroundOwn`, `foregroundForeign` and `popupOwn` were false.
LG Home and Live TV cards reported non-normal views below the Root
popup. The earlier successful network attempts had a single Media
Player card. The installed foreground predicate matched the frozen
source by SHA-256. Ended the local observer at 05:22:50. No keys,
restart, edition change or rollback after the owner input.

The differing card state confounds any attribution to Magic. Check
the exact foreground predicate offline with these two shapes. The
existing one-card media control alone does not cover this observation.

At 05:23:14 a local replay used the [matching runtime](../../root-edition/runtime/intent_runtime.py)
with reduced surface records. The Root popup above one normal Media
Player or LG Home card was eligible. Two normal cards, one non-normal
card and two non-normal cards were each ineligible. This tests the
application's foreground rule, without claiming which state was
reported at the moment of either press or why webOS presented those
views. No further TV run needed to observe the failure.

The maintainer selected separate follow-up [#1222](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/1222)
for this initial Preview failure. Keep [#1189](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/1189)
for latency and missed repeats after dismissal. The delivery inventory
does not claim a fix for #1222. The C3 was left in standard Root 0.32.0
on Settings with Preview focused, as requested.

### Maintainer release decision

On 25 December at 05:27 UTC the maintainer explicitly authorized
v1.36.0 from [51622575349 attempt 1](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/51622575349/attempts/1)
with the [recorded limitations](#consolidated-findings-for-release-review).
Keep N3, RU-02 and RU-04 failed. The held OK, continuing playback,
missed network Home, assisted removal, physical Preview failure and
unconfirmed active protection after AC remain open findings. Root
Home routing and emergency release worked after AC. Keep the lost
rollback acknowledgement separate from the verified restoration.
Listening remains deferred. No broad compatibility or hardware
promotion follows from this decision.

The [release notes](../RELEASE-1.36.0.md) describe these limitations.
Only documentation and release metadata changed after the build pin.
The release workflow verifies the final published descriptors, packages
and feeds separately. No TV action was taken for publication.
