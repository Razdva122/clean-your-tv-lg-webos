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
