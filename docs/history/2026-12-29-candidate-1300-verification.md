# v1.38.3 RC1 verification

[Release PR](https://github.com/Razdva122/clean-your-tv-lg-webos/pull/1300).
Coordination began by the merge of #1296 at 2026-12-29 11:23:13 UTC.
Exact earlier handoff time unknown. The maintainer requested immediate
integration before PR CI completed. Source before metadata was 290d24db.

## Selected checks

- RC1-01. Full candidate workflow, all platform artifacts and validation on
  the frozen source. Pending.
- RC1-02. Audit installer versions, unchanged managed Helper and Engine
  against the published baseline. The signed v1.38.2 Engine 1.2.30 matched
  the candidate installer Engine with SHA-256
  3b0931d0992894a4fcc8b54f353549fb7d045556b7978b2dbbe30b1c6c58696f.
  Platform artifact inspection remains pending.
- RC1-03. Compare separate private Homebrew builds to the tested IPKs
  [in #1296](https://github.com/Razdva122/clean-your-tv-lg-webos/pull/1296).
  Reuse matching focused evidence only. No public promotion, catalog change
  or release acceptance. Initial Helper status required refresh. A fresh
  installation requires new pairing. No settings transfer.
- RC1-04. Verify README metadata, notes and release boundaries. Existing
  published setup and recovery instructions still apply to the public
  products. No public control or prerequisite changes.

No physical tests are requested for unchanged managed packages. Review
changed bytes before deciding whether additional device evidence is needed.

## RC2 full Homebrew packaging

RC1 run [52510454794](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/52510454794)
started at 11:25:41 UTC and cannot supply the requested catalogs. The
maintainer added both catalogs to the full build. #1301 changes the workflow,
packaging and required job list. A replacement full run is necessary.
Reuse RC1-01 through RC1-04 on RC2. The signed managed Engine and Helper
inputs remain unchanged. No publication or installation approval is implied.

RC1-03 now requires the homebrew-catalogs artifact from the full run.
Verify get/apps.json and ipk/apps.json, their icons and manifests, four IPKs,
the source and SHA256SUMS. Local readback passed. Local Home and Helper
matched the C3 hashes. Root Setup 1.0.5 embeds the new release baseline.
No-root Setup 1.0.7 opens the short component URL. The Chrome launch request
and offline authorization tests passed. Previous device evidence does not
cover the two changed installer packages. Public downloads remain unchanged.

## Unified publication for RC3

RC2 run [52511721767](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/52511721767)
started at 11:33:32 UTC on 2648b815. The required catalog job passed.
All 15 checksums matched local output including the RC2 provenance file.
The maintainer requested a single public release including both catalogs.
RC2 assembly omits those assets. Changing the publication workflow and
adding a matching Mac reference requires a new full candidate.

RC1-03 now includes approved promotion. Razdva122 tested the full installation
and operation of both RC2 installers on the project C3 and reported success.
Root Setup 1.0.5 and No-root Setup 1.0.7 were identified in the review request.
The C3 previously reported OLED55C3RLA, firmware 43.21.71, SDK 11.2.0.
Exact firmware, remote, transport and individual buttons were not recorded
for the human run. This does not confirm the live URLs. Home 1.29.3 and
Helper 0.11.28 match the earlier #1296 device tests. See the
[reviewed hashes](../../homebrew/catalog-release.json). AI assistance was
used during implementation, testing and submission preparation.

Retain the limited clean-install scope. No claim for an unrooted Developer
Mode TV, another Home manager, physical emergency keys, cold boot, standby,
update or rollback. Existing computer installations require computer recovery.
Retain the webOS minimums pending #1302. RC3 must match every reviewed byte
except build.json and its checksum, which must identify the new build.
Check both public endpoints after protected publication before submission.

GitHub could not allocate the macOS ARM64 and HEIC runners on RC2.
Both jobs were cancelled at 11:53 UTC due to hosted capacity. Dependent
validation failed. RC2 cannot be used for publication. Retain both jobs.
Local preflight passed 62 Python checks and the Node release feed suite.
Compared the reviewed Linux installer with an independent Mac single-tile
payload and shared files from the actual RC2 Intel Mac executable. The
first run refused the macOS temporary directory alias. Using the canonical
temporary directory passed with the original file checks. All four public
packages matched the approval and checksums. RC3 still requires its own
ARM64 reference, successful CI and published URL verification.
