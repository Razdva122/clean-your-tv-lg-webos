# Candidate #1053 verification, 2026-12-11

[Release PR](https://github.com/Razdva122/clean-your-tv-lg-webos/pull/1053).
Times use UTC+05:00. The exact original handoff time is unknown. The first
observed continuation check began at 12:49:31. The maintainer expanded the
candidate scope at about 12:49:41 and confirmed that a physical TV is unavailable.

The published base is v1.34.0 at `676869aa`. The open draft was at `4aef4276`,
including #1054 (publication/notification separation) and #1064 (PR policy
trigger changes). Joint integration at `bb9fa26c` preserves the implementation
heads below. It excludes #890 and leaves version selection for freeze, including
the early version edits in #1060.

| PR | Head | Delivered behavior in the integration snapshot |
| --- | --- | --- |
| #1056 | `128d2b76` | Report nonstandard Root KeyFilters and missing targets. #875 remains unresolved. |
| #1057 | `526be9bb` | Include the matching Root supervisor recovery decision. The cause of #859 remains unresolved. |
| #1058 | `27ca7ed0` | Open full Root Home on ordinary relaunch and keep Home-key Ribbon routing. |
| #1059 | `d0756255` | Add Clock only and improve clock overlays, preview and remote focus. |
| #1060 | `2b074371` | Read a stable guardian heartbeat snapshot during atomic replacement. |
| #1061 | `3c3cbe09` | Export measured storage shortfalls. #410 remains open. |
| #1062 | `833fd6d8` | Rotate Ambient glow clock styles and dim them at night. |
| #1063 | `361f5578` | Disable power-on start when Home Helper stops and re-enable on an explicit start. The foreground redirect in #686 remains separate. |
| #1065 | `323f7fb9` | Preserve Root operation identity and report passive package evidence. The outcome of the reported #410 attempt remains unknown. |

## Selected verification and acceptance

| Case | Expected behavior | Observed result or dependency |
| --- | --- | --- |
| RC1053-DIAG | Shared installer diagnostics preserve operation identity and export fixed, redacted summaries. | Host checks passed on the integration snapshot. The Root installer suite ran 313 tests with three skips. Diagnostic context, export and storage suites ran 96 tests successfully. |
| RC1053-UI | Both editions show the selected screensaver, retain preview focus and render the four ambient clock styles and night dimming. | Chrome passed settings, renderer lifecycle, personal media and clock styles. Chromium passed settings and clock styles. On the #1059-only renderer the clock styles test failed at its initial digital style assertion, then passed after the conflict resolution. |
| RC1053-ROUTING | A plain Root relaunch opens full Home and Home-key parameters still open Ribbon. Helper stops keep their latch and stop power-on starts. | Combined Root window and Helper watchdog checks passed (116 tests). |
| RC1053-PULSE | A checked guardian snapshot survives concurrent rename. Missing, stale, unsafe or foreign pulses fail closed. | The original test passed an exception instance to `assertRaises`, causing two fixture errors. After correcting that assertion, all 18 persistent-health tests passed. |
| RC1053-ENGINE | The candidate Engine has matching bytes at the published version or a valid version bump. | `scripts/check-engine-transition.py` verified both archives at 1.2.25 with SHA-256 `78a16247296840b03d9ec2a8a58c43746910a6607b6400690da4d3e92230372b`. |
| RC1053-TV-HOME | With an app in front, ordinary relaunch opens full Root Home and a physical Home input opens the expected Ribbon. | Blocked by lack of a physical TV. #1058 records the earlier failure on an OLED55C3RLA, firmware 43.21.71 / SDK 11.2.0, with Root 0.30.0. It is not acceptance of these artifacts. |
| RC1053-TV-SAVER | Remote OK and Back work on actual popup and inline screensavers and restore preview focus. | Blocked by lack of a physical TV. Browser results cover the simulated paths. TV model, firmware, remote and final artifact are unselected. |
| RC1053-TV-PULSE | Root deployment or recovery with a busy guardian reaches healthy state without losing control. | Blocked by lack of a physical TV. The snapshot race harness does not observe a real deployment or recovery. |
| RC1053-TV-BOOT | After triple-Home Stop the Helper stays off on power-on; explicit Start restores the saved start path. | Blocked by lack of a physical TV. The predecessor package observation in #1063 does not cover this Helper archive. Standby and AC cold boot remain unverified. |
| RC1053-TV-ROLLBACK | Published Home works with the exact changed Helper package during rollback. | Blocked by lack of a physical TV and a final versioned Helper archive. This device evidence is a pre-dispatch requirement when Helper changes. |

The five host/browser/Engine cases above passed. Five physical cases are
blocked, with zero approved deferrals. The exact final packaging, full
candidate CI, signing and delivery checks are still future release gates.
No final build is pinned. The Linux CLI, four Root packages and two
factory ARM Node/QEMU passes reported at handoff belong to `1f656fa3`.
They are preliminary and do not cover the enlarged source or identify the
bytes of a final package. The reported tests' exact timestamps, firmware
identifiers and package hashes were not supplied at handoff.

## Integrated CI and offline follow-up

The [first joint run](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/48741025106)
reached the screensaver browser fixture on Linux. A six-second virtual-clock
advance let Home's deadline expire before regularly posted messages from the
cross-origin renderer reached Home. The fixture now advances one second at a
time and waits for each real heartbeat before continuing. The updated Chromium
settings fixture passed locally. It still checks that a frozen renderer loses
its subscription and Back returns focus to Preview.

The compiled Helper passed on host Node 23.11.0 and exact Node 0.12.2, including
the compiled controller watchdog/Stop checks. The passive Root and capabilities
suites ran all 52 tests on the same host with Node 0.12.2 enabled. Companion
package checks passed (three tests). These are host or fixture results.

## Source integration

