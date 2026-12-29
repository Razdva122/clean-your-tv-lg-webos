# v1.38.2 RC1 verification

Handoff 2026-12-29 07:18:39 UTC. [Candidate PR](https://github.com/Razdva122/clean-your-tv-lg-webos/pull/1293).
See the [final reconciliation](#final-reconciliation) for scoped C3 acceptance. Publication is pending.

## Scope and preflight

- #1287, #1294 and #1295 passed their PR checks. The integrated Git tree at
  21fb6087420450c8826ff8c5bffd8b2d72437751 matched the combined local test tree.
  Six Homebrew Pages tests and four README tests passed. The validator from
  main accepted the candidate README. No linked issues in the collected plan.
- The previous signed v1.38.1 Engine and the candidate installer Engine
  1.2.30 matched SHA-256
  3b0931d0992894a4fcc8b54f353549fb7d045556b7978b2dbbe30b1c6c58696f.
  Helper and its public baseline are unchanged. No new Homebrew promotion.
- Review covered README, release notes, Homebrew setup, recovery and the
  localized guide links. The dock correction changes no controls, privileges,
  prerequisites or recovery steps. The separate site needs its own catalog refresh.

## Selected verification

| ID | Evidence needed | State |
| --- | --- | --- |
| RC1-01 | Trusted full candidate and platform artifacts for the frozen source | Passed, attempt 2 |
| RC1-02 | Scroll through dock rows, verify title clearance and restore header in both editions | Passed, all three candidate theme shards and browser gate |
| RC1-03 | Root and No-root summaries, matching YAML, package identity and catalog hashes | Passed with four published packages and all ten catalog files |
| RC1-04 | Legacy page paths, queries, fragments and direct JSON | Passed for five browser routes and catalog checks on #1295. Deployment outside RC |
| RC1-05 | Verify packaged launcher versions and unchanged Helper and Engine against signed baselines | Passed for the Android and macOS ARM64 payloads |
| RC1-06 | C3 Root dock scroll and network Home on the selected authenticated build | Passed on the matching generation 1 baseline after separate System signing |

## Separate unresolved work

No migration code is included. On the C3, T1 through T5 passed. T6 was
denied on both attempts. The source retained settings and Home. T7 and the
target Stop part of T8 need a verified receipt. Independent recovery passed.
See [#1296](https://github.com/Razdva122/clean-your-tv-lg-webos/pull/1296).
The W17M change in [#1292](https://github.com/Razdva122/clean-your-tv-lg-webos/pull/1292)
needs exact-head checks and target hardware evidence. No C3 result substitutes
for W17M registration, boot recovery or persistence after cold boot.

## Build evidence

[Run 52472466508](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/52472466508)
started at 07:24:18 UTC from d32e055bd4f0cc57f29992c50d61b1eb1889efa3.
Attempt 1 passed 22 jobs. The hosted ARM64 Mac was unavailable from 07:25:03
until cancellation at 07:40:05 without executing a step. Only that job was
retried at 07:43:26. Attempt 2 completed successfully with 23 passed and
three conditional skips (Homebrew promotion, Windows fixtures and weather).
The complete release marker, Android emulator, HEIC on both hosts and all
four desktop builds passed. No public release was dispatched.

| Artifact | GitHub ID | Archive SHA-256 |
| --- | --- | --- |
| cytv-android-arm64 | 18125316126 | `321b0b6de27f2e90a036f2dcc15c1e44255020161ecafd8a7605192ebbc9616f` |
| cytv-linux-x64 | 18125243097 | `9b9b0ab0f39d5b59a9e259f625996602f9de616d6f55aa4ae3d199c150ef1906` |
| cytv-linux-x64-desktop | 18125730711 | `44d6556ecbf1176277452bcb2756813c85c62ae6a5fe673f2d9b7f177ceabd10` |
| cytv-macos-arm64 | 18125686336 | `e84671a282e31a4c5270f121cfdab819955c8cd1640f704a1d55fac089ed8381` |
| cytv-macos-arm64-desktop | 18126116030 | `a0f14822044ad2853aab581aaaffa40bc0482b1e2de7b2b3b43c8b8c675a2b8e` |
| cytv-macos-x64 | 18125620120 | `f89155e5211a4424bc607e46c3d4d34db5d86a507149f0210a111b066f8f4a86` |
| cytv-macos-x64-desktop | 18125840032 | `99f3329dcfcdf163c4bf4225939084cb6ca87e85313fd3976257db47d229c529` |
| cytv-windows-x64 | 18125720973 | `e4307193133cef486c188b828c57499055e91fd0d3da77b6a3d599c41bc78b05` |
| cytv-windows-x64-desktop | 18124709501 | `0934928f9e24ffdad1dea5f43b7f793cfe7d5bdf6d76bb1c8e4bc172c9a306b0` |

The table records GitHub archive digests. The Android package matched its
build report, signer record and source. All 642 embedded entries passed.
APK SHA-256 `f7d19896dd28513f5f989251c12f33128924751403abb5c925a935b5a1446bcd`.
The Android Helper differs from the signed OTA in two pairing bitmaps.
It matches the published v1.38.1 Android Helper byte for byte, SHA-256
`d9f2c188bb215266b411246002751f10c30d58e522e19d13ca6479c9ab03df94`.

The ARM64 Mac job finished at 07:49:08 UTC. Local archive verification
finished at 07:53 UTC. All 642 entries passed. The Helper matched the
verified signed v1.38.1 OTA digest
`560e380cadb9da077457c9b671920550423227d50a996d0ce142bb4ffcd4bf96`.
Home 1.29.1 SHA-256 `0479e45e1919263d880faaf945638a3f5f1bf269ccf1343bf09aa8cff5d8b51b`.
Root 0.34.1 SHA-256 `0d800beae2bb2d02d44b6b278bd1e0f803014351b82a1e369f7723b3c0876403`.

## Initial build exit

Six selected cases. Four observed passes (01, 02, 03, 05), one covered
by matching evidence (04), one blocked (06), zero failures, no approved
deferrals and no independent untested cases. RC1-06 was authorized after the initial build audit.

## RC1-06 device preflight (07:54–07:56 UTC)

Project OLED55C3RLA, firmware 43.21.71, SDK 11.2.0. macOS, Root SSH,
network remote. The [private signing run](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/52476701384)
at 5d3d08b2108e859cb6ef7a817e62e95611f3b6ef refused the Root candidate.
No release or signed test package resulted. The extracted Root declares
companion protocol 3. The Root-only signer requires preliminary direct TV
provenance for protocol 3, which this full desktop build cannot provide.
A preliminary package cannot certify this candidate.

Independently, the C3 has a generation 2 two-component single-tile baseline
(Root and infrastructure 0.34.0, System Updater 1.2.13). The ARM64 artifact
provides a generation 1 three-component Root 0.34.1 set. No cross-generation
install, uninstallation or rollback attempted. The running profile was saved
privately. A pre-existing popup prevented the first baseline start. After
confirming Media Player alone, one network HOME opened the expected
com.cleanyourtv.root.preview popup and it remained visible. Current Root
remains working. Candidate dock scrolling and Home on hardware, physical
remote and rollback remain unverified. No change to the six-case totals.

## RC1-06 signing investigation and supported route

The [pinned System signing workflow](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/52477716082)
succeeded with publication disabled against the original RC1 build 52472466508:2.
The Root-only refusal above applies to a different signing mode. The full
Ribbon release requires System QA. No signing policy change was needed.
Verification completed 2026-12-29 08:04 UTC.

- Artifact 18126452235 SHA-256 `75c2c13fd6a85903861276a87f8975bdd4130e466cf7a302e41edd5c9f3f71ca`.
- Signed bootstrap SHA-256 `dc97300e36a8e4bddd09c4a035f2d1bf66857628bf7056f999f13d6fcbc34880`.
- Verified the pinned bootstrap signature, all four product proofs, versions,
  source, attempt, ARM64 archive binding, exact file inventory and all nine
  distinct assets. HD and FHD Root and No-root use generation 1 and protocol 3.
- RC1-06 remains blocked solely at the device compatibility stage. The C3's
  generation 2 installation cannot accept this generation 1 set. Use a matching
  test baseline. Any clean change of generation on the C3 needs an explicit
  decision covering removal, data loss and restoration. No TV changes during
  this investigation. The original totals and pending acceptance stand.

## RC1-06 C3 during the owner-attended window

Project OLED55C3RLA, firmware 43.21.71, SDK 11.2.0, Home Chooser
0.3.0, macOS ARM64, saved Root SSH and paired network remote.
Device scope includes the approved clean switch to generation 1,
signed RC1 update, dock and Home, retained rollback and return to the
original generation 2 Root. All times below are UTC on 2026-12-29.

- LG Home selected and confirmed from Media Player. Removed generation 2
  through Root Setup, verified software restart and completed cleanup.
  A fresh desktop install failed the Home settings check. The inactive
  Chooser had left an explicit null override with both profiles pointing
  to LG Home. An explicit LG selection preserved the other defaults and
  profiles. The CLI then required interactive reinstallation and another
  verified software restart for cleanup. The same removal continued to
  verified clean at 09:00:41. This was an assisted transition.
- Verified v1.38.1 installer, all 642 embedded files, Root 0.34.0 and
  Root Updater 0.6.20. Setup completed 09:02:33 and System Updater was
  enabled at 09:03:21. All three original cache entries passed inspection.
  The computer-installed baseline reported local v0.0.0 as expected.
- Starting at 09:04:23, the previously documented private System delivery
  harness supplied the signed offer and verified cache over SSH and woke
  the installed worker locally. The on-device verifier accepted the proof,
  with the same Engine 1.2.30. This does not test public feed discovery.
  The original update passed all three component terminals. Home was
  suspended during installation and resumed automatically. Receipt hashes,
  installed integrity and both caches verified. Profile settings and config
  matched. All three routes targeted Root. From Media Player, a single
  network HOME opened Root 0.34.1 and remained visible at 4.46 seconds.
- Classic, FHD, 36 tiles. Down arrows and network wheel moved focus through
  0, 5 and 10. Header opacity was 1 at offset -168 and 0 at -420. A trusted
  pointer event focused dock item 2 with the matching title visible from
  y=112 to 208 above the dock at 260. The header stayed hidden. Scrolling
  up restored offset zero and visible clock. The reported overlap did not
  recur. Physical wheel behavior was not inferred from network input.
- At 09:17 the installed service completed retained rollback. All three
  installer terminals, original package integrity and both caches passed.
  Home resumed automatically. All three routes targeted Root and network
  HOME from Media Player opened the stable Root popup. Settings and config
  matched the baseline with 36 tiles.
- The scrolling change affects title clearance and header visibility.
  Network navigation and pointer observations covered those risks. Home
  resumption was checked because package replacement temporarily disabled
  routing. Physical remote model unknown. Physical buttons, audio, emergency
  drills, standby and AC startup were outside the selected cases. No owner
  confirmation of those behaviors is claimed.
- Restoring the original edition required a software restart. Uptime reset
  and the temporary marker disappeared. At 09:20 the installer confirmed
  clean removal including private state, with no retained temporary files.
  Network HOME from Media Player opened LG Home. No-root Setup remained.
- Verified the original Root Setup 1.0.1 package on host and TV (SHA-256
  `92e386caced2b0450032f29ca443ce43d1339c091e67c9a981328b490efeef17`).
  Setup checks, installation and bootstrap completed. Home Chooser confirmed
  CYTV. At 09:25 Root 0.34.0, System Updater 1.2.13 and Engine 2.0.2
  were restored. Network HOME from Media Player opened the stable Root popup,
  tiles and profile loaded and all three routes matched. This clean install
  restores the edition and routing. Original personal settings were not
  verified across removal.

## Final reconciliation

[Original case list](#selected-verification), build 52472466508:2,
System QA run 52477716082. Six selected cases, five observed passes
(01, 02, 03, 05, 06), one reused result (04), zero selected failures,
zero blocked, zero deferred and zero independent untested cases. The earlier
signing and generation blockers were resolved for 06 by System signing
and an authorized matching baseline. The assisted baseline preparation
does not establish unattended desktop provisioning after Home Chooser
removal. No cross-generation update, public feed or publication tested.
