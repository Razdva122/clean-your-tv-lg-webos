# Release integration flow

Features, fixes and maintenance integrate in `release/next`. Only a finalized
release PR from that branch may merge into `main`. This repository calls its
primary branch `main`, not `master`. The preparation branch has no version in
its name: choose the version when the candidate's scope is known.

## Collect changes without choosing a version

For releases with the self-updating System Updater, preserve the stable bootstrap
catalog and verify the [engine publication contract](development/SYSTEM-SELF-UPDATE.md#build-and-publication).
An engine-capable release cannot omit its engine assets. At freeze, include
affected Root and No-root/root upgrade, own-package recovery and unchanged-client
cases in the canonical verification ledger; unit tests do not replace final
artifact/device acceptance.

1. Create `release/next` from `main`, or fast-forward the existing branch to
   `main` after the previous release. Use merge commits for all PRs. Squash and
   rebase merging are disabled to preserve ancestry across release cycles.
2. Start the new cycle with `release-plan.json` containing `version: null`, empty
   `changes`/`excluded` lists and empty `acceptance`. Keep the last shipped
   `release-versions.json` value until freeze; it is not the next version.
3. Target implementation PRs at `release/next`. Record linked issues using
   GitHub's closing references or a plain `Related issues: #123, #456` line.
   Links and inventory numbers refer to this repository. Do not close a partially
   delivered issue merely because its PR merged.
4. Open a draft `release/next` → `main` PR using the release template. Its policy
   check remains unsuccessful until the version, scope and acceptance are final.
5. After merging implementation PRs, collect the inventory on `release/next`:

   ```sh
   git fetch origin main
   python3 scripts/release-flow.py collect
   ```

   This updates the plan with PR titles and linked issues without selecting a
   version. Review the summaries, add any extra related issues, and commit it.
   The collector includes only merged implementation PRs present in the commit
   range since `origin/main`; previous releases are not repeated.

An issue describes work; its implementation enters through a PR. Metadata-only
commits such as preparing the plan and selecting versions may be made directly
on the preparation branch. Product changes should enter through reviewed PRs.

## Maintain the release candidate PR description

Every `release/next` → `main` release candidate must maintain a current release
record in its PR description, starting when the draft is opened. Use the
[release PR template](../.github/PULL_REQUEST_TEMPLATE/release.md). The **Maintain next release candidate** workflow refreshes a marked generated
block from the committed plan, versions and selected build. It reads the latest PR
body before replacing that block. Use `python3 scripts/release-flow.py sync-record`
from the current `release/next` checkout to refresh the existing PR explicitly.
Collect the inventory first; proposed bumps, packaging reasons, observations and
documentation review remain human-maintained.

The maintainer integrating an implementation PR must collect and commit the release
inventory; the candidate workflow refreshes its generated PR block. Update the
human decisions and observations when they change as part of that integration. Refresh
the description after scope changes, exclusions or reversions, version decisions,
new validation results and candidate freeze. Do not leave this until publication.

The description must contain:

- **Scope:** every included implementation PR and related issue, its resulting
  behavior, and any exclusions or partial delivery. Keep it consistent with
  `release-plan.json`.
- **Version table:** the overall release and every component (Home, Home Helper,
  cytv installer, Android installer, Root edition and independent updater). Show
  the last published version, the version currently committed in the candidate,
  the proposed/final target, the reason for changing or retaining it, and whether
  the bump is proposed or committed. Include Android `versionCode`. Before a
  target is selected, write `TBD`; never present a proposal as an applied bump.
- **Packaging impact:** identify packages/installers that need rebuilding and
  any pinned baseline that prevents source changes from shipping. In particular,
  Helper source fixes do not reach users while builders reuse the published
  package at the unchanged Helper version. Record the required version bump,
  manifest synchronization, new source-package validation and rollback checks.
- **Validation:** actual test/build results with links or reproducible commands
  and the checked commit or PR revision. Distinguish checks on an earlier PR
  from checks on the combined or frozen candidate; record pending and failed
  checks. A version bump or package rebuild needs validation of the new artifacts.
- **Timing:** a chronological log for each candidate and the total elapsed time
  from the task handoff. Follow [the timing instructions](#record-release-candidate-timings).
- **Acceptance and release gates:** physical-TV model/firmware and tested paths,
  known limitations, untested behavior, rollback evidence and remaining work.
  Keep the checklist current; automated checks are not hardware acceptance.

At freeze, change the PR title to the release version alone (`vX.Y.Z`). Replace
tentative version targets with the final values, verify them against release metadata
and component manifests, link the release notes, and record validation of the exact
frozen candidate. Until then, state that the PR is an unfrozen draft and identify
tentative component bumps.

Keep one human-maintained summary at the top of the PR with the currently selected
build run, attempt and acceptance state, including remaining gates. Link the
verification ledger and put superseded observations in its dated entries. At release
handoff and before merge, compare the summary with the generated block and resolve
any discrepancy. In [PR #729](https://github.com/Razdva122/clean-your-tv-lg-webos/pull/729),
the title still named RC2 and the introduction named RC3 when the selected build
and acceptance record referred to RC6.

### Record release candidate timings

The release coordinator starts the log when the release task is handed to the
agent, including any time before work starts. Record the handoff timestamp in the
working notes if the draft PR does not exist yet, then copy the timeline to the
PR's **Release timings** section. If the draft was opened without the template,
copy that section from the template. Keep it outside the generated block and
update it as stages start and finish. Use one time zone with an explicit UTC offset.

Record the start, end, elapsed time and outcome for each build (including
packaging), test pass, bug fix and wait for the user. For user waits, record what
was needed, when the request was sent and when the response or requested action
arrived. Leave ongoing entries open. Log each rebuild and retest as a new row,
including failed and cancelled attempts. Link the relevant CI run, test evidence
or fix when available.

When the selected cases need the project C3 or another project TV, plan the
device window when dispatching CI. Use recent comparable build and audit times
to estimate when the candidate will be ready. Record the expected window and
case IDs in the timing log. Confirm availability with the owner only if the
existing arrangement leaves it unclear. Group physical actions that require
the owner and run authorized network-remote checks yourself. If matching
evidence covers every device case, record its reference and skip the window.

Record the actual time the selected artifact became available, the time its
audit finished, when the device became available and when device checks began.
The audit and the wait for the TV can overlap. Attribute an owner wait only
when a request and its response establish the interval. A planned window is an
estimate. Start final device checks once the build is pinned, its artifact
verified and the authorized device window open.

Keep earlier candidates in the PR. When a new candidate supersedes one, identify
each by its RC number or commit and record when the earlier one ended. Preserve
the original handoff timestamp across candidates for the same release task.
For each candidate, record its outcome and the total wall-clock time from
handoff to acceptance, supersession or withdrawal. For the candidate that
ships, also record the verified publication timestamp and total time from
handoff to publication. Report time waiting for the user separately. Calculate
wall-clock totals from the timestamps and count overlapping wait intervals once.
Mark unknown timestamps as unknown.

## Update documentation for every candidate

The maintainer preparing each candidate owns a documentation pass against its
actual release inventory. Start it while collecting changes, refresh affected
instructions when an implementation PR merges, and finish it before marking the
release PR ready. Release notes alone do not replace updated usage instructions.

- Review README, installation/update/removal guides, troubleshooting, supported
  devices and prerequisites, and affected component documentation. Update commands,
  download links, versions, screenshots and recovery/rollback instructions where
  behavior changed. Remove obsolete instructions.
- Review translated guides for the same changes. Keep `docs/i18n/` limited to
  practical installation, prerequisites, controls and recovery in each named language;
  omit project release/component versions, release news, candidate banners, developer
  details and QA/issue status. Preserve required OS/runtime prerequisites and old
  anchors. Update affected translations and record remaining gaps in the release PR.
- Before publication, inventory temporary `unpublished`, `unreleased`, `next candidate`
  and equivalent translated notices in current guides and component documentation.
  After verified publication, reconcile those notices in `main` and `release/next`,
  including documentation-only corrections made directly to `main`. README version
  checks cover only marked metadata blocks and do not complete this prose review.
  Retain actual unpromoted features, experimental/hardware limits, historical records
  and old anchor aliases; publication alone is not physical-device acceptance.
- Check documented commands and links against the candidate's actual CLI and
  artifacts. Distinguish candidate-only instructions from the published stable
  release, and retain honest hardware-tested and untested limitations.
- Add a **Documentation** section to the release PR listing the reviewed/updated
  files, verification performed and remaining work. If a guide needs no change,
  record why. Resolve stale instructions before marking the PR ready; document
  deliberate remaining limitations rather than checking an unfinished item.

Keep current user guides task-first and reachable from [the documentation index](README.md).
Keep README short; place commands/build internals in [developer references](development/README.md)
and dated evidence in [history](history/README.md). Update a current instruction
in place instead of appending another release story. Avoid copying the complete
component version table into every guide. Preserve old links/anchors when moving
material. Feedback from another user's installation requires explicit consent
before an agent publishes it. Authorized maintainer QA on maintainer/project-owned
test devices does not require per-report confirmation; privacy and task-scope
limits still apply. See [feedback](FEEDBACK.md).

The root README's `release:downloads` and [component guide](COMPONENTS.md)'s
`release:components` sections must match
`release-versions.json`, including the release tag/notes links and Android
versionCode. Update these visible sections when selecting versions at freeze;
do not remove or duplicate their HTML boundary comments. Historical evidence
outside those sections keeps its original versions.

Until the protected validator on `origin/main` reads `docs/COMPONENTS.md`,
keep the collapsed component table in the root README identical to the guide.
Once `origin/main:scripts/release-flow.py` defines `COMPONENTS_DOC`, remove
the entire component `<details>` block from the root README on `release/next`.
Keep the guide and the README link. Verify with the following test and
`python3 -I scripts/check-candidate-readme.py "$(git rev-parse HEAD)"` after committing.

```sh
python3 -m unittest discover -s tests/setup -p test_readme_release.py
```

Required setup checks validate the actual README on Linux. README-only changes
select these checks. Before starting platform builds, the full candidate workflow
also runs the validator from the fetched `origin/main` against the frozen
candidate's release documents and `release-versions.json`. The protected Release policy
validates those files again when checking the release PR.
This detects metadata drift, not whether all explanatory prose is accurate:
keep the manual documentation pass.

Repeat the affected parts of this pass after scope changes, reversions or version
changes. Unchanged guides retain their recorded review; do not redo a complete
documentation pass merely to append acceptance evidence. The release
template and [release checklist](RELEASE_CHECKLIST.md) make it a maintainer gate;
CI does not establish that documentation matches product behavior.

## Freeze and validate the candidate

One coordinator owns the frozen inventory, selected build and acceptance record.
Select versions and write candidate notes before physical acceptance. Finish
product changes before freeze; queue unrelated changes for the following cycle.

### Complete planned cases before batch fixes

For subsequent release QA sessions, complete one planned case pass and failure
inventory before changing product code for its findings or merging that fix batch.
This order preserves focused development checks and the requirement to build a
versioned candidate before artifact-bound physical acceptance. It applies
prospectively and does not reopen fixes or recovery explicitly authorized before
this rule was introduced.

1. List the planned cases, artifact versions/hashes and device/state preconditions.
   Give every case an observed pass/fail result or an explicit blocked/untested
   reason. Valid existing evidence counts when exact artifacts and preconditions
   match; do not repeat unchanged manual QA or make speculative TV changes merely
   to fill the record.
2. An early failure does not end the pass or trigger an immediate product patch.
   Continue the remaining safe, independent cases and read-only preflights. Mark
   cases that depend on the blocker as blocked; do not interrupt unresolved
   recovery to force them. A complete inventory with blocked/untested cases is
   not a full pass or completed acceptance.
3. Consolidate the findings, then implement and review one coherent fix batch.
   Verify affected cases and newly reachable cases before merging the finished
   batch; one corrected case does not justify merging an unfinished batch.
4. Finish the consolidated product/build inputs, review and freeze, then dispatch
   one full candidate under the checks below. Do not rebuild the full RC or
   platform matrix for each finding. After changes, rerun affected scenarios and
   retain valid unchanged evidence. If a genuine new blocker appears, finish
   the remaining independent planned cases and update the failure inventory
   before the next fix batch and replacement candidate.

Before ending the pass, releasing the device, starting product fixes or merging
the fix batch, apply the [required QA exit check](../AGENTS.md#required-qa-exit-check)
against the original selected plan. Record the reconciliation in this release's
canonical ledger. An independent untested case keeps the pass open; an unrelated
release blocker, harness mistake or planned replacement candidate does not defer
it. Check state-dependent unfinished cases before a planned rollback removes the
artifact they need. Necessary recovery takes precedence and must be recorded as
an interruption, not successful case completion. Scope reduction or independent
case deferral needs the maintainer's explicit decision. A complete inventory of
genuinely blocked cases permits the fix batch, but does not establish acceptance.

### Verification ledger and repeat rules

Maintain one current verification ledger for the release, shared across focused
branches, integration, agents and the final candidate. Reuse the existing release
acceptance record and linked dated observations; do not create parallel tracking
systems or introduce a new tool for this ledger. For each planned check, record
its scope, relevant source/test inputs or artifact hashes, environment/device/state
preconditions, result and evidence link, and any remaining gap. Link private
evidence through a redacted summary rather than publishing private diagnostics.

Before starting a test, build, signing run, installation or rollback:

1. Consult the ledger. State the missing evidence or exact changed input and the
   release decision this operation will resolve. If neither exists, skip it.
2. Reuse valid matching results. A different branch, merge commit, PR, agent,
   candidate label or documentation location alone does not invalidate them.
   Use authenticated matching test-unit receipts and release-input equivalence
   where required; do not treat arbitrary old logs as trusted candidate evidence.
3. After a code or fixture correction, run the affected checks and dependencies.
   Broaden scope only for a concrete shared dependency, unexplained failure or
   changed precondition. Do not restart a successful full suite to reproduce a
   result for a new record.
4. Finish all known fixes, reviews and pre-dispatch inputs before one full RC.
   A replacement requires an actual changed release input or unresolved failed
   build gate; batch the required changes before dispatching it.
5. Group necessary device cases into one bounded pass. Repeat installation or
   rollback only when the required artifact or relevant device/state preconditions
   changed, or a specific scenario remains unverified. Record that reason before
   the operation. Preliminary evidence may guide the work but cannot stand in for
   required final-package acceptance; run only its remaining applicable cases.
6. Classify infrastructure failures separately from product failures. Retry a
   failed policy check, network request or runner job at the narrowest supported
   scope. Do not rebuild, re-sign or reinstall already successful artifacts merely
   because an unrelated gate was unavailable. Preserve all required trust checks.

When reporting progress, name the completed scope and the concrete remaining
gaps. Do not reopen completed cases or expand release scope merely to keep testing.

### Reopen reachable cases before a full RC

For releases using this gate, keep the single verification ledger in
`docs/history/qa-<version>.md` using the version in `release-plan.json`.
Record the original plan before the first case pass. Keep the dated evidence
in that file. Include one fenced `cytv-qa` block for the current preliminary
inventory.

For the next selected Desktop Root mains restart on the project C3 (R05),
include [the #1227 pre-input capture](development/TV-DEVELOPMENT.md#capture-the-first-root-input-wait-on-the-c3)
in the original plan. Arm before the same AC cycle. Record the observation
or its specific blocker separately from the first Back and Home results.
Keep the original RU-04 failure visible. No extra power cycle is required.

The following abbreviated example illustrates a blocked case and
cannot serve as release evidence.

```cytv-qa
{
  "source": "<full reviewed source SHA>",
  "plan": {
    "R02": ["Install Desktop Root on a vacant slot", ["@slot"]],
    "R03": ["Wake, first Home and Back", ["R02"]],
    "R05": ["Arm #1227, capture Guardian after mains restart before input, then first Back", ["R02", "@ac"]],
    "H03": ["Standalone Setup admission", []]
  },
  "results": {
    "@slot": ["available", "See verified removal in the ledger"],
    "@ac": ["unavailable", "No access to mains control this session"],
    "R02": ["passed", "See preliminary Desktop install readback"],
    "R03": ["blocked", "Earlier Desktop install failed"],
    "R05": ["blocked", "Requires mains control"],
    "H03": ["untested", "Independent Setup case"]
  }
}
```

Use stable IDs and list only actual prerequisites. Include device-specific
cases. The first committed definition of each case remains binding. Add a
new ID for new scope. An external prerequisite starts with `@` and needs an
explicit `available` or `unavailable` observation. Update those observations
when access changes. Use a package-specific prerequisite for a final-only
case where no preliminary build can supply the observation. Keep preliminary
coverage separate from final artifact acceptance.

Run `python scripts/check-rc-qa.py` from the committed checkout after changing
the inventory, before integrating a fix batch, and before dispatch. The
`source` is the full commit reviewed for this inventory. The later ledger commit
may differ only by allowed metadata. Reconcile changed product inputs before
updating that reference. The check reads committed history and never operates
the TV. It also exercises the packaged Root Back action against simulated
launch and relaunch frames using the production presentation service.

The report lists unresolved IDs in `required`. In the example R03 reopens
automatically and H03 remains due. R05 stays blocked until AC is available.
A missing result, independent `untested`, `failed` or obsolete `blocked` result
stops the matrix. Enter `passed` or `reused` with a reference to the observation
and matching inputs. For `blocked`, give the failed prerequisite and why it
prevents this check. Use `deferred` only with a reason and a third field citing
the explicit maintainer decision. The coordinator must verify evidence and
approval references. The gate cannot establish that an external dependency has
changed without updated observations, authenticate decisions or certify release QA.

### Mandatory pre-dispatch check for the release coordinator

Before **every full RC dispatch**, run `bash scripts/check-pair-workspace.sh`
from the committed candidate on Linux or macOS with the project virtualenv,
Node.js and OpenSSL available. Record the SHA and outcome. Stop on failure.
The full candidate workflow repeats this gate in `scope` before platform jobs.

The script checks the sibling signing workspace, replays seven synthetic
[No-root input sequences](development/TV-DEVELOPMENT.md#select-and-run-no-root-checks)
through the relay and controller, checks host setup recovery,
then applies the product identity bindings in a disposable checkout. A single
offline scenario carries the installation journals through Root installation,
interrupted removal and retry, standalone Home/Helper admission with the
retained clean record, interrupted supervisor reservation and retry, a signed
fixture update, offline rollback, Home resume, removal and Root reinstall.
It checks settings, profile and Engine retention. Package installation, device
readback and routing are simulated. Ephemeral test signatures and synthetic
state do not replace signed candidate verification or device acceptance.

Before starting a full candidate, complete and commit every input consumed by
assembly, signing and publication. A green application test run alone is not this
check. The coordinator must verify all of the following against actual packages:

1. Versions, component manifests, README metadata, release inventory and notes
   agree. Identify the previous published release and authenticate its baselines.
2. If Helper changes, finish the published-Home/new-Helper compatibility probe
   **before** the full dispatch. Commit `native/helper-rollback-compatibility.json`
   with the actual previous Home/Helper hashes, exact candidate canonical archive
   hash and truthful device evidence. Run `verify_helper_transition` from
   `scripts/prepare-release.py` against those real packages and that approval.
   Preliminary package preparation and focused tests are sufficient to obtain
   this evidence; do not start a full installer matrix merely to discover this gate.
   For the first independent click.cytv release, the maintainer selected
   a separate same-ID baseline. Before dispatch, verify Home 1.29.5 with
   Helper 0.11.31 on C3, Start, network Home, Stop and LG routing.
   Use `homebrew.transition.compatibility.verify_baseline` against both
   original IPKs and the candidate Helper. Pin the observed hashes and
   evidence in `native/clean-pair-compatibility.json`. Never use the
   historical approval for this pair. Before final acceptance require
   signed update and rollback of the entire pair on the selected build.
   Record the run and attempt, package hashes, layout, preferences, routing
   and pairing for both legs in `release-plan.json` under
   `clean_pair_acceptance`. The legacy path retains its existing check.
3. Build the actual System Updater Engine archive from the candidate installer
   payload. Compare its version and digest with the last published engine using
   `verify_engine_transition` from `scripts/prepare-release.py`. Shared support
   code counts as engine content. A changed archive requires a higher engine
   version before freeze, including when the System Updater app version stays
   the same. Run `python scripts/check-engine-transition.py` from the candidate
   checkout with authenticated `gh` and Node.js. It builds the installer Engine
   bundle, verifies the latest stable release's signed bootstrap catalog and
   published archive, and checks the transition. The full candidate workflow
   runs this check in `scope` before starting validation and package jobs.
4. Complete the [Homebrew catalog check](#homebrew-installer-candidate-and-promotion-gate)
   before full dispatch. Audit any other selected signing or promotion approval.
   Confirm that required evidence exists and document any explicitly deferred
   product limitations.
5. Confirm the intended frozen commit is clean and contains all required inputs.
   Check the candidate README against the `validate_readme` implementation on
   the current `main` as well as against the candidate’s own setup test. The
   protected Release policy runs the validator from `main`.
   Keep untracked private QA data out of Git. Record the preflight results in the
   release PR, then dispatch one full candidate from that commit.

Do not leave a required compatibility or approval record for after the successful
full run. On 1.8.2, a late Helper compatibility record changed a guarded input and
forced a second full matrix despite unchanged application code. This is a release
coordination failure to prevent, not a normal validation step.

Before any later full dispatch, compare the proposed source with the selected
build using the existing `scripts/release-inputs.py` equivalence rules. Reuse the
verified pin for accepted evidence-only changes, including documentation under
`docs/` and the release plan. Do not rerun the full matrix merely for status text,
release instructions, issue links or another copy of an unchanged result. If a
late change is classified as an input, name the exact file and the gate requiring
a rebuild; do not bypass it, fabricate evidence or silently weaken equivalence.
Finish all such changes together before starting the replacement candidate.

Then explicitly start the full candidate:

```sh
python scripts/check-rc-qa.py && gh workflow run cytv.yml --ref release/next -f full_candidate=true
```

This runs the complete shared suite on Linux, native macOS checks on both desktop builders, the browser matrix, ARM Python checks,
Android and all four desktop builds. Browser validation runs alongside runtime
tests. Ordinary pushes do not start installer builds or cancel this run. The
release PR stays draft until actual acceptance is recorded. A new product input
requires a new full candidate; evidence-only edits can retain the verified pin.
Ordinary PRs and `test_build=true` avoid macOS allocation. The required
`tests (macos-latest)` summary runs on Linux. It reports selected checks and
does not certify native Mac behavior. A draft builds Linux, Windows and Android
and cannot satisfy the full-release validation marker. The full RC requires
both native desktop jobs and the macOS WebKit/HEIC check.

After the worker workflow reaches `main`, [ARM64 queue failover](development/CI-CHECKS.md#arm64-queue-failover)
moves an unassigned seven-minute `macos-15` wait to `macos-26` without
restarting other platforms. Keep the full `cytv.yml` run as the sole
candidate for pinning, signing and acceptance. Record the selected image,
child run and queue delay from the receipt and Actions timestamps.

For preliminary device feedback before integration, the same explicit dispatch
can build a named branch in this repository other than `main`. Select that branch
and enable `test_build`; pushes to feature branches, tags, PR refs and dispatches
without this option do not produce installers. The branch still needs prepared
version metadata and matching release notes. Each selected platform retains its
payload, compatibility, packaging and signature checks alongside affected validation.
These are draft test artifacts tied to the dispatched source commit, never a
release candidate or release acceptance. Stable signing/publication and trusted release
policy still require their existing `release/next`/`main` provenance; branch test
builds cannot satisfy those gates or replace the final candidate build.

For the shortest Root feedback cycle, use the direct `tv-candidate.yml` workflow
or the [TV development command](development/TV-DEVELOPMENT.md). It compiles only
the coherent Root application, updater and infrastructure packages, without
desktop bundling or Android. The admitted build job first runs affected UI checks
or the TV runtime suite; behavioral and unknown/shared changes retain controls,
watchdog, emergency and recovery regressions before any signed device delivery.
The protected signer verifies the exact source,
workflow run/attempt, artifact digest, package inventory and pinned public key.
`direct_tv_qa=true` selects this input in **Sign and publish release** with
`publish=false` and `preliminary_root_qa=true`. This produces unpublished signed
QA artifacts; it cannot satisfy final build or hardware acceptance gates.

Existing Root installations require signed coherent System packages rather than
reinstallation. For the older desktop-artifact path, explicitly select both
`test_build=true` and `draft_arm64=true` on the draft branch to produce the
required ARM64 installer. Only use this option when that artifact is needed.
A maintainer may then explicitly dispatch
**Sign and publish release** from protected `release/next` with `publish=false`,
`preliminary_root_qa=true`, the draft `candidate_build_run`, exact
`candidate_source_sha` and `candidate_branch`. The macOS ARM64 package job and
its digest-bound artifact must already have completed successfully; no known
failed/cancelled job is admitted. Other validation may still be running. Keep
that candidate branch at the selected SHA until signing/recheck finishes; a
missing/moved branch or same-name tag is rejected.

The preliminary path uses protected signing tools to inspect package data, never
executes candidate-source code, and preserves the existing signing environment
and release key. Provenance and signed notes explicitly identify preliminary QA.
This produces Root-only unpublished test artifacts; it is not final acceptance,
No-root approval or stable publication. Record actual package hashes, results and
outstanding tests. A later failed check invalidates readiness; diagnose and build
again. Final release gates still require the complete successful trusted build
and affected acceptance. Use ordinary supported rollback/update when changing
candidate artifacts; never force equal-version updates or edit device receipts.

Once the complete candidate run succeeds, pin it before testing:

```sh
python3 scripts/release-flow.py pin-build --run-id RUN_ID
```

The command verifies trusted origin, successful jobs and equivalent inputs. It
writes `build: {run_id, attempt, source}` in `release-plan.json`. Selecting a
different run or attempt clears the previous `acceptance` and `acceptance_build`.
Commit the pin and later acceptance evidence normally; they do not rebuild the
installers. Record `acceptance_build` as `"RUN_ID:ATTEMPT"` alongside the acceptance
text. The gate rejects evidence bound to another run/attempt, and a rerun after
acceptance invalidates the pin even if its source SHA is unchanged.

Policy and publication both require the build source to be an ancestor of the
candidate with every non-documentation Git blob/type/mode unchanged. The only
exempt regular files are `release-plan.json`, top-level `README.md` and Markdown
under `docs/`. Executable/symlink documents, packaged notices, embedded Android
guides, versions, dependencies, tests, workflows and unknown inputs require a
new build. Do not broaden this allowlist without inspecting actual package inputs.
Final bundles use current release documentation; embedded installer bytes remain
those tested. The final main merge must match its second parent's entire tree.

A stale pin cannot authorize new code. Remove it when changing product/build
inputs, build the new candidate, pin that successful run and record its affected
acceptance. Never change a published version's contents. Keep downloaded test
artifacts and their hashes: expired/deleted artifacts require a new build and
new evidence for the affected bytes.

Choose the final version based on the actual scope. Set it in `release-plan.json`
and `release-versions.json`, update changed component manifests/versions, and
write `docs/RELEASE-X.Y.Z.md`. Component versions are independent of the overall
release version. A final plan looks like:

```json
{
  "schema": 1,
  "version": "1.2.0",
  "changes": [
    {"pr": 123, "issues": [45, 67], "summary": "Fix focus after returning Home"}
  ],
  "excluded": [
    {"pr": 124, "reason": "Reverted in full before candidate freeze"}
  ],
  "build": {"run_id": 123456, "attempt": 1, "source": "0123456789abcdef0123456789abcdef01234567"},
  "acceptance_build": "123456:1",
  "acceptance": "TV model and firmware; artifact hashes; tested paths; untested paths; rollback evidence/link"
}
```

The required **Release policy** status is produced by the trusted workflow on
`main`. PR changes trigger an unprivileged signal workflow. The policy runs on
`workflow_run` and resolves the current PR through the GitHub API using the
signal's source repository, branch and head SHA. Feature PRs receive a separate
**Integration policy** status so it cannot satisfy the release gate on another
PR with the same SHA. The policy reads candidate commits as data and executes
only the validator from `main`. For an existing PR, manually run **Release PR
policy** from `main` with its `pr_number`. This refreshes the status without
rebuilding artifacts.
It rejects:

- A PR to `main` from any branch other than this repository's `release/next`.
- An unset, invalid, unchanged or regressing release version; mismatched metadata;
  missing release notes or empty hardware acceptance evidence.
- Missing, duplicate or unexpected implementation PRs in the release inventory.
  Every merged PR must be included or explicitly excluded with a reason. Partial
  delivery belongs in `changes` with an accurate summary; exclude only changes
  that will not ship.
- Omitted issues linked to included PRs. The gate checks closing references and
  `Related issues:` lines and verifies that listed issues are actual issues.
- An unsuccessful/incomplete trusted candidate build or full-suite result.
  Android, four desktop jobs, Linux/macOS tests, browser validation, the full-release
  marker and ARM Python checks must succeed.
  A selected build may come from a trusted push or explicit dispatch on
  `release/next`. Unpinned candidates retain exact-head validation.

The policy returns pending while a build is unavailable/running, releasing its
runner immediately. The candidate completion event refreshes it automatically,
including failed-job reruns. API/check failures leave the gate blocked. Policy
always executes trusted `main` code and reads candidate objects only as data.

`main` additionally requires up-to-date Linux/macOS tests, a PR and resolved
conversations. Administrators follow the same rules. Force pushes and branch
removal are disabled. No second maintainer approval is mandatory, allowing solo
maintenance; review the release diff before merging and keep repository write
access limited to trusted maintainers.

Apply the [release checklist](RELEASE_CHECKLIST.md) and Root Edition hardware
gates. CI cannot certify physical TV behavior: record actual acceptance and
untested paths honestly. A product/build-input change invalidates the selected build and its affected
acceptance. Documentation/evidence-only commits preserve a verified pin. Mark the PR ready only after all
checks and acceptance are complete.

## External guide edits and build reuse

The audited external Android/Root guides listed in `scripts/release-inputs.py`
are metadata, like `README.md` and regular Markdown under `docs/`. They are not
consumed by desktop/Android payload or TV package builders. The final Root source
archive is assembled from the publication commit, so updated guides and checksums
are still delivered without rebuilding unchanged installers.

This exemption applies only to regular non-executable Git blobs. Executable or
symlink documents, arbitrary neighboring Markdown, embedded UI guides, licenses
and notices remain build inputs. In particular,
`android/app/src/main/assets/ui/guide/README.md` is embedded; it is not the external
`android/README.md`. Audit packaging before extending the explicit allowlist.

The full candidate workflow runs release-input boundary and README metadata
checks in its `scope` job before dispatching expensive platform builds. Changing
the verifier or workflow itself still requires a new complete build; the trusted
policy on `main` cannot be bypassed by editing candidate-side verification code.
Documentation may reuse a successful pinned build only when that trusted verifier
confirms equivalent inputs. Artifact hashes and device preconditions still govern
physical evidence reuse.

The same `scope` job runs `python scripts/check-candidate-guardian.py` against
the integrated candidate. When the native keyfilter, its headers, the shutdown
fixture or the preflight changes since the branch point with `origin/main`, it
replays remote loss before broker expiry with and without confirmed shutdown.
Run that command from the checkout root on a POSIX host with a C compiler to
reproduce the decision before dispatch. Either failing or skipped scenario
blocks the platform builds. The full candidate retains its runtime test matrix.

## Scoped physical acceptance and retry recovery

Before testing, run:

```sh
python3 scripts/release-flow.py acceptance-report
```

The command conservatively recommends **areas to review**, not a mandatory list
of physical tests. A behavioral JS or shared-file match can select every area;
the coordinator must refine that output into cases using the actual diff,
packaged contents and dependencies before scheduling device work.

### Select cases by the failure they could detect

For each proposed case, record: changed behavior/input, plausible failure,
relevant entrypoints/dependencies, existing evidence, and the smallest check
whose failure would change the release decision. Keep one short candidate table:

| Case | Why this release can affect it | Minimum check / existing evidence | Disposition |
| --- | --- | --- | --- |
| Concrete behavior | Changed path plus dependent mechanism | Automated, artifact, emulator or physical check | Selected, already verified, not selected, deferred or blocked |

- Select affected behavior and its immediate integration boundary. A status-panel
  change can need transitional-status/Off checks and one reported standby case;
  it does not automatically require AC cold boots, process suspension, failsafe
  and whole-edition rollback. An icon-reader change needs bounded catalog/path
  cases and icon presentation, not every input gesture.
- Prefer host/browser checks for deterministic validation, warnings and recovery
  text. Use an emulator for Android package/runtime/update-state checks. Reserve
  physical work for behavior those environments cannot observe. Do not reset,
  reinstall, delete state or repeat whole-edition updates just to reach a message
  already covered by a faithful fixture.
- A changed aggregate IPK/installer hash requires checking the changed package's
  delivery/load boundary; it does not by itself select every feature in that
  package. Compare inner files, generated code, entrypoints, permissions, shared
  dependencies and state formats. Metadata/font-only changes do not imply a new
  input/watchdog implementation. If a dependency cannot be isolated, investigate
  it or select the appropriate broader cases; do not exclude it by assumption.
- After a supported installation/update chosen for this QA pass, make one short
  usable-state check appropriate to that transition. Reuse that observation for
  related cases instead of reinstalling once per issue. Keep independent recovery
  readiness before any device change; exercising destructive fault/failsafe cases
  is selected only when their mechanisms or preconditions are affected.
- For each proposed owner action, record the affected change or observed
  failure, the risk and the evidence still missing after agent checks.
  Follow [device check selection](development/TV-DEVELOPMENT.md#select-device-checks-and-owner-actions).
  For example, verify a scrolling title fix with focus, pointer and layout
  observations on the launcher. If the updater suspended Home, verify its
  return with network HOME. Neither observation requires a volume test.
  Preserve authorization, recovery readiness and any required owner presence.
- Record why unrelated cases are **not selected for this regression pass**.
  Keep their historical observations and limitations, without calling them passes
  on new artifacts. An existing unresolved release-blocking failure stays a gate;
  narrowing the list cannot waive it. A genuinely deferred risk requires the
  maintainer's explicit decision, not silence.

The full matrix in component test plans is a case library. Startup changes can
select standby and AC cold boot separately; input/routing changes can select
Home, Back, key-up and emergency recovery; install/updater changes can select
particular update/rollback/source-state transitions. Neither a new release number,
a version-only bump nor a broad directory match makes every library row mandatory.
The complete frozen CI/build, signing/provenance checks and existing device
ownership/consent rules remain unchanged.

Record one row per **selected** physical scenario with build run/attempt, artifact
SHA-256, model/firmware, initial state/upgrade source, expected/observed result,
evidence link and untested paths. Distinguish standby from cold boot, physical
controls from synthetic replies, and actual rollback from baseline inspection.
Finish the selected case pass and consolidated failure inventory before fixes.

Carry an observation as a pass only when all artifacts used by that scenario have
identical hashes and its preconditions (firmware, prior state/version and upgrade
path) match. Source similarity across rebuilt packages is insufficient to claim
new-artifact acceptance. A case excluded after dependency review is **not selected**,
not automatically passed or newly accepted. Do not repeat unchanged cases merely
because the overall release number changed, carry another model's result, or
label an untested path passed. Unresolved failures retain their recorded result.

For a failed CI job at unchanged source, use GitHub's **Re-run failed jobs** or
`gh run rerun RUN_ID --failed`; successful jobs and their artifacts remain
available. Uploads from a rerun job replace its own partial artifacts, avoiding
name conflicts after an interrupted upload. A new attempt invalidates any existing
acceptance pin. Fix deterministic failures before retrying. Pin only the final successful
attempt, then accept its bytes. Publication/notification recovery keeps its normal
separate retry paths; do not rebuild or republish merely to retry a comment.

### Retest a fixed candidate

1. Keep the original case IDs and results. Compare the old and new packaged
   inputs and entry points for each case. Mark an existing pass **carry forward**
   if its tested artifacts or exact isolated inputs, dependent behavior and
   device/initial state still match.
2. Rerun the failed case, any blocked case the fix makes reachable, and prior
   passes whose relevant inputs or preconditions changed. Use the smallest
   existing fixture or device action that can establish each result. Record why
   each rerun is needed. A new build, tag or unrelated file change does not
   select an already successful case again.
3. Record each carried result with its original run, artifact hashes and
   preconditions. Record each new result against the replacement build. Keep
   the full CI and publication gates and let trusted CI reuse matching units.
   Do not request a repeated physical power cycle when the affected scenario
   already has applicable evidence.


### Policy rollout

Pinned build reuse is already available in trusted `main` policy. When changing
workflow gates, preserve the existing required job names for the first release
and also complete the new full-release/browser gates. After the release merges,
trusted policy requires those additional gates on subsequent candidates. Never
weaken branch protection or use a preliminary build as final acceptance.

## Merge, publish and notify

Release notes are copied into public descriptions and signed metadata. Keep them
publication-neutral before freeze: put transient candidate progress and
authorization boundaries in the release PR or dated ledger instead. Review these
copied surfaces before merge; do not rewrite published assets to correct prose.

When a release requires Ribbon update protocol 3, its standalone Root and
No-root channels display a computer-update notice in the existing **Release
notes** panel. This covers HD and FHD. The signer builds these notices from
signed v1.31.1 system manifests and verifies the referenced packages at their
original release URLs. The No-root notice carries no installable rollback pair.
The publication check authenticates all four notices and verifies their package
bytes independently of the current System Updater feeds. The System Updater
feeds and bootstrap continue to carry the complete current release.

Merge the release PR using a merge commit. The existing publication pipeline
reuses the successful candidate installers after verifying that the exact second
parent and Git tree match the resulting `main` commit. It revalidates the complete candidate test/build record,
packages, signs and verifies the release without rerunning the full suite or
recompiling platform installers. Signing/package regression checks still run.
A merge means integrated;
shipping is confirmed only after publication and verification of the packages
and signed update feeds.

Ordinary PRs run only affected checks: UI, TV/webOS, installer, Android, preview or
packaging/release tools. The inventory transport leaf uses `tv-runtime`, retaining
all device safety checks without fixture-only UI/browser work; see
[focused CI checks](development/CI-CHECKS.md) for routing and measurements.
Shared dependencies enable every affected group; unknown
paths conservatively enable all checks. Documentation-only changes skip application
checks and Pages builds while keeping the required Linux/macOS status names green.
Visual UI changes compile the affected web applications and run focused browser
smoke checks. TV behavior changes retain the critical runtime, controls, watchdog,
recovery and update checks. The complete theme browser matrix and frozen desktop
runtime matrix run at candidate freeze; native runtime changes also select their
PR checks. Required status summaries fail if any selected check fails or is
unexpectedly skipped.
Feature branches run affected checks on PR events. Small authenticated Actions
receipts let candidate jobs consume already successful units with identical
audited per-unit source projection, selection unit, shard, OS/image, exact
runtime/dependencies and UTC day. Shared/unknown/product inputs remain
conservative, and setup additionally binds the complete Git tree. Each unit runs
once for matching inputs; missing or invalid evidence executes it. Browser core and full themes
remain separate, and ARM Python retains its privileged checks. Full candidate
coverage and required job names are unchanged. Current README/plan sanity checks
and all assembly/signing/package checks remain independent.

Same-repository first-attempt PR runs and explicit full candidates on
`release/next` may produce receipts after fresh checks pass. Consumers verify
artifact digest/size, the successful originating job, current attempt/latest
relevant evidence and the actual tested tree through GitHub data. A completed
failed full candidate may supply its successful jobs only when the latest
candidate's corresponding job is also green; scope/full-release markers and
exact workflow/ref are required. Linux and Windows desktop host tests retain separate platform
units. Native Mac tests run fresh on the build hosts. Package assembly and installed-package checks always execute. Fork PRs
and explicit reruns execute fresh. API/artifact failures fall back to tests; no
reused unit is re-attested. Old cache markers cannot supply new receipts, and
changing the workflow/helper remains a guarded source change.
See [CI evidence trust, bootstrap and limits](development/CI-CHECKS.md#reuse-and-metadata).

The prepared candidate build completes full coverage once, executing missing
units and consuming authenticated matching successes. Release PR checks retain the required Linux/macOS status
names and run metadata/setup checks; the trusted Release policy enforces the full
candidate suite. Standalone push suites and the full publication suite are removed.
Pinned-equivalent documentation/evidence changes do not rebuild installers. Preview
validation belongs to Tests and the full candidate suite; Preview Pages compiles
and deploys that source without duplicating the same preview tests in a second
PR workflow.

Packaging saves `RELEASE-INVENTORY.json` with the tag, exact source commit,
release PR, included implementation PRs, their issues and delivered summaries.
The asset is included in checksums. Notification scope comes from this frozen
inventory, not from later edits to PR descriptions.

During the first ten minutes after merge, keep normal publication progress
on the release PR. The release coordinator checks for failures immediately
and rechecks publication at the deadline before posting a delay notice.
Follow the [issue update rules](../AGENTS.md#required-updates-when-a-release-candidate-merges)
for failures, delays and confirmation requests. The ten-minute window does
not delay verified shipping notices.

After successful publication and final verification, a separate follow-up job
starts the next cycle and sends shipping notices. GitHub’s `release-signing`
environment reports the signing and publication job. Follow-up failures appear
in the follow-up job. The automation comments on
every included implementation PR, every listed issue and the release PR. A
shared issue receives one comment listing all of its delivered changes.
Excluded PRs receive no shipping notice. Notices describe the delivered portion
and do not close issues automatically.

Retries verify the signed feeds again, bind the release tag and build metadata
to the inventory's source commit, verify its checksum and compare it with the
committed plan. A hidden `<!-- shipped:vX.Y.Z -->` marker identifies each
GitHub Actions bot comment. Existing matching comments are reused/updated;
human comments with the same marker are not touched. A failed target does not
prevent notices to other targets. The workflow reports the missing targets and
fails so the delivery can be retried.

If publication fails, no shipping notice is sent. If notices fail after
publication, the product is already released: do not republish it just to retry
comments. Run **Retry release notifications** on `main` with the published tag.
It shares the publication concurrency lock and only delivers missing/changed
notices. Releases predating this inventory format are verified and skipped.
Never reuse a published version for changed contents; use a new patch release.
Resolve a failed publication before integrating the next release.

After the release merges, fast-forward `release/next` to `main`, clear the plan
for the next cycle, and continue collecting features without a new version.

## Automatic next candidate and recovery

After signed publication passes its public verification, the publishing workflow
starts the next cycle automatically: it advances `release/next` to a commit based
on the published `main` tree, clears only `release-plan.json`, and opens a new
draft PR to `main`. Existing next-cycle work is preserved. A failed publication
does not reset the branch. Shipping notices still run if next-cycle setup fails.

The **Maintain next release candidate** workflow also checks pushes to
`release/next` and supports manual dispatch on that branch. It refreshes the
generated record in the existing candidate, or creates a draft with that record
when the branch has changes and no open candidate exists. An automatic run logs
and skips refresh when its checkout has been superseded by a newer branch head. A stale
manual dispatch or explicit sync fails. Duplicate candidates and API errors also
fail. If guarded files changed after pinning, the refresh fails and names the
changed files. The release coordinator must select a new compatible build and
record affected acceptance. The trusted Release policy checks build inputs
independently before merge. Actions-created commits/PRs do not themselves trigger
other workflows; subsequent implementation pushes trigger the normal checks.

Repository Actions settings must enable **Allow GitHub Actions to create and
approve pull requests**. These workflows request PR write access and do not
approve or merge PRs. If automatic setup fails after publication, repair the
reported permissions/state and retry with:

```sh
python3 scripts/release-flow.py start-cycle --tag vX.Y.Z
```

For an already prepared next-cycle branch, run
`python3 scripts/release-flow.py ensure-candidate`. Both commands reuse an existing
candidate. The cycle reset verifies the published tag against current `main`,
checks the signed feeds, and uses a non-forced ref update so concurrent work
cannot be overwritten. Never reset or force-push an active preparation branch.

## Initial rollout and protection maintenance

The first installation is an infrastructure bootstrap: merge the workflow,
script, tests and documentation through an installation PR from `release/next`
to `main`, with product versions unchanged. Existing CI must pass. This one-time
step installs the trusted policy before its status becomes mandatory; the
already published product version is skipped by the publication planner.
It does not publish a product release or send shipping notices.

Then an administrator applies and reads back repository merge settings and the
complete branch protection policy:

```sh
python3 scripts/release-flow.py protect
```

This requires repository administration permission. Run it only for intentional
policy setup: it manages the exact required checks and merge methods described
above. Do not require the new status before the bootstrap merge, as its trusted
workflow does not exist on `main` yet. Product releases after bootstrap must
follow the final candidate gate; there is no permanent bootstrap exception.

Workflow changes themselves take effect only after integration into `main`.
Release-branch Android signing uses the persistent preview identity on trusted
pushes; PR workflows receive no signing secrets. Stable feed signing and
publication remain restricted to `main` and the `release-signing` environment.

Android candidate builds use `assembleRelease` and `lintRelease`. The published
package ID and pinned signing certificate remain unchanged so preview users can
update without losing private profiles, imported keys or recovery receipts. The
`CYTV_ANDROID_PREVIEW_KEYSTORE_B64` secret name and
`android/preview-certificate.sha256` filename are retained for identity continuity;
they do not imply a debuggable build. The trusted APK verifier rejects
`application-debuggable` and includes `debuggable: false` in the build report;
assembly rejects reports without that explicit boolean. No unsigned fallback is
allowed. Native fixtures are compiled in CI but need a separate emulator run.
See [Android acceptance and limits](../android/STABLE-READINESS.md) for the
maintainer-approved emulator scope used to remove preview at candidate freeze,
physical-device follow-up and the mandatory final signed-artifact upgrade checks.

## Homebrew Installer candidate and promotion gate

Before full dispatch, use the build steps in the
[Homebrew catalogs job](../.github/workflows/cytv.yml) to prepare both catalogs
from the final package inputs. Review the release tag and update the
[candidate hashes](../homebrew/catalog-candidate.json) from the generated
`SHA256SUMS`. The split catalog requires 17 entries across both feeds.
Count two `apps.json` files, five manifests, five PNGs and five IPKs.
Include `ipk/overlay.json`, `ipk/overlay.png` and the matching
`packages/click.cytv.overlay_<version>_all.ipk`. Exclude `build.json` because
the verifier checks its source commit separately.

Run `PYTHONPATH=. python homebrew/tests/catalogs.py dist/homebrew-catalogs`
on the prepared bundle. Resolve any missing file or digest mismatch before
dispatch. Commit the reviewed pins with the candidate inputs and record the
check in the release PR. The full job verifies the files again.

The maintainer personally monitors and reviews Homebrew for every release
and reports problems separately. Do not send a routine review request or
ask the maintainer to reconfirm this arrangement for each candidate. Check
for new reports before recording the review. Keep the standing instruction
and the actual observations for each pinned inventory distinct. Never
infer a specific test result or approval of a digest from silence.

After signed update and rollback,
test both Setup packages on a clean C3. Record explicit human review and
hardware results in `release-plan.json` under `homebrew_acceptance`, with
`build` set to the pinned run and attempt, `sha256` equal to the full pinned
inventory, `approved`, `root_setup` and `no_root_setup` true only after
confirmation, and nonempty `human_review` and `hardware_acceptance` records.
A changed digest requires a new build. Changing the selected run or attempt
clears both clean acceptance records. Assembly and publication refuse
missing or mismatched approval. Preserve the previous catalog until delivery.

For earlier clean installations, [catalog approval](../homebrew/catalog-release.json)
pins both short catalogs and four IPKs to the reviewed release. Require a
human review, TV evidence, the full homebrew-catalogs job and independent
Mac desktop parity with the matching installer identity. Assembly checks
the build source and exact bytes. Signing and publication read the approval
from the release commit and verify the four assets and checksums again.
After verifying the public release downloads, publish the matching `get`, `ipk`
and `homebrew` aliases together on [cytv.click](https://github.com/Razdva122/cytv-site).
Legacy GitHub Pages serves browser redirects only. Catalog updates require no
site snapshot or follow-up PR in this repository. Later releases retain the original URLs until
a new approval selects replacement bytes. See the [acceptance matrix](development/HOMEBREW-INSTALL-ACCEPTANCE.md).

The original Root Setup uses a separate record in `homebrew/release.json`.
Unrelated later product releases carry the previously approved Installer bytes
and metadata unchanged, including its original immutable IPK URL and honest older
embedded versions. They do not rebuild or adopt orphan assets. Rebuild and record
exact frozen artifacts for a new acceptance; verify package/feed assets through
the normal protected release flow. Public HTTPS reachability, screenshots, named
human review, accurate AI disclosure and catalog-maintainer review remain separate
gates. A draft implementation PR targets `release/next`; whole-branch review,
push/PR attachment and managed-worktree preservation/cleanup follow the normal
contribution rules. No release version is selected during feature preparation.

## Root-only candidate signing for maintainer QA

The existing signing workflow has a separate manual Root QA mode. It does not
create a release, move a channel, upload release assets or approve a Helper
transition. Normal stable signing/publication still runs only from `main` with
its complete release/No-root compatibility gates.

For **Ribbon protocol 3**, pin the full build and follow
[Sign a pinned candidate catalog](development/SYSTEM-SELF-UPDATE.md#sign-a-pinned-candidate-catalog)
with `system_candidate_qa=true` and `publish=false`. The Root-only command
below cannot sign that desktop payload. Only the preliminary direct TV route
supports Root-only Ribbon feedback. Its results cannot certify a full build.

Before any device update, compare the authenticated catalog schema and
component set with the installed baseline. The standard desktop build targets
generation 1 (Root, Root Updater and infrastructure). A single-tile generation
2 installation has Root and infrastructure only. Signing the desktop catalog
does not make it compatible with generation 2. Stop on mismatch. Never
change the generation marker or substitute a Homebrew reference artifact.

For **protocols 1 and 2**, after a complete successful `cytv.yml` build from
this repository's `release/next`, run the Root-only signing workflow on
`release/next` with `publish=false`, the exact tag and its build run ID:

```sh
gh workflow run publish-release.yml --ref release/next \
  -f tag=v1.5.0 -f publish=false -f candidate_build_run=40873451401
```

Replace the example tag/run with the candidate being tested. Admission requires
all mandatory platform/runtime jobs, a committed matching release plan/version,
an unpublished version above `main`, and one unexpired CLI artifact with a
GitHub SHA-256 digest. The preparer checks that digest before extracting the
payload and checks every embedded hash/version from a clean checkout of the exact
build commit. It prepares only the three Root components before the signing step
receives the existing release key. The signer independently checks the Root-only
inventory, package sizes/hashes, versions and provenance, then verifies its result
with the pinned public key. No No-root manifest is signed. A final API recheck
rejects changed run attempts/artifacts before delivery.

The output is an Actions artifact named `signed-root-candidate-RUN-ATTEMPT` with
`system-update-root.json`, the three exact packages, an unsigned manifest and
public `PROVENANCE.json`. It contains no TV profile, address, PIN or credential.
Keep the provenance and package hashes with private device observations. Use the
existing signed Root acceptance admission and supported updater; never replace
its key, private receipts or LS2 rules to make a candidate pass. Root-only QA is
not a stable release, acceptance of No-root/Helper, or proof that retained Root
permissions can migrate. The final combined release still requires its complete
build and affected acceptance after integration.
