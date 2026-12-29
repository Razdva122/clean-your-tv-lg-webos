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

## RC3 artifact audit

[Run 52515734654](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/52515734654)
on 3d1e36d55f8b8b0a206e567967a6a223e093b57f started 11:58:54 UTC.
RC2 stopped at 11:59:22 UTC after its two Mac capacity failures.
The [RC3 catalog artifact](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/52515734654/artifacts/18143265490)
completed 12:03:03 UTC. Readback by 12:08:28 verified the new source,
all checksums and the 14 accepted files against the RC2 approval.

At 12:16 UTC the RC3 ARM64 installer passed 642 embedded file checks.
The installer Engine matched the authenticated v1.38.2 baseline above.
Managed Helper 0.11.23 matched the [v1.38.2 evidence](2026-12-29-candidate-1293-verification.md)
with SHA-256 560e380cadb9da077457c9b671920550423227d50a996d0ce142bb4ffcd4bf96.
Assembly using the independent ARM64 single-tile payload, the ordinary
ARM64 executable and the Linux installer from this run passed for all four
approved IPKs. The reviewed packages and affected preconditions are unchanged.
No repeated TV installation. Public URL validation remains a post-release step.

## RC3 exit reconciliation at 12:49 UTC

RC1-01 blocked. All selected platform builds and independent jobs except
macOS HEIC passed. GitHub cancelled the HEIC job for hosted ARM64 capacity
on [attempt 1](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/52515734654/job/162473227788),
[attempt 2](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/52515734654/job/162482948096)
and [attempt 3](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/52515734654/job/162491993887).
Retries at 12:17:58 and 12:33:53 UTC targeted only that job and its dependents.
No HEIC steps started on those Macs. The dependent validation gates failed.
RC1-02 and RC1-04 passed. RC1-03 passed for the reviewed packaging scope
including reused matching C3 evidence. Four selected, two observed passes,
one with reused evidence, one blocked, no independent untested cases or
new deferrals. Pin and release acceptance remain blocked. Public assets,
site validation and upstream submissions depend on verified publication.

## RC3 final acceptance on attempt 4

The [HEIC-only retry](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/52515734654/job/162501934411)
was requested at 12:51:28 UTC. macOS ran the HEIC check from 12:56:34 to
12:57:19. Both dependent gates and full-release passed by 12:57:43 UTC.
The trusted run 52515734654:4 retained the original platform and catalog
artifacts from 3d1e36d5. No package or TV precondition changed. The previous
audit therefore applies without repeating installations. Final reconciliation
against the four cases above: RC1-01, RC1-02 and RC1-04 passed directly,
RC1-03 passed with matching C3 evidence and verified catalog hashes.
No failures, blocked cases, new deferrals or independent untested cases.
The clean-install limitations above remain. Public checks follow publication.
