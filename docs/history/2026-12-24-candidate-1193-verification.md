# Candidate #1193 verification, 2026-12-24

[Draft release PR](https://github.com/Razdva122/clean-your-tv-lg-webos/pull/1193) · [Integration rules](../RELEASE-FLOW.md#verification-ledger-and-repeat-rules)

The published base is [v1.35.0](../RELEASE-1.35.0.md) at `f7938e98`.
Integration began on `492239df`. The [release plan](../../release-plan.json)
owns the PR and issue inventory. All times below are UTC+00:00.
These are development checks. There is no selected release build or TV acceptance.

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
#133. Recovery after losing the removal reply is separate work. The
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
