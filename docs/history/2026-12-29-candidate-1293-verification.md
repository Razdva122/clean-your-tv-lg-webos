# v1.38.2 RC1 verification

Handoff 2026-12-29 07:18:39 UTC. [Candidate PR](https://github.com/Razdva122/clean-your-tv-lg-webos/pull/1293).
Shipping and device acceptance are pending. The trusted build and the device decision are recorded separately.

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
| RC1-06 | C3 Root dock scroll and network Home on the selected authenticated build | Blocked by signing refusal and incompatible product generations |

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

## Build exit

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