Joint [Tests run 48741935559, attempt 1](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/48741935559)
passed the selected Linux, macOS and browser checks at source `2a6956e4`.
The [frozen desktop runtime workflow](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/48741935674)
passed on Windows and macOS. GitHub merged the nine original PRs through
[#1066](https://github.com/Razdva122/clean-your-tv-lg-webos/pull/1066) into
`release/next` at `2c4a626b`. The merge tree exactly matches the tested
source. #890 remains open and outside the release. Physical acceptance,
the versioned full candidate and publication remain pending.

## Timings

| Stage | Started | Ended | Elapsed | Evidence |
| --- | --- | --- | --- | --- |
| Candidate and scope reconciliation | 12:49:31 | 12:52:07 | 2m 36s | GitHub inventory and fetched PR heads, scope expanded at about 12:49:41 |
| Joint merge and renderer conflict | 12:52:07 | 12:53:49 | 1m 42s | `bb9fa26c` and the existing clock regression |
| Local acceptance | 12:53:49 | 12:59:07 | 5m 18s | Host diagnostics, watchdog, guardian, Chromium/Chrome and signed Engine checks |
| Integrated Tests, attempt 1 | 13:06:45 | 13:25:56 | 19m 11s | Passed all selected Linux/macOS jobs and browser checks |
| Source integration | 13:25:56 | 13:26:54 | 58s | Merge #1066, all nine original PRs verified as merged |


## 2026-12-12 Root installation follow-up

Candidate #1053 incorporated #1068, #1070 and #1071 through #1073 at
`bf58a83d`. The resulting product tree matches the tested joint
source `e0fb0d43`. #1069 is the issue linked to #1071. #890 remains
deferred.

- #1068 preserves independently verified package evidence when another source
  is unreadable. A public #410 status result on the 60UJ6050-UA reported an
  unsafe manifest read and still had no attributable package receipt.
- #1070 records the structured category and numeric code of an explicit
  webOS rejection when independent completion is unavailable. The dev CLI
  and offline replay establish diagnostic behavior. They do not establish the
  earlier reply or the success of the original installation.
- #1071 stops a fresh or replacement Root Beta setup before submission on the
  measured W17P appinstalld. The factory 06.10.50 VM and host preflight support
  the guard. The original #1069 operation on the 43UJ635V-ZF remains unresolved.

All 104 focused tests passed on the joint source, including passive status
with Node 0.12.2, Root Beta and product recovery diagnostics, the native
driver, installation replies, preflight and locale strings. Selected joint
Linux/macOS/browser and Windows fixtures passed. The separate frozen desktop
installer runtime workflow passed on Windows and macOS.

The added installer guide paragraphs cover the preflight stop and saved
connection recovery in the supported languages. The developer guide records
the W17P factory evidence. README and the stable version metadata are
unchanged pending freeze.

The Engine transition check on the joint source authenticated the published
v1.34.0 Engine 1.2.25 and rejected the candidate archive with
`Engine changed without version bump`. The Root support files are included in
the Engine and Root Updater setup bundle. Propose Engine 1.2.26 at freeze,
then rerun the signed comparison. Check the independent Updater package
version and reuse separately from its setup support bundle. The existing
Helper/rollback gate and five blocked physical cases still apply. No full
candidate was dispatched or pinned, and no new hardware result is claimed.

| Stage (2026-12-12, UTC+05:00) | Started | Ended | Elapsed |
| --- | --- | --- | --- |
| Scope reconciliation and local joint source | 09:34:39 | 09:36:24 | 0:01:45 |
| [Joint Tests, attempt 1](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/48931725871) | 09:37:16 | 09:58:52 | 0:21:36 |
| [Frozen desktop runtime, attempt 1](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/48931725834) | 09:37:16 | 09:42:40 | 0:05:24 |
| Source integrated through #1073 | 09:59:38 | 09:59:38 | 0:00:00 |

Elapsed from this follow-up handoff to integration: 0:24:59.
There was no owner wait or device session.

## 2026-12-12 Root replacement and support review

[PR #1074](https://github.com/Razdva122/clean-your-tv-lg-webos/pull/1074)
merged at `8902e4a2`. Its Git tree matches the tested `91b42ccd`.
Both Root paths check capacity before cleanup and again before delivery.
The second check can stop a replacement after removal has completed.
The installer reports joint disk and RAM shortfalls, recorded native close
failures and selected No-root Home scenarios. Weekly review separates measured
effort from counts and unverified title matches. The installer diagnostics
guide records the checks and review procedure.

The follow-up passed 275 focused local tests for Root, storage and recovery
and 126 for diagnostics, CI scope and support review. The previous trusted
[policy workflow](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/48947103350)
on main still failed to start. #1064 awaits rollout. No full candidate build,
physical acceptance or version change here. Rebuild the affected installer,
Android, Root and Engine payloads at freeze. #410, #1033, #1034 and #1036
remain open pending evidence for the original symptoms.

| Stage (2026-12-12, UTC+05:00) | Started | Ended | Elapsed |
| --- | --- | --- | --- |
| [Tests, attempt 1](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/48947074748) passed | 12:28:07 | 12:48:34 | 0:20:27 |
| [Desktop runtime, attempt 1](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/48947074725) passed | 12:28:07 | 12:35:40 | 0:07:33 |
| [Website and preview, attempt 1](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/48947074781) passed | 12:28:07 | 12:30:44 | 0:02:37 |
| First recorded integration check through merge | 14:08:47 | 14:10:19 | 0:01:32 |

The exact handoff time is unknown. The CI runs preceded this integration
request. No owner wait or device session occurred.

## 2026-12-12 Direct Root recovery and diagnostics

[PR #1075](https://github.com/Razdva122/clean-your-tv-lg-webos/pull/1075)
merged at `61bf8a0d`, tree identical to `26ef6c59`. All 13 guides now describe
password-capable read-only status and the conditional LG Home option. The
[W17P replay](../development/TV-DEVELOPMENT.md#w17p-root-beta-package-completion)
used the factory ARM Node.js runtime with synthetic journals. Local SSH
replay kept profile bytes unchanged, allowed one hidden password prompt on
the pinned connection and sent no commands with a mismatched pin or when a
required password prompt was disabled. Host tests reject missing or foreign
request evidence, changed files, active routing and failed recovery integrity.
No owner's TV was accessed. The original #1069 submission remains unresolved.

At freeze include the changed installer, Android and Root deployment payloads.
Check the published packaging and Engine transition against the selected inputs.
The [feedback run](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/48958528511)
uses separate metadata. It grants no candidate acceptance. Its optional
Homebrew job lacked Pillow. The [release policy workflow](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/48959592490)
on main still failed at startup. No version selection or physical TV session.

| Stage (2026-12-12, UTC+05:00) | Started | Ended | Elapsed |
| --- | --- | --- | --- |
| [Tests](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/48958479898) passed | 14:35:11 | 14:55:39 | 0:20:28 |
| [Desktop runtime](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/48958479837) passed | 14:35:11 | 14:40:57 | 0:05:46 |
| [Website and preview](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/48958479877) passed | 14:35:11 | 14:37:47 | 0:02:36 |
| Tests completed through merge | 14:55:39 | 14:56:02 | 0:00:23 |

## 2026-12-12 Home Chooser integration

[PR #1067](https://github.com/Razdva122/clean-your-tv-lg-webos/pull/1067)
merged at `57afc4dc` for [#997](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/997).
Root setup offers the extra choice only when Home Chooser is installed.
Home Chooser owns the Home button in that mode. The installation, maintenance,
CLI and 13 localized guides cover setup and returning to LG Home before removal.

The Chrome regression failed with a saved Root target after removal from a
computer. At `39f28f77` the Homebrew UI and bridge tests passed. An idle,
clean inspection clears the target. On the initial integration with `ac7b8cae`,
175 installer and 108 Root tests passed. After #1075 changed shared setup
and deployment code, the updated integration passed 264 focused tests plus
the one skipped passive check run separately with Node 0.12.2. The resulting
tree `fcb0be1f` matches the merge. The two test selections overlap.

The PR's Windows fixtures, Windows desktop runtime, Linux runtime, browser
and preview checks passed. The macOS jobs were outstanding at merge.
The [policy workflow](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/48960296332)
on main failed at startup and GitHub rejected a retry. The local routing
check confirmed the PR targeted `release/next`.

The [Windows feedback build](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/48961794371)
uses `27bfc726`, a direct child of the merge with four metadata and
documentation changes only. Windows host, payload, runtime and extracted
desktop checks passed. The executable contains `cytv.home_chooser`.
[Feedback requested](https://github.com/Razdva122/clean-your-tv-lg-webos/pull/1067#issuecomment-7649912046)
with the [Windows x64 desktop artifact](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/48961794371/artifacts/16611119112)
(`sha256:a703d079322b71d88c29889b46164cd74586403c419b44ffbe1481ea9964da70`).
The optional Homebrew packaging job lacked Pillow.
No device evidence or candidate acceptance is claimed. Physical
Home routing through Home Chooser, return to LG Home and behavior across
standby and cold boot remain unverified.

| Stage (2026-12-12, UTC+05:00) | Started | Ended | Elapsed |
| --- | --- | --- | --- |
| [Windows desktop runtime](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/48960082827/job/150587379083) | 14:54:12 | 14:57:26 | 0:03:14 |
| [Preview workflow](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/48960082861) | 14:54:08 | 14:57:11 | 0:03:03 |
| [Linux runtime shards](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/48960082843) | 14:54:21 | 15:09:47 | 0:15:26 |
| Merge to feedback dispatch | 15:10:57 | 15:11:49 | 0:00:52 |
| [Windows installer and smoke checks](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/48961794371/job/150592512316) | 15:12:03 | 15:24:23 | 0:12:20 |

The exact handoff time and active minutes are unknown. Parallel checks
overlap. There was no owner wait or TV session.

## 2026-12-12 Home Chooser confirmation and cleanup recheck

[PR #1080](https://github.com/Razdva122/clean-your-tv-lg-webos/pull/1080)
merged at `78b81b84`. Root setup repeats the selected Home mode before
confirmation. [PR #1081](https://github.com/Razdva122/clean-your-tv-lg-webos/pull/1081)
merged at `4ebfb075` for #997. Both merges match their tested trees.
The existing localized guides already describe the same choices and
removal procedure. The native gate and diagnostics guides now cover
the new readback case and the reason recorded on refusal.

The [A1 report](https://github.com/Razdva122/clean-your-tv-lg-webos/pull/1067#issuecomment-7652803854)
describes a Windows Root setup on OLED48A19LA, webOS 6.5.3, firmware
03.53.45, with Home Chooser 0.3.0. Selection worked in the
[feedback build](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/48961794371)
but setup stopped at `clean-handoff-refused` before installation.
The previous No-root removal recorded missing settings and LG Home was
then selected explicitly. Remote type and installed Root version for this
attempt are unknown. No physical Home, standby or boot result was obtained.

The [prior A1 extraction](2026-11-26-issue830-edition-transition.md)
records the W21U image. Its extracted files were unavailable locally.
Replayed the setting transition with modeled service replies and mounts,
using the [C1 W21O 03.53.45 factory files](2026-12-08-issue1031-root-home-readback.md)
for the native Home executable, manifest and key handler. The C1 binary
differs from the A1 binary. This tests the shared readback logic only.
The same replay failed with `route-changed` on `78b81b84` and passed on
`7a6679a2` without changing the saved proof. Initial capture, incomplete
removal, additional fields, foreign launcher state and invalid filters still
failed as expected. A refused setup preserved `failure.inspect_check`
without the child process output. Installation on the A1 remains unverified.

Of 475 selected local cases, 469 passed on the first run. Two recovered
with the runtime import path, three passed with Node 0.12.2 and one passed
with real Linux file descriptors in an isolated Node 22 container.
The [trusted policy](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/48989757614)
still failed at startup on main. The integration branch checks passed locally.

| Stage (2026-12-12, UTC+05:00) | Started | Ended | Elapsed |
| --- | --- | --- | --- |
| [#1080 Tests](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/48986908547) | 19:41:46 | 19:52:21 | 0:10:35 |
| [#1080 desktop runtime](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/48986908421) | 19:41:46 | 19:49:33 | 0:07:47 |
| #1080 merge to #1081 Tests | 20:03:00 | 20:07:04 | 0:04:04 |
| [#1081 Tests](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/48989430187) | 20:07:04 | 20:26:49 | 0:19:45 |
| #1081 Tests completion to merge | 20:26:49 | 20:27:37 | 0:00:48 |

The #1080 checks preceded this task. The two merges were 24m 37s apart.
Exact handoff time and active minutes are unknown. No owner wait or device session.

## 2026-12-12 No-root input focus on webOS 5

[PR #1083](https://github.com/Razdva122/clean-your-tv-lg-webos/pull/1083)
merged at `516d6b9f`. Home, Helper and their build inputs match the reviewed
`3aff78fe` revision. The intervening Root cleanup changes do not affect them.
The expected merge tree matched GitHub's merge tree.

[Issue #1079](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/1079)
covers OLED55BX6LB, firmware 04.64.00, SDK 5.6.2, remote unknown, macOS
arm64 desktop 0.28.0, No-root v1.34.0, Home/Ribbon 1.25.0 and Helper
0.11.13. Apps opened but did not respond to navigation. LG Home also
lost input. Removal restored control and reinstallation reproduced the
failure. The owner removed CYTV. The installation report's manual LG Home
result does not identify the later return path or prove that Helper stopped.

### Offline evidence

The [LG model list](https://www.lg.com/no/support/product/lg-OLED55BX6LB.AEU)
includes this TV. The [archive](https://gscs-b2c.lge.com/downloadFile?fileId=D5Fg2suBWGy3YfylwHNNrg)
passed ZIP integrity checks. ZIP and EPK SHA-256 matched the
[W20H record](2026-11-20-issue133-recovery-and-offline-start.md#comparable-factory-handler-replay).
Build `04.64.00.01-HE_DTV_W20H_AFADABAA` reports SDK 5.6.2.
epk2extract 4.8 at `a0ccd8a4b4f48d05675a4cddd233f8780ee36767` with
`-c -s -n` reported 192 successful verifications. unsquashfs 4.5.1 read
the selected compositor files. In an offline Node 22.23.4 VM with mock Qt
objects, the factory focus and popup handlers kept a surviving popup
(layer 6) ahead of fullscreen (1) and LG Home (3). Removing the last
popup and releasing its focus returned control to the requesting view.
This does not establish how WAM handled the owner's popup.

| ID | Expected and observed |
| --- | --- |
| RC1053-1079-HOME | The published FHD package failed to close after visibility changed before launch acknowledgement under the LG webOS 5 UA. Local HD and FHD Home passed the packaged Chrome replay for webOS 2, 5 and 6 UAs, including stale and rejected requests, Back and focus restoration. Ordinary hide and LG Home visits also passed. |
| RC1053-1079-STOP | With synthetic relay exit 27 and clean input, published Helper requested LG Home without closing CYTV. The patched controller requests popup closure after input cleanup and pending launch resolution, then requests LG Home even on refusal or timeout. All 206 controller and window tests passed, plus IR, compiled Helper, package, filter and relay watchdog checks. |
| RC1053-1079-TV | Physical arrows and OK in an app and in LG Home after triple Home require the affected webOS 5 device. No access to that TV. Verify on the selected artifacts at freeze. Standby, cold boot, sound, OTA and rollback are unverified. Keep the existing Helper rollback and Stop cases. |

At freeze rebuild both Home variants and Helper and review the published
Home compatibility record. Installation steps and controls are unchanged.
The trusted [policy run](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/48990806823)
failed at startup on main pending #1064. The main validator accepted the
integration target locally. No branch protection was changed.

### Preliminary installer and timing

The [Apple Silicon desktop job](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/48990859870/job/150684910224)
built feedback revision `37130359` from the implementation plus isolated
test metadata. The host suite ran 2,202 tests with 17 skipped. Payload,
runtime and GUI smoke checks passed. The optional Homebrew job failed
because Pillow was unavailable. The [desktop artifact](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/48990859870/artifacts/16625786270)
has SHA-256 `0e4807028d68bdabe7bf9493bea0b75a247bf09716fd99da39b044f6dbf5f2f6`.
This build has no release acceptance or public version assignment.

| Stage (2026-12-12, UTC+05:00) | Started | Ended | Elapsed |
| --- | --- | --- | --- |
| Implementation handoff through PR opening | 20:15:21 | 20:20:17 | 0:04:56 |
| [Tests](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/48990782021) | 20:20:17 | 20:57:54 | 0:37:37 |
| [Preview](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/48990782158) | 20:20:17 | 20:22:39 | 0:02:22 |
| Tests completion through merge | 20:57:54 | 20:59:03 | 0:01:09 |
| Feedback dispatch through Apple Silicon job start | 20:21:01 | 20:44:15 | 0:23:14 |
| Apple Silicon desktop build and checks | 20:44:15 | 21:07:57 | 0:23:42 |

Implementation handoff to merge took 43m 42s. Parallel CI durations
overlap. Active analysis, implementation and verification minutes are
unknown. No owner wait or live TV session during integration.

## 2026-12-14 Home Chooser setup and selection

[PR #1095](https://github.com/Razdva122/clean-your-tv-lg-webos/pull/1095) follows #1085 and #1086 for
[#997](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/997). Its merge `d1e79da0` matches the tested
tree at `09baf5e9`. The selection check, launcher title and Settings controls
changed after the previous A1 feedback, so that build cannot verify them.

The [previous A1 report](https://github.com/Razdva122/clean-your-tv-lg-webos/pull/1085#issuecomment-7680300428)
covers an OLED48A19LA, webOS 6.5.3, firmware 03.53.45 and Magic Remote.
With Windows x64 test build 1.34.1085 and Root in Home Chooser mode, the
expected launcher remained selected after standby and separately after a
restart with power disconnected. Live TV remained visible until Home opened
Clean Your TV. The restore panel stayed open and a physical Home press opened
LG Home after selection. The TV unexpectedly restarted while removing the
previous build. Continuing reinstallation completed and retained the mode.
[The saved report](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/997#issuecomment-7682180706) recorded
the SSH interruption during removal. Its cause is unknown. That report
identifies installer 0.28.0 and Root 0.30.0. Other component versions, OTA
and rollback were not verified in these checks.

On the development Mac, 310 focused Python tests passed. The German Qt
wizard advanced on positive selection and kept Home untested with **Später**
using simulated device replies. Chrome with simulated services verified the
hidden switch and remote focus. Root Settings, Homebrew UI and bridge,
four TV web compatibility targets, changed-file Prettier and whitespace
checks passed. The repository formatter flagged six untouched files.
Updated setup and control instructions including the 13 localized guides.

The [PR tests](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/49206715958) passed Linux, browser,
optional Python, phone image and Windows fixture checks. The four macOS
runtime shards were queued at merge and subsequently passed. [Desktop runtime](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/49206715928)
and [preview](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/49206716005) passed. The
[policy workflow](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/49206765606) failed at startup
and GitHub refused a rerun. The local policy check confirmed the integration
target and the issue reference.

The [Windows feedback job](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/49210055913/job/151387525391)
uses `6a68eaf8`, a direct child of the merge. Only test build metadata,
README and notes differ. The draft build is 1.34.1095. Component versions
are unchanged. Homebrew packaging succeeded. The first Windows job stopped
before packaging when the local SSH loopback test lost its channel. The
test and transport match the previous A1 feedback branch. The isolated test
passed on macOS. GitHub required the remaining jobs to finish before it
would accept a targeted retry. The [Windows retry](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/49210055913/job/151438061470)
passed the same SSH test and the host suite (2,059 tests, 526 skipped).
The unpacked Windows installer passed payload, runtime and offscreen smoke
checks. Locally built 720p and 1080p Root IPKs had the new title and unchanged
app ID and Home category. The [Windows x64 desktop ZIP](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/49210055913/artifacts/16723234417)
has GitHub artifact SHA-256 `d86afdcba205b61b29559425034c14881185d9265c8210dd1f68c1ae902945ec`.
The upload digest matched the artifact API. No independent local archive
digest was computed. [Feedback requested](https://github.com/Razdva122/clean-your-tv-lg-webos/pull/1085#issuecomment-7689884629).
The separate [Intel Mac test job](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/49210055913/job/151387525300)
failed in the No-root staging fixture with an incomplete JSON read. Only
Windows was retried. This feedback build predates #1094, #1097 and #1093.
The new selection check, displayed name and Settings controls still need
physical feedback. No new TV operation or candidate acceptance is claimed.

| Stage (2026-12-14, UTC+05:00) | Started | Ended | Elapsed |
| --- | --- | --- | --- |
| PR opening to merge | 08:38:19 | 09:07:06 | 0:28:47 |
| Linux runtime shards | 08:42:25 | 09:06:47 | 0:24:22 |
| Browser core | 08:42:50 | 08:52:38 | 0:09:48 |
| Merge to feedback dispatch | 09:07:06 | 09:07:40 | 0:00:34 |
| Windows first attempt through test failure | 09:08:30 | 09:15:49 | 0:07:19 |
| Windows failure to retry start, including the CI wait | 09:15:49 | 11:17:58 | 2:02:09 |
| Windows retry and extracted desktop checks | 11:17:58 | 11:29:14 | 0:11:16 |
| Windows retry completion to feedback request | 11:29:14 | 11:33:20 | 0:04:06 |

Job times overlap. Exact handoff and active analysis, implementation and
verification minutes are unknown. No owner wait during integration.

## 2026-12-14 C3 Home recovery

[PR #1094](https://github.com/Razdva122/clean-your-tv-lg-webos/pull/1094) merged at `a75bb45d`.
On OLED55C37LA with firmware 23.20.54 and SDK 9.2.1, the [Linux Root
connection check](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/133#issuecomment-7674665012)
on v1.34.0 (cytv 0.28.0) found the TV clean and detected Home and Back.
System Profile was absent and the check skipped the Home setting. The
[factory replay](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/133#issuecomment-7192861173)
identified LG's direct Home launch. The new check compares the live filter
chain and system key handler with the factory route when two valid Settings
replies omit Home. Root verifies the return path before setup, before
activation and after filter removal. An inconclusive read leaves recovery open.

On `9e3f46a3`, 96 focused host tests and 269 Root tests passed. Earlier
packaging and import failures passed on retry with cached fonts and the
runtime import path. [Tests](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/49205512557),
[desktop runtime](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/49205512601)
and [preview](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/49205512582)
passed. The merge tree including #1095 passed 70 focused capability,
preflight and Home Chooser tests. A simulated removal with an active
filter requested a restart and reached `verified-clean` after the simulated
restart. That replay used synthetic Settings, filter and native process data.

The [Linux x64 desktop job](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/49205650117/job/151374925736)
used `e9bd92f3` (feedback build 1.34.133, cytv 0.28.0, Root 0.30.0).
It includes #1094 and predates #1095. The downloaded archive matched GitHub's
digest. Checked the packaged diagnostic fields and compared both packaged
Root runtimes, deployment scripts and removal code with the PR.
The SHA-256 of `cytv-linux-x64.deb` is
`ffde45a6a12fcc5dc649c49207a37827301005fb3cf7c9a9012b630e30255e8b`.

[Owner's read-only report](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/133#issuecomment-7688920232)
on OLED55C37LA / 23.20.54 confirms the extracted Linux build matched the
provided SHA-256. Check connection and diagnostic export completed. Both
bulk and single Home reads returned `absent`, the destination was
`factory-handler`, and the TV remained `verified-clean`. The home-settings
check passed and home-profiles reported service-absent (-1).
#133 remains open. Setup, Return to LG Home, Remove, physical Home,
rollback, restart after activation and preservation of Root and Homebrew
Channel still require device verification.
No candidate package or version was selected.

| Stage (2026-12-14, UTC+05:00) | Started | Ended | Elapsed |
| --- | --- | --- | --- |
| First observation to PR opening | 08:17:08 | 08:27:53 | 0:10:45 |
| PR Tests workflow | 08:27:56 | 09:20:22 | 0:52:26 |
| Feedback dispatch to Linux job start | 08:29:12 | 08:36:02 | 0:06:50 |
| Linux desktop packaging and checks | 08:36:02 | 08:57:13 | 0:21:11 |
| PR Tests completion to merge | 09:20:22 | 09:23:13 | 0:02:51 |
| Merge to diagnostic request | 09:23:13 | 09:23:58 | 0:00:45 |
| Reporter feedback on connection check | 09:23:58 | 10:43:15 | 1:19:17 |
| Reporter feedback on fresh setup | 13:51:54 | 15:28:23 | 1:36:29 |

First observation to merge took 1h 06m 05s. Job times overlap. Exact
handoff and active analysis, implementation and verification times are unknown.

### 2026-12-14 No-root Helper idle polling

[PR #1097](https://github.com/Razdva122/clean-your-tv-lg-webos/pull/1097)
merged at `03b0a189`. The [public report](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/1092)
describes 93–95% of one core at idle on an LG 47LB731V-ZE, firmware 05.05.90,
webOS 1.4.0-2536, Node 0.10.15, remote unknown. The source install from
macOS ARM64 used v1.34.0, Home 1.25.0 and Helper 0.11.13 after local TLS
and Pillow workarounds. The owner observed low idle load again after stopping
and removing Helper. Sustained idle CPU should stay low while routing is ready.

The [offline comparison](../development/HOME-CONTROL-TRANSPORT.md#idle-request-polling)
identified repeated directory checks. The change skips absent requests for
one tick while retaining checked reads, Stop and watchdog timing. A local
TLS 1.2 AES256-GCM-SHA384-only peer accepted the source client after two
connection attempts and one registration. The desktop client now also
retries an initial connection reset. Pillow is covered by #1091.
Local checks passed for 21 pairing/TLS tests, controller, bridge, jail,
screensaver wiring and compiled Helper on Node 0.10.15 and 23.11.0.
[PR tests](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/49207432162)
passed, including all eight Linux/macOS runtime shards and browser checks.

The [Apple Silicon job](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/49207560548/job/151381429138)
passed host, payload, runtime and UI smoke checks. Feedback build 1.34.1092
(`b5795997`) adds only branch-local version metadata and notes to `a86126aa`.
It predates the parallel Root integrations #1094 and #1095. Component labels
remain cytv 0.28.0, Home 1.25.0 and Helper 0.11.13. The downloaded
[artifact](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/49207560548/artifacts/16719946631) matched GitHub's SHA-256
`bbde3dd638c2a9390865226e6dc1d72d277bdd768a3e013669b55ea0b435f665`.
The inner ZIP SHA-256 is `7e03898b092213e3c8f242bd1b24e3e4da1607a18d4e96bcdbae3ce388bf71aa`.
Both controller and storage JS inside the Helper IPK matched local compilation
byte for byte. This preliminary package supplies no final release evidence.

[Read-only probe](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/1092#issuecomment-7686804364)
and [optional feedback build](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/1092#issuecomment-7688799099)
provided. Device CPU, pairing, Home, emergency return, rendering, sound,
standby, cold boot, OTA and rollback remain unverified on this build. No TV
was accessed. The stock launcher error and EIM rejection remain separate.

| Stage (2026-12-14, UTC+05:00) | Started | Ended | Elapsed |
| --- | --- | --- | --- |
| PR opening to merge | 08:44:41 | 10:57:24 | 2:12:43 |
| PR tests including queue | 08:44:44 | 10:55:57 | 2:11:13 |
| Feedback dispatch to Apple Silicon job start | 08:45:45 | 09:59:54 | 1:14:09 |
| Apple Silicon build and checks | 09:59:54 | 10:22:15 | 0:22:21 |
| Build completion to feedback link | 10:22:15 | 10:36:51 | 0:14:36 |
| Owner feedback on build | 10:36:51 | Pending | Open |

Times overlap. Exact handoff and active analysis, implementation and
verification minutes are unknown.

## 2026-12-14 — No-root popup coverage and IR Home, #1084 and #1093

[Reported on v1.34.0](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/1084) with
macOS arm64 installer 0.28.0, Developer Mode, Home and Ribbon 1.25.0,
Helper 0.11.13, LG 32LQ631C0ZA, webOS 22 SDK 7.6.0, firmware 04.60.92,
standard infrared remote. The installer selected 720p. Manually opening
Home or starting Helper first still left LG Home visible to the right
and below. After reinstall, the [single-press recording](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/1084#issuecomment-7676147267)
showed Helper ready, two accepted launches and a popup present at +807 ms,
gone by +2880 ms and listed again at +6899 ms. LG Home remained the
foreground card. The owner saw delayed, undersized CYTV. Neither popup
geometry nor the reason for the first disappearance is in that recording.

The [exact model support page](https://www.lg.com/uk/support/product-support/cs-32LQ631C0ZA/)
did not yield a verified matching image. The [comparable 04.60.92 image](https://www.lg.com/in/support/product-support/cs-32LQ6360PSA.ATR/)
identifies K8AP but its list did not establish this model. The existing
[W21A key replay](2026-11-24-issue687-ir-home.md) and
[W22O observations](2026-12-05-issue970-ir-home.md) inform IR routing.
Neither reproduces this compositor. The published 720p browser replay
filled its viewport. Native scaling and a slow bridge remain hypotheses.

| ID | Expected and observed |
| --- | --- |
| RC1053-1084-GFX | Select the existing 1080p pair only on the reported verified non-UHD Developer Mode configuration. Preserve the normal selection, package verification and recovery elsewhere. 110 operation and three graphics cases passed, including one isolated rerun after a sandbox font-cache denial. |
| RC1053-1084-CONTEXT | A withheld first reply initially failed the new check. The popup now stays transparent pending one fresh request within 3.8 seconds total. 16 window and 193 controller cases passed including stale callbacks, Back, IR retry and Stop. Both packaged variants passed Chrome with mocked TV services and full viewport coverage. |
| RC1053-1084-TV | **Partial, preliminary 1.34.1084.** The [owner confirmed](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/1084#issuecomment-7711842949) full coverage on direct launch and after one standard IR Home press. CYTV stayed visible. Handoff remains slow. LG Home appeared first for about 10 seconds, then about 6 seconds on a subsequent press from another app. |
| RC1053-1084-C1-1121 | **Pending owner feedback.** [#1121](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/1121) extends the #1084 context retry check to LG OLED48C1PSB, webOS 6.5.3-47, firmware and remote unknown. [Requested on 1.34.1084](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/1121#issuecomment-7756972702) with the same preliminary macOS arm64 archive linked below. From YouTube, press physical Home once and observe for 15 seconds. Expect CYTV to appear and stay visible. Record delay, transient surfaces and final destination. This checks handoff independently of IR routing and HD sizing. |

The #1121 No-root install on macOS arm64 (installer 0.28.0, exact release
and TV component versions unknown) passed startup. The owner saw no response
to Home. Three presses produced three accepted launches within 80–114 ms.
The only window list preceded the presses. Later YouTube samples came from
the subscription cache. The owner reported normal Home after reverting to
v1.31.1. No context timeout or shared cause with #1084 is established.
The [comparable C1 image](2026-12-08-issue1031-root-home-readback.md)
covers the stock key handler, not this model's live popup presentation.
Audio, standby, cold boot, OTA and final artifact acceptance remain untested.
Active minutes for analysis, implementation and verification are unknown.
Owner wait started with the linked request on 2026-12-16.

The #1121 diagnostic changes are separate from that preliminary artifact.
The original recording lacked any window update after dispatch. To cover
that gap, a virtual SSAP replay held the player card constant and observed
a listed popup, its absence and a missing reply. The renderer fixture
covered fullscreen, overlay and rejected context lookups. Controller,
service authorization, bounded channel storage and installer export tests
passed locally. These are simulated outcomes, not evidence that the C1
timed out. See [Home diagnostic events](../HELPER-DIAGNOSTICS.md).

On 2026-12-15 (UTC+05:00) the #1084 owner also reported that switching the TV
off and on left LG Home visible without automatic CYTV startup. The power
transition and Helper state are unknown. Standby and AC cold boot remain
separate unverified cases, as do audio, OTA and rollback. The delay is
consistent with the [six-second IR retry threshold](https://github.com/Razdva122/clean-your-tv-lg-webos/blob/703d5c54fba1fb85d9122a5005ed6014080d71cb/native/app/native.js#L1804-L1847).
The feedback contains no trace proving a retry or a context timeout.
Keep #1084 open for handoff and startup.

The [removal task #1096](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/1096)
now has sizing evidence for one configuration. Before freeze, review the
remaining handoff and startup gaps separately from screen coverage.
Keep the task open until the model and firmware checks are eliminated.
Rebuild both Home variants and installers at freeze. Controls are unchanged.
Review the [graphics notes](../development/HOME-GRAPHICS-RESOLUTION.md).
No release version selected or final artifact acceptance claimed.

The [preliminary macOS job](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/49205329821/job/151372273177)
built `703d5c54` with isolated 1.34.1084 test metadata and #1091.
It includes the functional changes from `9c315869` and predates the
comment linking #1096 and the #1094, #1095 and #1097 integrations.
Installer tests, payload, runtime and offscreen GUI checks passed.
The downloaded [Apple Silicon archive](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/49205329821/artifacts/16716037099)
matched SHA-256 `0f494350c3c799650b3c7d84ecf2ab4de560b0c2a07ede7c69427ba2e53ffd19`.
Both ZIP CRC checks passed. Both Home IPKs matched the browser-tested
bytes. [Requested the two visual checks](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/1084#issuecomment-7687520846).

All 17 selected PR jobs passed. The trusted [policy workflow](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/49205447067)
failed at startup on main pending #1064. GitHub refused the rerun.
The main validator accepted the integration target locally. No protection
changed. The new Helper polling logic in #1097 required a joint controller
and Home broker check. Both passed on the exact tree of merge `39fcab64`.

| Stage (2026-12-14, UTC+05:00) | Started | Ended | Elapsed |
| --- | --- | --- | --- |
| Handoff through initial failing tests (approximate) | 08:19 | 08:22 | ~3m |
| Fix, local packages, browser tests and isolated font-cache retry (approximate) | 08:22 | 08:25 | ~3m |
| [Initial Tests](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/49205251746) superseded after the #1096 comment | 08:25:37 | 08:45:18 | 0:19:41 |
| [Initial preview](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/49205251710) | 08:25:37 | 08:28:13 | 0:02:36 |
| Feedback dispatch to Apple Silicon job start | 08:26:18 | 08:40:33 | 0:14:15 |
| Apple Silicon tests and packaging through upload | 08:40:33 | 09:03:13 | 0:22:40 |
| [Entire feedback workflow](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/49205329821) | 08:26:18 | 10:54:30 | 2:28:12 |
| [Updated preview](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/49207018650) | 08:41:05 | 08:49:21 | 0:08:16 |
| [Final PR Tests](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/49207018673) including queue | 08:41:05 | 11:04:08 | 2:23:03 |
| Tests end through joint checks and merge | 11:04:08 | 11:05:59 | 0:01:51 |
| Owner feedback on direct launch and IR Home | 09:23:45 | Dec 15 00:50:20 | 15:26:35 |

Handoff through merge took about 2h 47m. Jobs and feedback wait overlap.
Active analysis, implementation and verification minutes unknown.
No project TV session.

## 2026-12-14 W17P interrupted Root Beta removal

[#1100](https://github.com/Razdva122/clean-your-tv-lg-webos/pull/1100) merged at
`df75cc88`. On the reported 60UJ6050-UA, firmware 06.10.55, webOS SDK 3.9.0,
Node 0.12.2, the Linux CLI had stopped at runtime restore after a rejected
window close. The exact reply, preview registration and remote are unknown.
This change covers only a verified absent preview with a recognized legacy
reply. Keep [#410](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/410)
open. There was no physical TV session.

- **Recovery.** The offline CLI replay used the extracted Beta bundles, the
  recorded firmware compositor, an isolated host guardian and simulated TV
  services, transport and reboot. With the saved profile the first absence and
  same-session retry required restart. Registration or a late launch preserved
  the journal. A new boot session with verified absence reached verified removal
  and admitted a future setup. There were zero preview removal submissions.
  The firmware signature was not independently verified. An actual reboot,
  removal, LG Home check and reinstall remain unverified.
- **Package.** [Linux job](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/49260282842/job/151552397692)
  passed. The [cytv 0.28.4 Linux x64 CLI](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/49260282842/artifacts/16738984460)
  includes Root 0.30.3 in preliminary build 1.34.1410. ZIP SHA-256
  `5e25a87f29814b7f985775755d443f0983ee47fc761e4b6e385670bd026ebe2f`.
  Verified the downloaded CLI runtime, 642 payload hashes and 299 Beta hashes.
  Compared the recovery sources directly with the merge. Both ARM guardians
  matched an independent Zig 0.14.1 build of the merged source, SHA-256
  `9cb79459eece6ad9a1949cfd069e7cef0304eaa9e4711bf9365b49126450f279`.
- **CI.** The preliminary workflow on `8f7aa009` failed two macOS fixtures
  reading a Linux host boot ID. Both failures reproduced without procfs.
  The final test-only patch supplies the guardian fixture's boot ID.
  [Final PR tests](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/49261966441)
  passed on `b6327fc2`, including both affected macOS jobs. The merge and
  feedback trees differ only in these tests, packaging versions, notes and
  verification workflow. The main policy workflow failed at startup pending
  #1064. The main validator accepted the integration target locally. No new
  release build or acceptance was selected.
- **Timing (UTC+05:00).** Feedback dispatch at 15:00, Linux archive checked
  on the runner at 15:22. Final PR tests ran from 15:09:50 to 16:09:15
  including queue time. Merge at 16:10:03 and [owner handoff](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/410#issuecomment-7696717133)
  at 16:10:39. Active minutes unknown. Device feedback pending.

## 2026-12-14 C3 setup after completed cleanup

[PR #1104](https://github.com/Razdva122/clean-your-tv-lg-webos/pull/1104) merged at `d8451fdf`. The
[owner's connection check](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/133#issuecomment-7688920232)
on OLED55C37LA, firmware 23.20.54, webOS 24 (SDK 9.2.1), confirmed the factory Home
handler and a clean TV. The [fresh Root attempt](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/133#issuecomment-7695524894)
with the same Linux x64 desktop build (1.34.133, cytv 0.28.0, experimental
Root 0.30.0) stopped at step 4 before activation. The owner expected setup
to finish. Home opened LG Home, arrows, OK and Back worked, and Home Root
was visible but unopened. Homebrew Channel still reported root access.
Remote type unknown. No retry or removal reported.

- **Offline evidence.** The [factory handler check](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/133#issuecomment-7192861173)
  covers the return route. Replayed `e9bd92f3` with its packaged Root code,
  desktop source and simulated TV replies. The same stop occurred both during
  a pending destination check and when native identity stayed unverified.
  The timing on the physical TV is unknown. A completed native submission
  previously had no continuation in the saved connection review.
- **Changed behavior.** Setup polls the same inactive attempt briefly. Review
  uses verified support to check the original completed operation, package,
  private runtime, recovery registration and C3 route. Confirmation rechecks
  that attempt before normal activation. Changed evidence leaves setup blocked.
- **Verification.** During #1104 development, 195 Root tests passed. The focused desktop
  and recovery pass ran 263 tests with one skip. The subsequent 96-test
  selection passed after adding payload loading for saved connections. These
  selections overlap. On `0ac4856c`, [PR tests](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/49278955531),
  [desktop runtime](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/49278955265)
  and [preview](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/49278955274) passed. GitHub could not allocate one macOS runner. Retried only the
  affected job and its dependent summaries.
  Updated the C3 recovery reference and linked it in all 13 guides.
- **Feedback only.** [Linux desktop job](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/49279070670/job/151616968149)
  on `8a65559b`, a test metadata change on top of `0ac4856c`. [Build 1.34.1104](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/49279070670/artifacts/16749291036)
  keeps cytv 0.28.0 and Root 0.30.0. ZIP SHA-256
  `7b45c478749a380f122b3a06baa96981b7a4af5a971ddbb77bf7083a4b853cc0`, Debian package SHA-256
  `7718cb783d475b995f6704027bc995804d9a7ac8675659e30b466acc58d800d2`. Verified 642 payload hashes, the frozen desktop modules and
  both Root graphics variants against the merged changes. With the new
  packaged support, the old Root package personalized with test data and simulated
  platform services, the real passive reader and desktop recovery path
  reached activation without IPK submission. Changed runtime bytes blocked
  continuation. The Linux job passed on attempt 1. Two macOS HEIC runner
  allocations failed before execution. Retried that job and its summaries
  only. The feedback workflow passed on attempt 3.
  No public release, build selection or acceptance change.
- **Open.** [Requested continuation](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/133#issuecomment-7700285001) using the saved Root connection.
  Activation, physical Home after activation, emergency return, sound, standby,
  restart, cold boot, updates and rollback are unverified on this TV.
  No device access during this investigation.

| Stage (2026-12-14, UTC+05:00) | Started | Ended | Elapsed |
| --- | --- | --- | --- |
| First observation to PR | 16:32:45 | 16:46:41 | 0:13:56 |
| PR tests including queue, macOS runner unavailable | 16:46:44 | 17:31:29 | 0:44:45 |
| Feedback dispatch to Linux start | 16:47:25 | 16:47:44 | 0:00:19 |
| Feedback workflow attempt 1, macOS runner unavailable | 16:47:25 | 17:46:27 | 0:59:02 |
| Linux packaging and checks | 16:47:44 | 17:08:07 | 0:20:23 |
| Archive download and digest | 17:08:25 | 18:20:54 | 1:12:29 |
| PR macOS retry including summaries | 17:36:56 | 17:51:59 | 0:15:03 |
| PR tests completion to merge | 17:51:59 | 17:53:04 | 0:01:05 |
| Feedback HEIC retry, runner unavailable | 17:52:32 | 18:07:45 | 0:15:13 |
| Merge to reporter handoff | 17:53:04 | 18:21:01 | 0:27:57 |
| Feedback HEIC retry passed | 18:09:34 | 18:15:31 | 0:05:57 |
| Owner feedback on continuation | 18:21:01 | Pending | Open |

First observation to handoff took 1h 48m 16s. CI, download and local work
overlap. Exact task receipt time and active analysis, implementation and verification
minutes are unknown.

## 2026-12-14 No-root package recovery on SDK 4.10.0

[#1105](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/1105)
reports Android No-root on 43LM5600PTC, 05.40.97, SDK 4.10.0, Node 0.12.2,
cytv 0.28.0, Home/Ribbon 1.25.0 and Helper 0.11.13. Remote unknown.
The package service rejected installation with FAILED_IPKG_INSTALL (-5/24).
No launch was requested. A changed kernel, terminal removals and an empty
project catalog preceded the package sweep denial. Original package, actual
residue and Home routing unknown. The [LG support listing](https://www.lg.com/in/support/product-support/cs-43LM5600PTC.ATR/)
had no image. The [comparable 05.40.97 replay](2026-11-20-issue692-cleanup-exec-budget.md)
covers factory Node and privileged stubs, not this device's Developer Mode
permissions. No TV access, physical remote, sound, standby, AC boot, OTA or
rollback test. Do not retry an installation to obtain a diagnostic.

[PR #1106](https://github.com/Razdva122/clean-your-tv-lg-webos/pull/1106)
at `7075b7c4` adds three local cases and one owner case.

| ID | Expected and observed |
| --- | --- |
| 1105-IPK | Personalization preserves all required Ribbon parents. An isolated opkg 0.1.8 extractor read a four-file fixture made by the No-root builder. With no parents, v1.34.0 yielded 0/4 files and the change 4/4. Without the packages parent it was 3/4 then 4/4. Existing parents gave 4/4 both times. All six exits were zero. HD and FHD package checks passed. The retail reason is unconfirmed. |
| 1105-CLEAN | The protected file and the protected parent of an empty directory both reproduced the published 1780/1181/902 stack. The latter can now complete with its own terminal and fresh readbacks. Protected metadata, a late file and a surviving SAM app still block. Four retained terminals plus an opaque interpreter after verified restart completed without duplicate removal in the fixture. |
| 1105-REPORT | Simulated Luna rejection identified Home in the original slot, replay and cancellation, without repeat submission. A protected Ribbon manifest reported only bounded categories. Untrusted values were filtered. |
| 1105-TV | Pending the owner's existing saved Android removal on the reported model. Need its outcome or the new standard report. No successful installation or device acceptance inferred. |

Local checks used Python 3.14.2 and Node 23.11.0. The removal and integration
suites passed 177 and 79 tests respectively. Android host tests passed 54.
Diagnostics, translation, recovery, capsule and fence checks ran 166 with
six skips. Four archive and resolution checks and four focused checks of
the final changes passed. Runs overlap and counts include focused retests.
The trusted main workflow failed at startup pending #1064. GitHub refused
a rerun. The main validator accepted the release/next target locally.
No branch rules changed.

| Stage on December 14 (UTC+05:00) | Start | End | Elapsed |
| --- | --- | --- | --- |
| Handoff to first three failing regressions | 19:54:50 | 19:56:39 | 0:01:49 |
| Recovery and diagnostic fix through focused pass | 19:56:39 | 19:57:31 | 0:00:52 |
| Diagnostic and recovery suites | 19:57:42 | 19:57:55 | 0:00:13 |
| Android host suite | 19:57:43 | 19:57:45 | 0:00:02 |
| Removal suite | 19:57:44 | 20:00:37 | 0:02:53 |
| Integration suite | 19:57:44 | 20:03:13 | 0:05:29 |
| Ribbon regression failure to packaging pass | 19:58:36 | 19:58:58 | 0:00:22 |
| Final focused checks | 19:59:32 | 19:59:44 | 0:00:12 |
| [PR tests](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/49316007827) including queue, 13 successful jobs | 20:00:34 | 20:11:01 | 0:10:27 |
| [Frozen installer runtime](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/49316007482) | 20:00:34 | 20:07:21 | 0:06:47 |
| [Feedback dispatch](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/49316158281) to Android job | 20:01:13 | 20:01:38 | 0:00:25 |
| [Android packaging and verification](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/49316158281/job/151746890387) | 20:01:38 | 20:05:28 | 0:03:50 |
| [Android API 35 smoke and upload](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/49316158281/job/151749866910) | 20:05:31 | 20:08:48 | 0:03:17 |
| PR tests end through merge | 20:11:01 | 20:11:25 | 0:00:24 |
| Merge to [owner handoff](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/1105#issuecomment-7703686463) | 20:11:25 | 20:12:01 | 0:00:36 |
| Owner feedback on existing removal | 20:12:01 | Pending | Open |

The merge tree at `d70e5b26` matches the PR. The isolated feedback commit
`f09f2c0d` differs only in packaging versions, notes and README. The
[Android ARM64 artifact](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/49316158281/artifacts/16769476951)
is test build 1.34.1105, Android 0.25.1-preview (65), cytv 0.28.5.
APK SHA-256 `2903eb7110f07ea2320d6fd19b4905a8688bbef0d9a822248d0d1198e32a2930`.
The runner verified signer, payload, build metadata and APK hash. The emulator
passed the packaged bridge, pending prompts, replay and private recovery
fixtures. The archive report matched the source, version and pinned signer.
A slow additional local download was stopped after this check. No physical
phone upgrade was tested. Only the two Android jobs supply build evidence here.
No full candidate was dispatched or pinned.

Handoff to the owner request took 17m 11s. Active analysis, implementation and
verification minutes are unknown. CI time overlaps local work. Two local cases
cover the packaging and cleanup behavior, one covers diagnostics. All three
passed. The fourth case depends on the reporting TV and retained profile.
There are no approved deferrals or independent untested cases in this focused
pass. The original install rejection and device recovery remain open.


## 2026-12-15 combined Home and recovery feedback

Times are UTC+05:00. Coordination started at 07:34:13. #1108 merged at
07:56:23 and #1110 at 08:21:18. The first test run (49452993818) was
superseded before delivery when #1114 and #1115 changed product inputs.
[Build 1.34.1115](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/49456331791)
ran from 08:36:19 to 10:10:43 (1h 34m 24s, including queue).
#1109 (including #1107) and #1111 merged at 09:33, #1114 at 09:43,
#1113 at 09:56, #1112 (including #1102) at 10:03 and #1115 at 10:20:28.
The six handoffs were verified by 10:23. Active engineering time is unknown.

The source tree at 7f99aa9b exactly matches release/next at 9fc7e2e0.
The [feedback commit](https://github.com/Razdva122/clean-your-tv-lg-webos/commit/9ce6d4a63362ae49a6db4c2271ac56e81f07e297)
differs only in the README, test notes, plan, versions and installer version
(cytv 0.28.7). All 24 executed build jobs passed. The separate PR policy
workflow encountered startup failures. The main branch routing check was
verified locally. No branch protection, stable downloads, release versions,
acceptance or signing policy changed.

Combined regressions covered Root removal, recovery and C3 startup. Two
removal tests needed the runtime directory on the test import path and
passed after correcting it. The final combination passed 107 Home controller
and window tests and 91 installer diagnostics and recovery tests. Both
No-root resolutions and Helper contained the superseded-request handling.
Downloaded ZIP hashes matched Actions and every listed payload file matched
its manifest (Windows 644, Linux CLI and desktop and Apple Silicon 642 each).

| Test archive | SHA-256 |
| --- | --- |
| [cytv-windows-x64-desktop](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/49456331791/artifacts/16842105384) | `376f8362dd3b72897f1fd40fdbe6d4e10218b0db721f1cff393d5ec4efe7ea53` |
| [cytv-macos-arm64-desktop](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/49456331791/artifacts/16841584838) | `9f6645d4181bb353f944d5edd328f6f57011f9fe3afb250df969d04630435960` |
| [cytv-linux-x64-desktop](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/49456331791/artifacts/16841337816) | `5f352cfa5cb0669d790a51526cd8b57783ff3ccf1751dafdb573407650b78296` |
| [cytv-linux-x64](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/49456331791/artifacts/16840908294) | `5d5af2153cfcbdd64e12014c28658345a8aeb78d311e0f03e292575c8ee9f753` |

| Handoff | Expected behavior and remaining device evidence |
| --- | --- |
| [#1084](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/1084#issuecomment-7724526318) | 32-inch IR, No-root. First launch should no longer wait for a stale channel. Check actual delay and wake separately. |
| [#1079](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/1079#issuecomment-7724528276) | OLED55BX6LB webOS 5. Fullscreen Home requests Pause. Player response and single press need confirmation. |
| [#1089](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/1089#issuecomment-7724529443) | Root on Windows. Verify payload on confirmed resume and retain new enable errors. Original cause unknown. No forced retry. |
| [#1085](https://github.com/Razdva122/clean-your-tv-lg-webos/pull/1085#issuecomment-7724530708) | OLED48A19LA webOS 6.5.3, Magic Remote. Detection and Settings changed. Live LS2 rollback check added. Restart cause and prevention unconfirmed. |
| [#133](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/133#issuecomment-7724532182) | C3. Verify cold boot receipt and held OK handling. Exact switch failure remains unknown. |
| [#410](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/410#issuecomment-7724534501) | W17M Root Beta. Interrupted removal and stock QML verification changed. Physical removal pending. Fresh install remains blocked on incompatible installer services. |

Other firmware, remote and platform details are unknown unless recorded in
the linked reports. No physical TV test, OTA, rollback or release acceptance
is claimed. Keep all six reports open. Rebuild Home, Helper, Root and the
matching installer payload at freeze.

## 2026-12-15 A1 Home Chooser removal follow-up (#997)

[Owner report](https://github.com/Razdva122/clean-your-tv-lg-webos/pull/1085#issuecomment-7729447501)
on the original PR.
On OLED48A19LA, webOS 6.5.3, firmware 03.53.45, Magic Remote, Windows x64
Root build 1.34.1115 (cytv 0.28.7) should have continued reinstallation from
1.34.1095 with LG Home selected. Both attempts six minutes apart stopped at
controls-restored, provision-rollback. LG Home worked. Old packages remained.
No restart occurred before this stop. Package removal was never reached.

The packaged updater under isolated Python reproduced the unknown exception
before the hub query. The check imported runtime.transport from the separate
Root package. The fix uses the bundled Luna reader with the original named
caller, exact missing-service reply and file checks. The regression exercises
built support with a simulated hub. 211 focused host tests passed.
A1 continuation, selection, Settings and physical Home need confirmation.
Restart prevention, standby, cold boot, sound, OTA and rollback are unverified.

[PR #1117](https://github.com/Razdva122/clean-your-tv-lg-webos/pull/1117)
passed [integration tests](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/49515545559)
at `816cf054`. Merge `e598db39` at 15:35 UTC+05:00 has the same tree.
The [draft build](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/49520279713)
started at 15:36 from `465504ec` with only test metadata and notes changed.
The Windows x64 desktop job passed host tests, extracted payload, runtime
and smoke checks. [1.34.1117 Windows x64 desktop](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/49520279713/artifacts/16868229643)
has Actions SHA-256 `2d85301e5132f07cdd6b4be7c31fa410fd20078a93fef285da55f9a0dd82728e`.

A different payload cannot resume the pinned reinstallation directly.
The desktop recovery simulation with an earlier Home Chooser receipt
completed removal through Maintenance → Advanced → Review recovery options.
Use Set up my TV only after verified removal. No live TV operation was run.

## 2026-12-15 No-root popup selection, #1096 and #1084

[PR #1118](https://github.com/Razdva122/clean-your-tv-lg-webos/pull/1118) replaced the #1093
model, SDK and firmware exception. On a verified non-UHD Developer Mode
installation the installer reads the current Wayland output before choosing
the existing Home and Ribbon pair. An unavailable or ambiguous output keeps
720p. Root, Root SSH, retained recovery and signed feeds keep their rules.

| Case | Evidence and remaining work |
| --- | --- |
| RC1053-1096-GFX | [Comparable W22L firmware, REA, QEMU and headless Weston](2026-12-15-issue1096-popup.md). The factory popup controller retained scale 1. The installer distinguished 720p and 1080p and handled the Qt sequence without an explicit scale. Local packaging, validation, recovery and Android staging checks passed. |
| RC1053-1096-CI | At `a729376b`, [Tests](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/49523362388) and [desktop runtime](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/49523362166) passed. The [separate policy workflow](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/49562926091) on main failed at startup. GitHub refused the earlier rerun. The branch rule passed locally. All 12 changed files matched the tested revision at merge `21f8e1d0`. |
| RC1053-1096-TV | Pending. Build 1.34.1084 confirmed coverage with forced 1080p only. On 32LQ631C0ZA and an unaffected HD control, check `tv.popup_output`, the selected pair, direct launch and one physical Home press from an app. If SSH cannot read the output, the reduced popup could recur. Rebuild the desktop and Android installers at freeze. Handoff delay and wake remain separate in #1084. |

Times on December 15 (UTC+05:00). The final PR test run took 41m 43s
including queue, 15:53:25–16:35:08. Merge request received at approximately
19:26. Merged at 19:27:16. Active analysis, implementation and local
verification durations were not separately measured. No additional device
run was requested. No full candidate was selected.

## 2026-12-15 Root Settings, inventory test and release recipients

The three PRs entered the unfrozen draft. At `cea15e09`, the affected
code and tests match the checked revisions below. No build was selected.

| PR | Evidence | Remaining scope |
| --- | --- | --- |
| [#1088](https://github.com/Razdva122/clean-your-tv-lg-webos/pull/1088/checks) | `ad6508f0` → `31f07710`. 29 clean reinstall tests passed. The fixture fixes the clock reading at 256 seconds and preserves the eight-second assertion. | Test only. No transport change. |
| [#1116](https://github.com/Razdva122/clean-your-tv-lg-webos/pull/1116/checks) | `6b293dcf` → `c53fd400`. Five focused Node checks and Chromium with simulated LS2 passed. Settings retries competing status reads and reports a busy restore immediately. | Rebuild Root at freeze. A1 service timing and physical Magic Remote behavior remain unverified. |
| [#1098](https://github.com/Razdva122/clean-your-tv-lg-webos/pull/1098/checks) | `ee061ab1` passed PR checks. Only the report link text changed at `01ecd480` → `cea15e09`. Two authenticated collections of the 30-entry PR plan matched SHA-256 `56163a85e70e3359b4c6db2e54f010e89bcff91284162fa6326ac3632362dd54`. GitHub returned no closing issues for #1063. | Exclude #686 from #1063 notifications. The C3 report covers reads only. No new TV run. |

December 15, UTC+05:00. Handoff 19:28:06. Merges at 19:29:59 (#1088),
19:30:07 (#1116) and 19:35:27 (#1098). Authenticated collection included
network retries. The repeat [CI run](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/49563552789)
for the link text edit was pending at merge. No owner wait.

Combined collection finished at 19:40:48 (12m 42s after handoff). All 52 PRs
are present. The only inventory addition since the merge was #1098 itself.

## 2026-12-16 Root input readiness (#1089)

[PR #1125](https://github.com/Razdva122/clean-your-tv-lg-webos/pull/1125/checks)
merged at `5a52d62f`. With a synthetic cursor-only bitmap and a simulated
clock, the reader and guarded trial from `676869aa` and `9ce6d4a6` reproduced
the 40-second input timeout. The updated Magic Remote reader reached READY.
A held Home button still timed out. IR is unchanged.

The [LG OLED65C3PUA support page](https://www.lg.com/us/support/product/lg-OLED65C3PUA.AUS)
lists [43.21.96](https://gscs-b2c.lge.com/downloadFile?fileId=eqJqO5Sdk87eGgwXoO3tw)
(ZIP SHA-256 `6d5d8785766a57792307a1fec55c0d34d4861f45f81d0dc0e2de5c3b4687068a`).
EPK3 43.21.96.01, HE_DTV_W23O_AFABATAA, SDK 11.2.0. After the 2 GiB VM
ran out of memory, epk2extract a0ccd8a4 with a local memory-only change
(discard already copied input pages) logged 302 successful verifications
and no failures. In rootfs, etc/webos-profile/common/profile_keymap.json
assigns 1198 to KEY_LGE_CURSOR_SHOW. The offline image cannot supply the
live EVIOCGKEY state. The original trigger remains unknown. The Windows
Root diagnostic now samples both channels during pending activation.
Do not retry activation for evidence. Device acceptance remains open.

Focused emergency, diagnostics, recovery, operations, persistent runtime
and Root packaging tests passed before merge. On the combined tree with
#1123, 111 of 112 operation tests passed initially. The No-root staging
fixture passed on its own outside the sandbox with diagnostic context and
passive checks (72 total, one skip). [Desktop runtime](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/49702462093)
passed. Five macos-latest jobs in [Tests](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/49702462234)
were queued at merge after about 41 minutes of CI. Active analysis,
implementation and verification minutes unknown. No full candidate selected.

## 2026-12-17 Retained Home launch failure (#971)

[PR #1133](https://github.com/Razdva122/clean-your-tv-lg-webos/pull/1133)
merged at `dbe01763`. On v1.34.0 the recovery check for a retained
activation rejected `home_failed` because only `input_expired` can retry.
The new default-No confirmation rechecks the same stopped attempt,
installed files and inactive routing before archiving the local operation.
It leaves LG Home selected and does not retry activation.

[Offline firmware inspection and replay](../development/C1-NATIVE-GATE.md#retained-launch-failure-on-32lq63006la)
used the LG 32LQ63006LA image for 04.60.91, SDK 7.6.0. Both rejection
and malformed replies reproduced the stop. The live reply and timing
remain unknown. No physical TV was used.

Times are UTC+05:00. Handoff around 06:52, recovery cause isolated by
06:56, firmware verified by 07:01 and host replay complete by 07:04.
The reported state reproduced the block on v1.34.0. All 350 focused
tests passed on the fix, including Qt confirmation and changed evidence.
The PR opened at 07:07:15. [CI](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/49956543029)
passed from 07:07:18 to 07:28:41 (21m 23s including queue). Merge at
07:29:05. [Feedback build 1.34.1133](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/49959745623)
started at 07:29:46 on `9c557cd9` (attempt 1, cytv 0.28.133).
Device validation remains open. This build cannot establish release acceptance.

## 2026-12-17 W17M Root lifecycle and recovery (#410)

[PR #1134](https://github.com/Razdva122/clean-your-tv-lg-webos/pull/1134)
merged at `52c0a8cb`. [Offline evidence and limitations](2026-12-17-issue410-root-cycle.md)
cover the LG 60UJ6050-UA image, 06.10.55, SDK 3.9.0, Node 0.12.2,
unknown remote and Linux x64 CLI report. Root Beta on a QEMU ARM guest
used a local 0.0.1 package and the pinned managed Python runtime.
The current coordinator verified the initial installation, removed the
unlaunched app and verified a second installation on the same disk.

A separate disk reproduced an unconfirmed submission with the 1.34.0
observer. Interrupting cleanup at the controls checkpoint reproduced all
five saved public fields. The old support walk refused the 0777 ramfs.
With the fix, the restart response kept the prior error in the original
journal. Two subsequent cold boots cleared the old upload and the later
volatile session. The trace contained one removal request. Factory Node
reported current verified cleanup and no retained staging. A new lease
referenced that removal. Both subscriptions, 166 installed files, activity,
hook, installed recovery integrity and host stock-Home proof passed.
No live activation, physical Home, graphics, remote input, real EIM
inventory or power acceptance is inferred. Keep #410 open.

[Tests](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/49964188211)
and [desktop runtime](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/49964188172)
passed on `1cc91940`. All four macOS runtime shards queued at merge
subsequently passed. Updated the Root Beta removal instructions and
localized the package preflight. Existing language guides already cover
saved connections, verified cleanup and full restarts. Recheck the
packaged Root, installer, updater and engine inputs at freeze.

UTC+05:00 on December 17. Request around 06:53, PR opened 07:35:32,
first clean cycle confirmed 07:54, interrupted-install cycle confirmed
08:07:58. Final PR checks started at 08:02, merge at 08:32:53 and
all applicable PR jobs were green by 09:09:37. CI overlapped the replay.
Active analysis, implementation and verification minutes were not measured
separately. No owner wait during offline work.

The [Linux x64 feedback build](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/49969179251/job/154023009889)
started in run 49969179251 at 08:37:33 on `36a17a9d` (attempt 1,
1.34.1134, cytv 0.28.134). Its ZIP was uploaded at 08:58:08.
It contains #1134 and predates #1132. The downloaded ZIP matched
SHA-256 `b7d188ed34d17d3503916acb7cae22a297b083884f3bd9994bc7e55ea880bce5`.
The isolated x86-64 CLI verified the installer runtime and all 642 public
files. Both install and uninstall option checks passed without contacting
a TV. [Sent to #410](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/410#issuecomment-7794755466)
at 09:09:30. Device results pending. No final candidate was selected.

## 2026-12-17 Restored profile trial after boot (#1089)

[PR #1132](https://github.com/Razdva122/clean-your-tv-lg-webos/pull/1132)
merged at `0485ff7c`. The [latest report](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/1089#issuecomment-7789216315)
reached the final binding check. Static firmware inspection on December 16
cannot reconstruct changing private runtime journals. Offline replay used
the actual Root trial and restore code with a simulated input timeout, LG
profile and boot. The probe from `be4a81d5` failed after boot advanced
disabled intent past the restored transaction. This reproduces a cause,
but the aggregate report cannot establish the exact failed predicate.

The revised installer permits only local Home-off completion in this case
and rechecks the original product, disabled intent, unpublished journal,
LG baseline and updater before archiving. No TV write or enable request.
Updated recovery and diagnostic references. No new localized controls.

The [tests](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/49960906434)
and [desktop checks](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/49960906163)
passed on `f19af9e0` including the shared dialog from #1133. After #1134
also changed operations and recovery state, 109 of 111 combined checks
passed initially. Two Qt Home questionnaire cases hit their five-second
wait and both passed separately with the original timeout. The profile
and native Home-off cases passed on the first run. Device confirmation
remains outstanding. No release candidate selected.

UTC+05:00. PR opened around 07:00. The first CI wait overlapped #1133.
Final checks started around 07:38 and passed before the 08:40 merge.
Active analysis, implementation and verification minutes unknown.
No owner wait during offline work.

## 2026-12-17 Root Beta provisioning status (#410, #1135)

[PR #1135](https://github.com/Razdva122/clean-your-tv-lg-webos/pull/1135)
merged at `6cf681b0` around 11:53 UTC+05:00. The handoff time is unknown.
The [owner's report](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/410#issuecomment-7796234717)
confirmed removal followed by a provisioning failure. Linux 1.34.1134
dropped the apply and refresh checkpoints. Read-only status now retains
all three steps and separately labels any unbound finalize failure.
A saved failure may belong to an earlier attempt. Recovery admission is unchanged.

The Linux loopback fixture used Node 0.12.2, synthetic journals and a
read-only filesystem adapter. The original and patched CLI used the same
payload. The 1.34.1134 stage writer also reproduced the three interrupted
steps. All 251 focused checks and the [PR tests](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/49992657661)
passed. The [policy workflow](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/49994872817)
failed at startup. GitHub refused a rerun and the current workflow on main
lacks a manual trigger. The trusted main validator passed the integration
target locally. The new diagnostic has no physical TV result yet.
The cause of the owner's setup failure remains open.

## 2026-12-17 Home and installer feedback (#1137)

All times are UTC+05:00. Coordination started at 19:07:52.
[PR #1137](https://github.com/Razdva122/clean-your-tv-lg-webos/pull/1137)
opened at 19:09:54 from `9353afdd` on top of `35da3db8`.
The [installer and app library](2026-12-17-product-review.md),
[standby replays](2026-12-17-home-standby.md) and
[C1 and G6 checks](2026-12-17-c1-boot-g6-shortcuts.md) cover the inputs
to this integration. The records include the reported configurations,
reproductions, firmware limits and remaining physical checks.
Active analysis, implementation and verification minutes per issue are
unknown. CI and download times overlap. No owner wait was measured.

| Activity | Start | End | Elapsed | Result |
| --- | --- | --- | --- | --- |
| [Website](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/50072133582) | 17 Dec 19:09:58 | 19:12:35 | 2m 37s | Build passed. Deployment skipped. |
| [Packaged runtime](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/50072133670) | 17 Dec 19:09:58 | 19:16:47 | 6m 49s | Windows and Intel macOS passed. |
| [First PR tests](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/50072133863/attempts/1) | 17 Dec 19:09:58 | 19:59:31 | 49m 33s | macOS shard 3 failed in the simulated interrupted No-root install. Two Mac jobs cancelled. |
| [Feedback build and validation, attempt 1](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/50073046591/attempts/1) | 17 Dec 19:14:25 | 20:09:20 | 54m 55s | All nine installer packages built. A cancelled macOS validation job blocked the aggregate checks. |
| [Independent download audit](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/50203264364) | 18 Dec 06:41:33 | 06:43:15 | 1m 42s | All nine archives passed. |
| [Superseded PR retry](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/50072133863/attempts/2) | 18 Dec 06:42:43 | 06:45:01 | 2m 18s | Cancelled after the new PR head. |
| [Feedback validation retry](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/50073046591/attempts/2) | 18 Dec 06:42:19 | 06:59:02 | 16m 43s | Passed. All nine artifact IDs and SHA-256 values matched the original audit. |
| [Combined website](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/50203639581) | 18 Dec 06:44:20 | 06:47:33 | 3m 13s | Build passed. |
| [Combined packaged runtime](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/50203639474) | 18 Dec 06:44:20 | 06:50:18 | 5m 58s | Windows and Intel macOS passed. |
| [Combined tests](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/50203639486) | 18 Dec 06:44:20 | 07:12:30 | 28m 10s | Passed, including the affected macOS shard. |

The [open](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/50072133786)
and [ready](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/50073189972)
policy triggers failed at startup at 19:09:58 and 19:15:08.
The [synchronization trigger](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/50203636293)
failed the same way on 18 December at 06:44:18. GitHub rejected
all three retries with HTTP 403. The trusted workflow on
`main` lacks manual dispatch. The validator from `676869aa` checked
both live PR revisions locally and accepted the integration target.
This leaves the hosted policy failure visible. No protection changed.

The first macOS failure was a missing simulated request log in
`test_recovery_finishes_configuration_with_unusable_staging`. It passed
locally against the combined code. Its cause is unconfirmed.
[PR #1139](https://github.com/Razdva122/clean-your-tv-lg-webos/pull/1139)
merged independently at 22:18:28 on 17 December. The CLI conflict was
resolved from 06:43 to 06:44 on 18 December in `3bc02ab9`.
The explicit read-only Root activity check returns before the No-root
cleanup branch. The CLI, passive status, translations and interrupted
install checks passed locally (134 passed in 19.447 seconds, one
omitted until the exact Node 0.12.2 run passed separately in 1.302 seconds).

The feedback build covers the product changes from #1137 at `9353afdd`.
It predates the independent Root Beta startup task observation for #410
in #1139. This command has no part in the four Home scenarios. The Home,
Helper and Root changes are identical across the two PR revisions.

[Read-only archive audit](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/50203264364)
used the source of the [feedback build](https://github.com/Razdva122/clean-your-tv-lg-webos/commit/ffaf3617944c5099de871f490edd60f7e2a60552)
on an isolated branch. The first local downloads were stopped at
19:31 on 17 December due to low throughput. No installer ran locally.
The audit checked ZIP digests and sizes from GitHub, component versions,
every payload hash, the Android signer report and embedded provenance.
It found the popup and service handoff in both graphics variants and
the observer in the original Helper. The packaged shutdown controller
and C1 boot code matched the source in both resolutions. Home 1.25.0,
Helper 0.11.13 and Root 0.30.0 keep their development labels. The
desktop installer is 0.28.137. The version, notes and README changes
stay on the test branch. Stable downloads and feeds remain unchanged.

| Archive | Payload entries | GitHub ZIP SHA-256 |
| --- | ---: | --- |

| [cytv-macos-arm64](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/50073046591/artifacts/17128203166) | 642 | `50b6d98098637ea786f2fe2b3f0998bd0651550bc12bb850c4d4aa9eef757fa0` |
| [cytv-macos-arm64-desktop](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/50073046591/artifacts/17126634707) | 642 | `cbc7886159d8d4a13253a160f6aea940ad1d2203431c5b766fbce9a23a3d54d3` |
| [cytv-windows-x64](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/50073046591/artifacts/17126142358) | 644 | `fcbbb5f4d373e8d51a40ff71dfc221a46024dcd81125a0b91b87d8aed95344b1` |
| [cytv-windows-x64-desktop](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/50073046591/artifacts/17125982564) | 644 | `36980a228ea2906785b016a424d6fddf4a9852270f7823213656ae720a6e805d` |
| [cytv-linux-x64](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/50073046591/artifacts/17126607713) | 642 | `9a450e330671ae5b92a0695b115053f3e591693fdf81773e35996d346820bb35` |
| [cytv-linux-x64-desktop](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/50073046591/artifacts/17127861513) | 642 | `829e7da74d506650ea1021e34b7018ff00e652d7b5fef6ebbd36d09aa728669f` |
| [cytv-macos-x64](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/50073046591/artifacts/17129236296) | 642 | `6d88beb359b2432dd452ac7bfd79cd278885f21b4fd0a612d8437161251357e5` |
| [cytv-macos-x64-desktop](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/50073046591/artifacts/17128846840) | 642 | `b7039a30f88ab1ed22d2ae8e27fb2ce3cdbe68381277819a3cc2b633fbbe7c80` |
| [cytv-android-arm64](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/50073046591/artifacts/17127195242) | 642 | `d1e58c7f7762611b35e4dcf0f265805e6aa86ec3b93ecf71faba604322761a8c` |

[Merge `3f0eeb19`](https://github.com/Razdva122/clean-your-tv-lg-webos/commit/3f0eeb19844fc745173608357ab3d80b5ac7f423)
at 07:13:09 on 18 December preserved the tested tree. All 22 executed
PR checks passed and six were skipped. The separate hosted policy
startup failure is recorded above. Four comments were posted from
07:14:02 to 07:14:20. Readback confirmed the links and one status per
issue. All four keep `bug` and `status:needs-info` pending previously
requested evidence.

| Issue | Feedback scope and remaining evidence |
| --- | --- |
| [#923](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/923#issuecomment-7827844388) | Root C1. Bounded standby work. Cold boot still needs an eligible schema 3 installation and physical Home. The original schema 2 session cannot be automatically rearmed. |
| [#983](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/983#issuecomment-7827846302) | Root UR78. Preserve a proven shutdown through Suspend. First Home and subsequent recovery on that TV remain unverified. |
| [#1036](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/1036#issuecomment-7827847891) | No-root C1. Wait for settled wake and cancel stale retries. The physical key failure before sleep and HDMI status are separate. No reinstall requested. |
| [#1136](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/1136#issuecomment-7827842649) | No-root G6. Close the popup on an observed streaming transition. The active Helper, hardware keys, launch delay and actual wake result remain open. |

No TV change or new device result was part of this handoff. No freeze,
build pin or release acceptance changed. The new Helper still needs the
published Home compatibility probe before a full candidate dispatch.
The issue build cannot establish hardware, OTA or rollback acceptance.

## 2026-12-18 Reopened No-root Home (#1144)

[PR #1144](https://github.com/Razdva122/clean-your-tv-lg-webos/pull/1144)
merged at [d249b5b0](https://github.com/Razdva122/clean-your-tv-lg-webos/commit/d249b5b04e19bc63938a6856e79a020a431f7e62)
with the same tree as the reviewed head `00580da1`. The
[PR tests](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/50209359289)
passed 16 jobs and skipped four. The separate hosted
[policy workflow](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/50209716420)
failed before starting any job. The main branch routing check at `676869aa`
passed locally with the actual PR refs. No protection settings changed.

The [1.34.1137 test was withdrawn for #1136](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/1136#issuecomment-7827965401).
On the source of that build (`ffaf3617`) and integration base `e41cd9c3`,
the packaged Home replay dismissed a reopened popup on a delayed scalar app
ID, first snapshot or missing popup generation. It missed the next switch
after a temporary settings panel. With #1144 all three insufficient signals
kept Home visible, Back dismissed it and a confirmed card switch uncovered
the player both with and without the panel. Local checks passed 269 cases
including compiled Helper and service compatibility. Chromium used packaged
1080p Home 1.25.0 with real watcher, controller and service code and simulated
SSAP, LS2, storage notifications and WAM.

Physical G6 acceptance is open. The original Helper needs a matching visible
card and popup on the extended subscription and a separate read. Physical
Home requires its generation in the popup. Support for these observations,
Helper attribution, standby and startup delay remain unverified.

## 2026-12-19 Root setup and Home Chooser integration

- [#1140](https://github.com/Razdva122/clean-your-tv-lg-webos/pull/1140)
  (`370261b0`) binds the Palm recovery activity ID across registration and
  the final check. [#1149](https://github.com/Razdva122/clean-your-tv-lg-webos/pull/1149)
  (`4899183e`) preserves a bounded create outcome across both checks. A
  matching pre-existing row never establishes that this attempt created it.
  The combined regression first failed in seven cases without the outcome.
  106 tests passed across registration, provisioning, native failure, startup
  guard, passive status and diagnostics, including the Node 0.12.2 test run
  separately. The outstanding #410 recovery evidence is still required.
- [#1155](https://github.com/Razdva122/clean-your-tv-lg-webos/pull/1155)
  (`3c80fde4`) documents No-root desktop storage estimates and reporting
  in DESKTOP_INSTALL and RECOVERY. It does not reduce package size (#1154).
- [#1156](https://github.com/Razdva122/clean-your-tv-lg-webos/pull/1156)
  (`df41a0c7`) uses the selected Python to distinguish missing, valid and
  unreadable Home mode records before removal. Reviewed CLI, INSTALL, the
  Root developer guide, all 13 localized reinstall instructions and the
  desktop-only continuation guarantee. On the host, 181 installer and
  translation tests passed. Windows exposed two stale simulated TV responses.
  With explicit absence in the fixture, 158 desktop recovery, maintenance and
  operation tests passed locally. The physical A1 restart in #997 remains open.

Runs and merges in December 2026 (UTC+05:00)

| PR | Head | Tests | Elapsed | PR checks | Merge |
| --- | --- | --- | --- | --- | --- |
| #1140 | `370261b0` | [12-17 23:41:03 to 12-18 12:31:11](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/50128960788) | 12:50:08 | 18 passed, 6 skipped | 12-19 14:01:11 `278b78c2` |
| #1155 | `3c80fde4` | [12-19 13:14:22 to 12-19 13:14:58](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/50464066118) | 00:00:36 | 9 passed, 10 skipped | 12-19 14:01:22 `5ef32fed` |
| #1156 | `64408950` | [12-19 14:03:11 to 12-19 14:07:54](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/50468485207) | 00:04:43 | Windows fixture failed, run cancelled | Superseded |
| #1149 | `4899183e` | [12-19 14:04:55 to 12-19 14:26:13](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/50468639682) | 00:21:18 | 22 passed, 7 skipped | 12-19 14:27:15 `3a0d7272` |
| #1156 | `df41a0c7` | [12-19 14:07:05 to 12-19 14:39:23](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/50468848546) | 00:32:18 | 19 passed, 9 skipped | 12-19 14:40:36 `bfcca410` |

Check totals use GitHub's PR rollup at the reviewed heads. The linked Tests
runs have overlapping wall times including queueing. The separate hosted
[Release PR policy](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/50468682908)
failed at startup without running jobs. The trusted `check_pr` from
`origin/main` at `676869aa` passed locally for all four heads targeting
`release/next`. No protection change or status override.

The inventory also catches up with the previously merged #1141–#1143,
#1145–#1148, #1150, #1152 and #1153. See the draft's scope table for
the affected issues. No new acceptance is attributed to these changes.
The exact integration handoff time and per-issue active minutes are unknown.
No owner wait, hardware operation, candidate selection or release in this pass.

## 2026-12-23 Candidate preparation and C3 rollback probe

Times in UTC. Handoff 15:36:03. Integration source `0ab18b84` after
v1.34.0 at `676869aa`. The 97 merged PRs match the inventory. Version
commit `cb9fba45` includes the revised Updater code and Android installer.
Single-package Homebrew remains outside this candidate.

- RC1053-ENGINE. The packaged Engine changed at 1.2.25. The signed
  transition from 1.2.25 to 1.2.26 passed with candidate SHA-256
  `84f78326a5e33fedf594dc980c89ccf0c11d4778063b102fee91dd6c2fa107e6`.
- Both signed v1.34.0 System catalogs authenticated the FHD and HD Home
  packages and the previous Helper. The legacy update feed targets an older
  release and was excluded from this comparison.
- Local macOS ARM64 cytv 0.29.0. The first dependency download required
  network access. The initial local TV build passed. The second incorporated
  Screensaver 0.0.8 and kept the identical Helper IPK. At 15:44 the frozen
  console smoke check hit a sandbox semaphore denial. The same binary passed
  outside the sandbox. Console and desktop verified 642 payload files and
  runtime. Desktop ZIP integrity passed. Four README tests and the policy
  from main passed. These local builds do not establish release acceptance.
- RC1053-TV-ROLLBACK (P00). Project OLED55C3RLA, firmware 43.21.71,
  SDK 11.2.0, saved Root SSH and paired network remote. Initially restored
  Root 0.30.0, LG Home, no pending operation. At 15:43:33 ordinary removal
  began. At 15:44:01 support upload failed before clean-target. Free space
  was sufficient. The same receipt resumed at 15:44:55 with a stable payload
  and requested a restart for process-idle verification. At 15:46:08 a
  software reboot reset uptime from 1222.51 to 34.03 seconds and cleared
  the temporary marker. Ordinary continuation confirmed complete removal.
  At 15:47:38 installation began with published FHD Home 1.25.0, its
  embedded companion resources and candidate Helper 0.11.14.
  At 15:49:39 installation completed. Readback matched 283 static application
  and service files, excluding the personalized inventory, mutable state and
  package records. No pending operation. With Helper running, a paired
  network HOME from Media Player produced a CYTV popup on two foreground
  reads a second apart. The compositor confirmed the popup separately.
  Focus and visual appearance were unavailable. The Back probe did not
  issue a key because the underlay was not identified. At 15:50:24 ordinary
  restore stopped Helper. Network HOME from Media Player reached LG Home
  and stayed there for a second.
  From 15:50:36 to 15:52:24 the installer restored the published Home and
  Helper 0.11.13 pair. All 283 files matched again. The saved Stop remained
  in place, no operation was pending and the same HOME test reached LG Home.
  The user action to start Helper was deliberately left available.
  At 15:52:27 verify_helper_transition passed against the actual IPKs.
  [Archive approval](../../native/helper-rollback-compatibility.json).
- Scope preflight passed two guardian shutdown cases and ten release input
  tests. No Homebrew approval selected. Owner approved ordinary removal,
  restart and QA installs before the operation. Exact approval wait and
  per-issue active minutes unknown. No user action requested for unattended QA.

### Final artifact checks still open

Retain RC1053-DIAG, UI, ROUTING, PULSE and ENGINE from the original table
and review the full run against changed inputs. P00 covers RC1053-TV-ROLLBACK
only for the matching archive. RC1053-TV-HOME, RC1053-TV-SAVER,
RC1053-TV-PULSE and RC1053-TV-BOOT need the final selected packages.
Keep the physical Remote, standby, AC startup and visual portions separate
from network checks. Add RC1053-SETUP (both installer paths and cleanup),
RC1053-ROOT-UPDATE and RC1053-NR-UPDATE (signed updates from the prior
release), RC1053-ENGINE-RECOVERY (own-package recovery), RC1053-OLD-CLIENT
(unchanged supervisor and client), and RC1053-SYSTEM-ROLLBACK (restore
the prior system). Check both launch surfaces, app opening, controls and
audio where applicable. This is a preflight record. No final acceptance,
approved deferral, publication or evidence for other TV models.

### First candidate failure inventory, 23 December UTC

[Full run 51374352665, attempt 1](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/51374352665)
started at 15:53:16 on `a75ea923`. [The original cases](#selected-verification-and-acceptance)
and [six additional cases](#final-artifact-checks-still-open) remain selected.
The scope report covers controls, startup, UI and update/recovery.

| Case IDs (RC1053 prefix) | Count | Result and reason |
| --- | --- | --- |
| ENGINE, TV-ROLLBACK | 2 | Observed passes. Engine transition and P00 above. Reuse requires matching Engine and Helper archives. |
| DIAG, ROUTING, PULSE | 3 | Existing focused host evidence in the original table. Input and timing changes still need the complete CI matrix, including the missing macOS shards. |
| UI | 1 | Failed in browser-themes (2). The reduced transition assertion saw a normal transition on simulated WAM 38. The aggregate browser and release jobs inherited the failure. |
| TV-HOME, TV-SAVER, TV-PULSE, TV-BOOT, SETUP | 5 | Blocked for final acceptance. The unsuccessful run cannot be pinned. ARM64 installer unavailable. Earlier C3 observations cover only P00. Physical Home, visible preview focus, sound, standby and AC startup also need the owner, currently away. |
| ROOT-UPDATE, NR-UPDATE, ENGINE-RECOVERY, OLD-CLIENT, SYSTEM-ROLLBACK | 5 | The protected System signer requires a successful pinned run. No signed candidate catalog, engine or update set exists for these cases. No substitution with the public channel. |

Exit for this attempt only, 16 selected, 2 observed passes, 3 with previous
host evidence, 1 observed failure, 10 blocked, 0 approved deferrals and 0
remaining independent untested cases on this attempt. Acceptance remains
open. Revisit all blocked cases on the first eligible pin.

The [failing browser job](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/51374352665/job/158727764203)
ended at 15:56:11. On macOS ARM64 Playwright 1.64.1 the original test
failed at the subsequent navigation assertion. Isolating identities alone
did not fix it. Instrumentation observed ArrowRight while RootLauncherRendered
was false for all three agents. HomeUIReady was insufficient. Waiting for the
actual guard and injecting each user agent in a separate context passed
both editions at 16:03:33, including styles, navigation and settings shadows.
The Linux style failure needs fresh CI confirmation.
[PR #1186](https://github.com/Razdva122/clean-your-tv-lg-webos/pull/1186)
changes only tests/themes/motion-ui.cjs. The test file is a guarded release
input. One replacement full run is required. No package or TV change is
justified solely by this test edit.

GitHub reported that no hosted runner acquired the ARM64 build and macOS
runtime shards 1, 2 and 4 after multiple attempts. The Linux shards passed.
The aggregate tests jobs saw the abandoned runtime matrix and browser failure.

The run ended at 16:41:37 after 48m21s. Windows, Linux, Intel Mac and
Android packaging passed. PR #1186 had the same hosted-runner acquisition
failure on four Mac jobs. Its completed individual tests passed. The
reviewed test-only diff at 0961944d keeps every assertion. No branch
protection requires a separate PR matrix. The replacement candidate
must pass all gates before selection.

### Replacement build 51385029118, 23 December UTC

[98-PR source 929e4875](https://github.com/Razdva122/clean-your-tv-lg-webos/commit/929e4875727ed8b4f13b1f5e4b1b4d2cac52c4cb).
Only the WAM test, release plan and ledger differ from the first run.
[Both WAM cases passed on Linux](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/51385029118/job/158765018657)
by 16:46:48. All browser checks passed. The Linux runtime matrix and
macOS runtime shard 2 passed. All five platform package jobs passed.

| Attempt | UTC interval | Outcome |
| --- | --- | --- |
| [1](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/51385029118/attempts/1) | 16:42:57–17:09:05 (26m08s) | Windows, Linux and Android built. Both Mac packages and four Mac runtime shards could not acquire hosted runners. |
| [2](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/51385029118/attempts/2) | 17:09:48–17:35:50 (26m02s) | Apple Silicon package and Mac runtime shard 2 passed. |
| [3](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/51385029118/attempts/3) | 17:36:06–18:08:41 (32m35s to observed completion) | Intel Mac package passed. |
| [4](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/51385029118/attempts/4) | 18:08:48–18:24:17 (15m29s) | No runner acquired for Mac runtime shards 1, 3 or 4. |
| [5](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/51385029118/attempts/5) | 18:24:32–18:40:00 (15m28s) | Same three jobs cancelled before execution. Both aggregate tests jobs and full-release failed. |

Retries targeted failed jobs only. Times include queuing, with retries
timed from dispatch observation. Attempt 5 ended with 21 successful jobs,
3 skips, 3 runner cancellations and 3 dependent failures. Resume with
`gh run rerun 51385029118 --failed` when hosted macOS capacity returns.
Do not start a new build or repeat P00 for unchanged packages.

**Artifact audit.** Each downloaded Actions ZIP matched the GitHub digest.
The assembly validators checked component versions, graphics and file hashes
in each extracted installer, including Android build metadata and signer
identity. These hashes are for the inner downloads, before public signing
or distribution.

| Installer | Files verified | SHA-256 |
| --- | ---: | --- |
| Apple Silicon CLI | 642 | `a8e1fc403ac1bbfdb83f17a4d880bdb157e260189837c7e81449dbdfd092f9d2` |
| cytv-macos-arm64.zip | 642 | `2a0cc20c0c5e44de91d34aeedb94421ff74b723cf807eb68e9a2e09195b7aa51` |
| cytv-macos-x64.zip | 642 | `9a0e3d4390a477a0e1c5e91ea92b96735428e7861ab5dd2e9f5abcd24103f760` |
| cytv-windows-x64-desktop.zip | 644 | `7cf043d3de3f1e593211b4c85dcbf34ccae0afc711ba07d4e27ad68925632e44` |
| cytv-linux-x64.deb | 642 | `83f7ebe0ba54a77b9d3a476bb8f18f5acfa3613e14f52f7655dd0406d9f26dc4` |
| cytv-android-arm64.apk | 642 | `d9ff38f93c73d33afb1f99b25711678b70b06cd0d5efd73ca20b9915c80775aa` |

At 17:56:39 all 642 Apple Silicon CLI payload entries matched the locally
prepared TV build. The exact Helper IPK and canonical archive matched P00.
The real-package Helper transition passed again. Desktop ARM64 audit passed
at 18:09:08, Android at 18:24:26, Intel and Linux at 18:28:45 and Windows
at 18:38:56. No additional device change. The project C3 remains on No-root
Home 1.25.0 and Helper 0.11.13 stopped, with LG Home verified.

[Original plan](#selected-verification-and-acceptance) and
[additional cases](#final-artifact-checks-still-open) retained. Of 16 cases,
UI and ENGINE passed, DIAG, ROUTING, PULSE and TV-ROLLBACK reuse earlier
evidence within its scope, 0 current observed case failures, 10 blocked,
0 approved deferrals and 0 independent untested cases on this attempt.
The three missing macOS shards separately block CI. The same ten final
device cases listed in the [failure inventory](#first-candidate-failure-inventory-23-december-utc)
remain blocked on a successful pin and, for the updater cases, protected
candidate signing. Physical owner checks remain unavailable. This is not
release acceptance. No stable publication or shipping notifications.

## 24 December UTC, hosted runner recovery

Handoff 02:59:15. Same [full run](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/51385029118)
and installer hashes as above. No new package build. At 03:03:55 all 98
inventory entries and 26 linked issues passed link validation.

| UTC | Work and evidence |
| --- | --- |
| 02:59:56–03:15:48 | Attempt 6, failed jobs only. GitHub could not allocate hosted macOS runners to shards 1, 3 and 4. No steps ran on those jobs. |
| 03:16:41–03:38:27 | Attempt 7 with debug logging. macOS 4 and 1 passed. [Shard 3](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/51385029118/job/159152463646) was cancelled before its first step with the same allocation error. |
| 03:38:49 | Requested just that job and its dependents. [Attempt 8, shard 3](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/51385029118/job/159163223911) started at 03:43:56. |

Local macOS ARM64 diagnosis while waiting, shards 1, 3 and 4 sequentially
03:00:05–03:28:20. The first runs had 30 distinct failing tests confined to
two modules. Firmware access rejects a writable temporary parent and storage
preview inherited the system locale. In an owner-controlled checkout with
English locale all 44 tests in those modules passed at 03:11:08. Another
54 Android checks passed. No change to product behavior or CI requirements.
At 03:05:27 both resolutions of both packaged launchers passed browser
navigation and launch rejection followed by a successful launch with a
simulated service bridge. No physical input or actual app launch inferred.

On the same C3 after network wake, published No-root Home 1.25.0 and Helper
0.11.13 remained stopped with no operation pending. Media Player to LG Home
via a single network HOME took approximately 0.30 s and held for one second.
This is the rollback precondition only. The published v1.34.0 macOS ARM64 CLI
was staged for recovery with verified SHA-256
`cdba42678fe6a78f8faae27200cd6746194124ba4b31af05352ea1063669acfb`.
Its signed bootstrap catalog passed both policy versions for all four variants.

Shard 3 completed successfully at 04:00:26, both aggregate test gates
by 04:00:37 and full-release at 04:00:55. Selected 51385029118:8,
source `929e4875727ed8b4f13b1f5e4b1b4d2cac52c4cb`. All previous
installer checks remain applicable. Protected System signing is now
required for the five update cases. The final ARM64 installer is needed
for SETUP and the four open TV cases. No prior device run covers it.

### Signed candidate and previous client

Pin commit `39a7049e` pushed at 04:01:39. [Private signing](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/51505437297)
04:01:41–04:03:15, publish disabled. Artifact 17735916562, ZIP SHA-256
`61bc1dba71546c3d6112f91caaaf78d3368d80d8e1574b24382a66ba63f02603`.
Verified the source, run and attempt, CLI artifact digest, file inventory
hashes, pinned bootstrap signature, four manifests and exact component
and Engine bytes against the packaged CLI. Engine 1.2.26 SHA-256
`84f78326a5e33fedf594dc980c89ccf0c11d4778063b102fee91dd6c2fa107e6`.

RC1053-OLD-CLIENT, 04:05. The unchanged v1.34.0 CLI supervisor 1.2.13
and Engine 1.2.25 verified both signed catalogs and offered v1.35.0 for
all four edition/resolution combinations with simulated installed summaries
and local transport. Real temporary slots staged the Engine, inspected its
own IPK, activated 1.2.26 and restored 1.2.25 on cancellation after reopening
the store before handoff. At 04:09:05 the candidate Engine inspected all
12 component entries in each release, including companion recipes. Prior
components extracted or prepared from the published CLI matched their signed
hashes. This does not cover live LS2, service registration or OTA rollback.

### Project C3 on 51385029118:8

OLED55C3RLA, 43.21.71, SDK 11.2.0. Physical remote model unknown.
Apple Silicon CLI 0.29.0 from the installer table, network remote over SSAP.
No-root with root SSH, 04:02:08–04:03:54. The installer verified Home
1.26.0 and Helper 0.11.14, preserved Stop and requested explicit Start.
Status confirmed both versions and no pending operation. Start through the
Helper panel reached running at 04:05:04. After closing the previous popup,
Media Player plus one network HOME reached LG Home at 0.31 s and the
CYTV Home popup at 0.87 s, still present after 12 s. Three network HOME
presses returned LG Home but left Helper running. The hardware relay
requires physical input. Ordinary Restore succeeded. Software reboot
04:07:06–04:08:14 reset uptime from 3980 to 60 seconds and removed the
temporary marker. Helper stayed stopped. Media Player to stable LG Home
took 0.29 s. No AC or standby inference.

Post-boot navigation sequences did not verify panel focus or repeat Start.
At 04:10:34 the explicit panel Start launch parameters over SSAP reached
running. The active restart 04:10:42–04:11:50 reset uptime from 211 to 61
seconds and removed the marker. Helper was running and the Home popup
was already visible. After dismissing it, a single network HOME from
Media Player reached LG Home at 0.41 s and CYTV popup at 1.01 s, retained
through 12 s. No physical triple-Home, AC, standby or audio result.
The popup ID alone cannot establish focus or visual contents. Screen
capture unavailable. No supported unpublished System catalog endpoint
for the installed client. See [signing scope](../development/SYSTEM-SELF-UPDATE.md#sign-a-pinned-candidate-catalog).
No remaining independent automated case requiring this No-root installation
identified before changing editions. Removal started at 04:12:36. The
installer required restart at 04:13:47.

04:13:52–04:14:35 reboot for removal verified by marker and uptime
186 to 38 seconds. The original uninstall continued at 04:14:41 and
confirmed clean removal at 04:15:29, including services, private cleanup
and startup with no temporary files retained.

Root installation 04:15:35–04:17:19, packages verified, launch accepted,
Root state verified. No pending operation. Active guardian with fresh
pulse files on four one-second samples. Ordinary relaunch from Media Player
with no CYTV window produced the Root popup. Back removed that window.
From Media Player without any CYTV popup, one network HOME opened
`com.cleanyourtv.root.preview` over the player at 0.30 s, retained through
12 s. Both routes use the same popup ID. This cannot distinguish full
Home from Ribbon. No physical input inferred.

Readback confirmed Root and Ribbon 0.31.0, Root Updater 0.6.17 and
Screensaver 0.0.8. No prior System Updater or retained state. Ordinary
enable-system-updates 04:18:30–04:19:00 installed supervisor 1.2.13 and
Engine 1.2.26. Verified terminal evidence and cache sizes and hashes for
the three Root baseline components and supervisor IPK. Active intent,
guardian and integrity verification with no installer operation pending.
Hardware validation remained false.

Root software restart began at 04:19:30. Delayed disconnect on the original
SSH session. A new read at 04:22 verified matching device identity, marker
absence and uptime 334 to 144 seconds. Confirmed active guardian, integrity,
active intent, CYTV Home assignment and no pending installer operation.
After dismissing the startup popup, Media Player plus network HOME opened
Root at 0.31 s, retained through 12 s. No second restart.

Ordinary Root Restore 04:23:27–04:23:59. Readback at 04:24:06 showed
restored, disabled intent, guardian inactive, LG Home and no pending operation.
The initial LG Home read still had the previous Root popup above it. Back
dismissed it. A fresh single network HOME from unobstructed Media Player
reached LG Home at 0.32 s with no CYTV popup through 12 s. Left Root
0.31.0 installed and control disabled, matching the original stock routing.

### Exit reconciliation for 51385029118 attempt 8

[Original selection](#selected-verification-and-acceptance) and
[additional cases](#final-artifact-checks-still-open). Retain all 16 cases.
The above C3 observations cover this device only.

| RC1053 case | Disposition and evidence |
| --- | --- |
| DIAG, UI, ROUTING, PULSE, ENGINE | Five host passes. Full validation succeeded including the missing macOS jobs, browser fix and packaged checks. See the [build](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/51385029118) and signed catalog checks above. |
| TV-ROLLBACK | Reused P00, matching Helper archive. |
| SETUP, TV-PULSE | Two observed passes. Both installer paths, edition cleanup, Root Restore, active guardian under deployment and after restart as recorded above. The open popup required Back. |
| OLD-CLIENT | Observed host pass with the unchanged published client. Live handoff is tracked below. |
| TV-HOME | Blocked for physical key path and visual distinction of Ribbon versus full Home. Same window ID. Network routes and Back observed. |
| TV-SAVER | Blocked on observable settings focus and visual preview. Private capture unavailable and no local observer. Popup and inline OK, Back and focus return cannot be certified. Actual tile selection and audible playback also require local observation. |
| TV-BOOT | Blocked on physical triple Home, standby and AC startup. Network presses did not trigger the hardware stop. Ordinary Stop and explicit Start software restarts passed separately. |
| ROOT-UPDATE, NR-UPDATE | Blocked on supported delivery of the unpublished bootstrap to the prior client. Its online endpoint serves the published channel. The separate Root-only envelope does not carry the full System transition. No feed override or stable publication. |
| ENGINE-RECOVERY, SYSTEM-ROLLBACK | Blocked on the live signed transition above. No eligible own-package repair from the older public Engine and no completed System update transaction to roll back. Local slot cancellation, cached baseline and LG Home Restore are distinct operations. |

Eight observed passes, one reused, zero confirmed case failures, seven
blocked, zero approved deferrals and zero independent untested cases.
The panel navigation uncertainty, retained popup and network triple-Home
observation remain recorded. This inventory does not grant acceptance.
No publication or issue shipping notifications.

## 24 December UTC, physical remote and System delivery

Handoff 04:26:33. Same 51385029118:8 and project C3, Root 0.31.0,
Root Updater 0.6.17, Screensaver 0.0.8, macOS ARM64 installer 0.29.0.
Owner present with physical remote, exact remote model unknown.

- TV-HOME. Ordinary relaunch over Media Player at 04:27:27. The running
  app reported full presentation. From a foreground app the physical
  Home case showed overlay at 04:29:29. Dismissal at 04:29:48 returned
  to the underlying surface and ordinary CYTV launch at 04:29:52
  showed full again. Owner reported normal operation except preview
  responsiveness. No independent audio measurement.
- TV-SAVER. Real popup appeared 04:30:26–04:30:33 and 04:30:50–04:30:51,
  with focus on Preview after dismissal. Physical OK and Back exercised.
  Network remote timing on the same installation gave five opens in
  1.814–2.832 s and two missed repeats over 12 s. Both exit keys closed
  the popup in 0.191–0.291 s. One missed repeat logged keydown and click
  1 ms apart with an enabled, focused button. Owner explicitly selected
  separate non-blocking follow-up [#1189](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/1189).
  Active work per issue unknown. No product fix in the frozen candidate.
  Inline fallback still requires a device without the popup or equivalent
  targeted evidence.
- The previous and candidate supervisor IPKs and the signed Engine IPK
  all have SHA-256 `38262ae19da238951737444e80fc8b592823543ea896321a05a9888b0a061e5c`.
  Pinned bootstrap envelope SHA-256
  `bcb40568af4bbd1471bf64d669fe3fce24a97256b98baddbf2d376f2aa8ad9e2`.
  The installed verifier accepted the private catalog. Eight host checks
  covered the signed offer, invalid inputs, profile and previous client.
  One-shot QA delivery uses the isolated acceptance loader and a process-local
  adapter for the catalog and Engine archive. Verification stays with
  the original installed policy. No changes to pinned code, public URLs,
  signatures, journal rules or health checks. This cannot verify public
  online delivery.

### Recovery and new exit check before fixes

04:35–04:38. Real UI profile supplied privately. Same-version repair
received a terminal installer receipt. Activation timed out waiting for
LS2 readiness. The real UI status replied in 2.56 s, recovery-required.
Ordinary reconcile at 04:37 resumed activation only. At 04:37:43 both
Engine and migration journals were complete with terminal proof. Subsequent
service status complete, baseline verified and captured profile byte-identical.
The transient readiness failure remains an observation, not a clean first try.

04:38:26–04:40:29. ROOT-UPDATE needs the published baseline because the
desktop candidate is already at target versions. Ordinary removal to prepare
that baseline stopped with root-worker-busy. Status at 04:40:42 retained
the original request. The device had a terminal system-engine owner,
complete engine and supervisor migration, and no product update transaction.
The removal admission list does not include that terminal owner. No lease,
receipt or fence was manually edited.

[Original cases](#selected-verification-and-acceptance) and
[additions](#final-artifact-checks-still-open), 16 retained. Nine observed
passes (DIAG, UI, ROUTING, PULSE, ENGINE, TV-HOME, TV-PULSE, OLD-CLIENT,
ENGINE-RECOVERY after supported resume), one reused TV-ROLLBACK, two
observed failures (SETUP removal after repair and TV-SAVER timing #1189,
the latter explicitly non-blocking). Four blocked. ROOT-UPDATE and
NR-UPDATE require the prior installation, TV-BOOT requires the No-root
installation and SYSTEM-ROLLBACK requires a completed forward transition.
The original pending removal prevents those edition changes. Zero case
deferrals and zero independent untested cases. Inline visual fallback remains
unobserved on the popup-capable C3. Revisit dependencies after cleanup.

### 24 December UTC — Root forward transition from v1.34.0

Same C3, Mac ARM64, physical remote model unknown, candidate 51385029118:8
and private signing 51505437297. Handoff 04:26:33. At 04:42:40 both positive
removal regressions reproduced Busy. #1190 changed only the coordinator and
bundle manifest in the focused recovery payload. The removal suite covered
160 tests across the local run and focused rerun. Original request resumed
04:43:25–04:44:22. Restart verified 04:44:30–04:45:14 by uptime and marker
loss. Clean removal verified 04:46:03. Replacement installer acceptance pending.

04:46:09–04:48:30 published Root installation and System setup. The first
private delivery harness reserved the product operation before the Engine,
which correctly refused Busy before starting either transaction. Ordinary
removal from 04:53:47, verified restart and verified clean 04:56:33.
Stable installation and System setup completed 04:58:49. The corrected
cache staging holds the mutex without reserving a product operation.
Exclusion test and eight adapter tests passed. Profile, infrastructure and
cached packages matched the original baseline. The installed verifier checks
the private signed catalog and packages. Public feed downloads remain untested.

05:00 forward transition from Engine 1.2.25. At 05:03 the supervisor
activation readiness check timed out again. Home status responded in 3.41 s.
Reconcile acknowledged in 2.77 s. Migration complete at 05:03:47, Engine
complete and product backed up by 05:04:36. This requires recovery on first
activation even though the original transaction can continue.

05:06:07 all three install legs terminal. Verifying 05:06:41, complete with
Home resumed 05:07:18. Root 0.31.0, Root Updater 0.6.17 and infrastructure
0.31.0 verified, Engine 1.2.26. Infrastructure receipt and original rollback
cache hashes unchanged. The actual launcher profile was byte-identical.
Service status complete with retained rollback available. Physical controls,
audio and emergency stop requested before changing this state.

### 24 December UTC — Retained Root rollback and scheduling

05:21:47 resumed with owner confirmation of physical controls, sound and
emergency escape on updated Root. At 05:21:55 LG Home selected, guardian
inactive and intent off. Reopened CYTV for the ordinary System Updater
service without enabling Home. Status complete with rollback available.
One request acknowledged rolling-back at 05:22:42. By 05:24:18 all three
rollback legs had terminal evidence. Verifying at 05:24:53, rolled-back
including Home handling at 05:25:29. Root 0.30.0, Root Updater 0.6.16
and infrastructure 0.30.0 matched the original baseline. Profile, original
cache and infrastructure hashes matched. Engine remained 1.2.26. The service
no longer offered rollback. This verifies product rollback only.

05:26:08 LG Home still selected with intent off. Network Home from Media
Player reached LG Home, but the full CYTV window launched for health
was still visible. Network app-close was denied. Back dismissed the window.
From com.webos.app.mediadiscovery one network Home reached the expected
com.webos.app.home and stayed there after one second without a CYTV popup.
Physical controls after rollback requested separately.

05:24:31 #1190 merged as 6d3c2223 with explicit maintainer direction to
continue without waiting on optional PR macOS jobs. Three runtime shards
and HEIC were queued at the last pre-merge check. Linux passed. The full
candidate still needs native validation. The old pin cannot cover changes
to root-edition/install_driver.py.

05:29:33 #1191 merged as 8ecad398. Local CI suite passed 70 tests and
the isolated full versus quarter receipt check passed. PR GitHub matrix
selected one Mac runtime and four Linux runtimes, with HEIC separate.
Hosted execution pending. The release-inputs comparison requires a new
candidate for the driver, tests, runtime workflow and scope/evidence tools.
P00 and the Helper transition verification above cover identical packages.
No Homebrew approval selected. Engine preflight against signed v1.34.0
passed, 1.2.25 to 1.2.26, candidate archive SHA-256
`84f78326a5e33fedf594dc980c89ccf0c11d4778063b102fee91dd6c2fa107e6`.

Interim reconciliation of the original 16 cases for attempt 8. Ten observed
passes including ROOT-UPDATE with supported recovery, one reused P00, two
observed failures (SETUP on the old CLI with focused recovery verified,
TV-SAVER responsiveness #1189). Three open cases. SYSTEM-ROLLBACK requires
physical controls on the restored version. NR-UPDATE and TV-BOOT require
switching editions after that check. No cases removed. Final installer
evidence and publication are pending.

### 24 December UTC — No-root signed transition and physical checks

Handoff 05:38:54. Project OLED55C3RLA, firmware 43.21.71, SDK 11.2.0,
physical remote model unknown. Owner confirmed normal controls, sound
and LG Home after Root rollback. The replacement run 51518317181 was
dispatched at 05:30:57 on 2df2c63c. Both scope checks passed by 05:31:56.
One macOS runtime job was selected. PR runs are not candidate acceptance.

NR-UPDATE. macOS ARM64, saved root SSH, No-root edition on a rooted TV.
Ordinary Root removal 05:40:14–05:41:13. Software restart 05:41:18–05:42:02
verified uptime 2780.5 to 39.75 seconds and marker loss. Clean removal
confirmed 05:42:59. Published v1.34.0 CLI installed Home 1.25.0 and Helper
0.11.13 by 05:44:46. Its CLI lacks the read-only status flag, so the current
read-only probe checked both versions and no pending operation. The ordinary
installation omitted Home Updater. Verified original signed installer IPK
and completed transition fence, installed matching Home Updater 0.6.16
through the packaged independent observer with terminal evidence. Published
System setup 05:45:16–05:45:43. Baseline verified, Engine 1.2.25.
Eight transport and profile checks passed.

05:46:59 Helper running, startup and Home enabled, no stop marker. Private
signed set from 51385029118:8 and 51505437297 using the No-root variant.
Carrier and signed packages require comparison against the replacement.
The installed bootstrap again timed out waiting for bus readiness during
activation. At 05:48:27 no product transaction existed yet. From Home the
status replied in 2.41 s and normal reconcile in 2.46 s. No repeat package
submission. Backup observed 05:49:08, verification 05:49:48 and both Home
and product complete 05:50:05. All three terminal installs verified, Home
1.26.0, Helper 0.11.14, Home Updater 0.6.17 and Engine 1.2.26. Profile
byte-identical and baseline cache intact. Same boot, Helper running, startup
and Home enabled. Service offered rollback. Public feed download and separate
No-root rollback were not tested.

The first Back left the existing full popup over the Media Player. A further
Back dismissed it. From unobstructed com.webos.app.mediadiscovery a single
network Home reached com.webos.app.home at 0.29 s and the expected
com.gathin.tvhome popup at 1.15 s, stable through 12 seconds.

TV-BOOT. Owner confirmed the expected result for app launch, sound and
physical triple Home followed by one Home. At 05:52:54 the original boot
was unchanged. Helper stopped, blocked marker present, saved Home and
startup flags still enabled. LG Home foreground with no CYTV popup.
The service checks the marker before claiming startup. Standby and
mains-off checks need separate owner observations. Later status alone
cannot establish the power sequence.

05:58 Linux desktop candidate 51518317181, Debian package SHA-256
`97ef0251d98b2df961ec81effd17ca3abff349aa17f7902235e98c6b788bc46c`.
Verified 642 payload files and versions. Linux Helper IPK matches the
earlier Linux installer byte for byte. Its raw and canonical hashes differ
from signed OTA Helper. Comparing archive members shows only pair-en.bmp
and pair-ru.bmp differ. No substitute for the Apple Silicon release input.

06:01:35 same boot, Helper still stopped with marker and LG Home shown.
Owner confirmation of standby and wake pending. The power probe reported
Active with no matching history. No inference from elapsed time.
06:04 Windows desktop ZIP verified 644 files, SHA-256
`f9f1f77ba005815a59d9b127f0aa31554b0e5bd563e8411dac0e2edddd2471a0`.
No-root IPKs match signed packages. System bundle metadata differs from
the Mac CLI but matches the previous Windows build. Comparing Windows
to Windows, only the removal driver and associated manifests changed.
06:05 Android ARM64 APK verified 642 files, build source and signer record,
SHA-256 `aa890ff8e8bd84425a7877d574477f17a4cdc45a3c6d5dd6a1141c5ed2aa08ab`.
Helper matched the previous Android build and has the same two image
differences versus OTA as Linux.

Interim [16-case plan](#final-artifact-checks-still-open) on 51385029118:8.
Twelve observed passes including both updates with recovery and retained
Root rollback, one reused P00, two observed failures (SETUP on the old
installer, TV-SAVER timing tracked separately), TV-BOOT still open for
physical standby, cold start and explicit Start. No deferrals. Replacement
installer acceptance, signed equivalence and service readiness on first
activation remain separate gaps. No publication.

### 24 December UTC — Replacement installer verification

Run 51518317181 on 2df2c63c. At 06:12 attempt 1 finished with hosted
runner allocation failures on macOS runtime and WebKit/HEIC. No runner
or test step on either job. GitHub reported constrained arm64 capacity.
Retried failed jobs only. Attempt 2 still queued for both at 06:27.

Verified GitHub artifact digests and installer payloads. Both Mac desktop
archives and the Apple Silicon CLI passed version and 642-file checks.
The No-root packages match the earlier signed set exactly. The CLI differs
from the focused removal payload only in three legacy Root Beta entries.
This comparison does not certify publication or replace final signing.

| Asset | SHA-256 |
| --- | --- |
| Apple Silicon CLI | `9b3f50276f71d87934b2161188b29fbe7cde0cdd863f2d212722643a57564723` |
| macOS arm64 ZIP | `8132e22fcb5e8d10326cbe9ae8711f8d69217b7c1087207a64853a613ae77d58` |
| macOS Intel ZIP | `885f185c232254729bf3daf866a660d7a07c88204e0f733b87e03682eb291be7` |

### 24 December UTC — System inputs and offline Root validation

Attempt 2 again received no Mac runners for runtime or HEIC (zero steps,
hosted allocation errors). Failed jobs retried at 06:29. Both acquired
runners on attempt 3. HEIC passed by 06:37.

Local pre-signing comparison from the verified Apple Silicon CLI at 06:38.
All four variants prepared. Against 51505437297 the only changed archive
is root-infrastructure_0.31.0.tar.gz, plus catalog and manifest metadata.
The archive is byte-identical to the focused cleanup build. Its only changed
member from the earlier signed set is updater/install_driver.py.
The No-root packages, Root IPKs and Engine archive are unchanged.

At 06:39 a disposable filesystem fixture used the packaged Device inspector,
transition validator and installed-file verifier against 89 members for
each of published 0.30.0, replacement 0.31.0 and restored 0.30.0. All three
passed. An unknown install_driver.py was rejected. Replacement archive
SHA-256 `902fdc10811dffb13b3deae09eadb7880bd407e65f3424907fe86ca9f3f940a3`.
This covers file admission and readback only. The previous hardware run
cannot prove installation of changed Root infrastructure. Keep that gap
separate from unchanged No-root assets and host checks.

## 24 December UTC — replacement CI and private System signing

2026-12-24 UTC. Handoff 06:48:23, PR inventory verified 06:49. Mac runtime 06:29:53–07:22:04 (52m11s). Full CI passed at 07:22:41. Pinned at 07:23 in 7c9aaf52. Private System signing 07:23:18–07:24:43. Archive and stable verifier checks completed 07:28:23.

[Full candidate 51518317181 attempt 3](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/51518317181/attempts/3)
passed from 2df2c63c79625200a56a1b5a6441ff26597d89a7. The earlier attempts
lacked Mac runner capacity. Successful installers were retained. Scope
review counted 100 PRs and 26 linked issues. All 25 open issues had one
status label each.

[Private signing 51535346102](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/51535346102)
on 7c9aaf52 produced artifact 17746774592. Verified ZIP SHA-256
`e0b1ef4b6047f97d9b535eea7ea23b34b92195282b86ada7509e39af2fb43691`.
The source, attempt, versions, Apple Silicon CLI artifact digest and all 11
file hashes agreed with the independently prepared candidate. Signed bootstrap
SHA-256 `c80f3592edd7d4a10d5f0c6c99c596ce790463ab262aeec7058497f771cbc198`.

The v1.34.0 verification policy authenticated the catalog locally. Ten
host checks passed with local transport, including offer and repair eligibility
for both editions, signature and Engine rejection, version and reservation
checks. For Root and No-root at both resolutions, all three components per
variant matched and all 12 individual truncations were rejected by the
delivery fixture. No public feed, live activation or physical rollback was
tested by these checks. ROOT-UPDATE, SYSTEM-ROLLBACK and SETUP still need
evidence for the changed Root driver. Acceptance remains open.

## 24 December UTC — final installer and signed Root transition

Handoff 07:33:54. [Pinned build 51518317181:3](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/51518317181/attempts/3)
and [private signing 51535346102](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/51535346102).
Project OLED55C3RLA, firmware 43.21.71, SDK 11.2.0, physical remote model
unknown. macOS Apple Silicon CLI 0.29.0, existing Root SSH. This is one
rooted TV. No claim for other models, unrooted TVs or public delivery.

**SETUP and ENGINE-RECOVERY.** No-root removal with System Updater present
requested the saved Root connection. Full removal on that connection completed
both goals after a verified restart at 07:53. Root 0.31.0 installed by 07:55.
Same-version signed Engine 1.2.26 repair had a terminal installation receipt
but paused during service activation. Recovery resumed the original request.
The migration and Engine journals completed, no product transaction existed
and the Home profile matched byte for byte. At 08:01:42 the final installer
accepted removal without the earlier busy error. Restart confirmed by uptime
604 to 42 seconds and disappearance of the temporary marker. At 08:03:31
private and full cleanup verified without retained temporary files. #1190 passes.

**ROOT-UPDATE.** Published v1.34.0 CLI installation completed at 08:05:31.
Verified Root 0.30.0, Updater 0.6.16 and infrastructure 0.30.0, all three
cached rollback packages and no pending operation. The installed verifier
accepted the signed candidate via private transport. Activation required
Recovery at 08:11:38. One reconcile at 08:12:05 continued the same request.
Home resumed by 08:15:50. At 08:16:20 all three install receipts were terminal,
installed files verified and component hashes matched the signed Root 0.31.0,
Updater 0.6.17 and infrastructure 0.31.0. Original package hashes and captured
profile were unchanged. Guardian active. One network Home from unobstructed
Media Player opened the Root popup in 0.47 seconds and retained it through
four seconds. The service reported Engine 1.2.26 and offered rollback.

**Private transport limitation.** The QA worker inherited an SSH input
stream at EOF. The firmware status command exited successfully with empty
output. With standard input set to /dev/null as in Bootstrap.wake, the same
request returned matching operation status in 2.92 and 3.57 seconds. The
normal recovery worker completed activation. This explains the harness
timeout without demonstrating a first-attempt public OTA result. No package
was resubmitted. No changes to the signed client or its validation policy.

**SYSTEM-ROLLBACK.** One request at 08:18. The first call returned no
usable response. Readback showed rolling-back at 08:18:43. No retry.
Verifying at 08:20:39. Product and Home both rolled back by 08:21:17.
At 08:21:48 all three rollback receipts were terminal. Root 0.30.0,
Updater 0.6.16 and infrastructure 0.30.0, installed file checks, active
and retained package hashes and the pre-update Home profile matched.
Engine remained at 1.2.26. No second rollback offered. Root Home selected,
guardian active, no pending operation. At 08:22:17 a network Home from
Media Player restored the Root popup in 0.47 seconds, stable through four
seconds. Earlier physical controls and sound results cover matching app
packages. The network remote alone does not establish those properties.

### Exit reconciliation

[Original cases](#selected-verification-and-acceptance) and
[additional final cases](#final-artifact-checks-still-open), 16 selected.
Fourteen passes including supported recovery, one reused P00 and one
observed non-blocking failure. Zero blocked, deferred or independently
untested cases. No acceptance inferred for paths outside the selected plan.

- DIAG, UI, ROUTING, PULSE and ENGINE retain the focused results and complete
  pinned validation. TV-HOME and TV-PULSE retain matching application and
  guardian evidence. TV-ROLLBACK reuses P00 for the identical Helper.
- SETUP, OLD-CLIENT, ENGINE-RECOVERY, ROOT-UPDATE and SYSTEM-ROLLBACK
  include the final checks above. NR-UPDATE retains matching signed components
  and Engine. TV-BOOT covers the physical emergency Stop latch and explicit
  restart on the matching Helper. It does not certify every LG wake surface.
- TV-SAVER remains [#1189](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/1189).
  Preview responsiveness is non-blocking by maintainer decision. Inline
  fallback on hardware without popup support remains outside this C3 result.
