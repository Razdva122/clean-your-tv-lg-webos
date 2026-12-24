# Contributing

Use the maintained project checkout for normal development. Temporary Git
worktrees are allowed for parallel tasks so each task has its own working
directory and branch. This applies to No-root, Root and the desktop/console
installer. Run Git, build and verification commands from the root of the checkout
you are working in. `release/next` is the integration branch; `main` accepts
finalized release PRs only.

Remove every temporary worktree you create when its work is finished. First save
all needed changes and commits in Git and, where applicable, push the branch or
create/update its PR. Preserve any required artifacts outside the temporary
worktree. Prefer the managed worktree archive/remove tool when available; otherwise
use `git worktree remove`. Delete its temporary build outputs and dependencies
with it. Do not leave unused worktree folders behind or remove another task's
active checkout.

The former `release-desktop/` checkout is archived under
`archives/2026-10-24-release-desktop/`. The former `stable/` checkout was moved
to the project root on 2026-10-25, preserving its Git history and local changes.
The previous workspace README and legacy Root symlink are preserved in
`archives/2026-10-25-workspace-flattening/`. Archives and the
legacy Root checkout are for reference/recovery only; do not develop or publish
from them. Coordinate concurrent edits and commit or stash incomplete changes
before switching branches. Contributors with their own clone can use its normal
checkout path. Temporary worktrees follow the same contribution and release rules
as the maintained checkout.

Write technical and developer documentation in English. Maintain the localized
user guides under `docs/i18n/` when changing user-facing setup or controls.
Localized guides in `docs/i18n/` are practical installation and usage instructions
in their named language. Keep project release/component version numbers, changelogs,
RC/publication notices, developer implementation details and QA/issue status out of
these guides. Link release notes and developer evidence from their canonical pages
instead. Retain only prerequisite versions necessary to choose/install safely
(such as supported OS/runtime requirements), current controls and recovery steps.
Do not prepend release-news blocks. Preserve existing inbound anchor aliases.
Keep the numbered installation steps focused on actions needed for a typical
first setup. Link to the relevant reference for optional Root fields, CLI flags,
model-specific behavior and advanced recovery procedures.

For every release candidate, complete the affected parts of the [documentation pass](docs/RELEASE-FLOW.md#update-documentation-for-every-candidate),
record reviewed guides and verification in the release PR, and keep candidate
instructions separate from published downloads and historical hardware evidence.

Run `npm ci` first. For host Python checks, reuse `.venv-cytv` (or the active
virtualenv), rather than a bare system interpreter. `scripts/test.sh` selects
that environment automatically and passes it to child checks; `PYTHON` explicitly
overrides the selection. For direct Python commands use
`.venv-cytv/bin/python` on macOS/Linux or `.venv-cytv/Scripts/python.exe` on Windows.
Create/populate a missing environment using [the build setup](docs/BUILD.md).
Host Python subprocesses must use `sys.executable`, so fontTools and other
installed dependencies remain available without manual PATH changes.

TV web packages use Babel/core-js and PostCSS, with a strict
compatibility check after conversion; see [TV web build](docs/TV-WEB-BUILD.md).
Helper app/service JS uses a separate Babel/core-js/safe-buffer build for TV
Node 0.10.15+. Set `NODE010`, `NODE01025` and `NODE012` to run its regression
against exact Node 0.10.15, 0.10.25 and 0.12.2 runtimes alongside current Node.
Keep changes small and reproducible. During implementation run the tests for the
changed behavior and its dependencies; `scripts/test.sh ui`, `tv`, `installer`, `setup`,
`android` and `preview` select existing groups. The `tv-runtime` profile retains
all device runtime checks without the UI source/build suite. CI partitions the large
Python suites across four isolated Linux shards. Native macOS checks run with
`python -m scripts.test_macos` in the desktop environment. The command `scripts/test.sh --shard 2/4 tv`
reproduces one partition, while omitting `--shard` runs the complete selected group. See
[focused CI checks](docs/development/CI-CHECKS.md) for its narrow transport routing.
For updates to Playwright or Linux test dependencies, follow the
[shared Linux test image procedure](docs/development/CI-CHECKS.md#shared-linux-test-image). Follow the affected PR checks and
run a broader group for shared or unknown dependencies. Complete `scripts/test.sh`
and browser coverage remains required on the frozen release candidate, using
fresh execution or authenticated matching test-unit successes as documented in
the CI checks; do not repeat an unchanged full local run merely to copy its result
into another record. New code, failures or changed test preconditions justify a
new affected run. Describe the test model, firmware, expected behavior and actual
behavior. Separate standby tests from cold
boots. Never claim compatibility from a successful package installation alone.

Use `npm run format` to format versioned JavaScript, CSS and HTML sources, and
`npm run format:check` to check their formatting. Untracked files, vendored code
and immutable/generated theme snapshots are excluded. The root Prettier settings
retain LF endings, avoid trailing commas and leave embedded source strings alone;
formatting does not replace TV compatibility checks. The website retains its own
Astro formatting configuration. Python and native C sources use separate tools.

VS Code and Cursor workspace settings format JavaScript, CSS and HTML on save
with the recommended Prettier extension. Install that extension when prompted;
the project uses its pinned local Prettier and shared ignore rules. `npm ci`
also installs the Husky pre-commit hook. Before each commit, lint-staged formats
only staged supported files and preserves unstaged edits in partially staged
files. Syntax errors stop the commit. After installing with `--ignore-scripts`,
run `npm run prepare` once to enable the hook. `npm run format:staged` runs the
same hook task manually. Vendored/generated exclusions apply to both paths.

Input changes must preserve triple-Home emergency release (long Home in legacy
Helper versions through 0.6.13), watchdog behavior, key-up delivery
and unrelated buttons. Do not automatically clear emergency-stop state. Explain
any new persistent state, permission or network endpoint in the pull request.

Share only redacted logs. Exclude SSH/SSAP credentials, addresses, SSIDs, app
inventories and personal screenshots. Report security issues privately to the
repository maintainer once a reporting channel is configured; do not publish credentials.

When asking a reporter for the installer's standard **Save diagnostic report**
export, simply ask them to save and attach it. The installer already redacts this
export; do not append a privacy warning or manual redaction checklist to the
request. The rules for reviewing evidence before publication and protecting raw
logs, recovery backups and other nonstandard attachments still apply. See
[the feedback guide](docs/FEEDBACK.md#keep-private-data-private).


Target feature, fix and maintenance PRs at `release/next`. No release version is
needed during preparation. Link related issues in the PR. At candidate freeze,
collect the inventory, select the version and complete the release PR checks;
see [Release integration flow](docs/RELEASE-FLOW.md). Shipping notices are posted
automatically only after verified publication.

## Contribute a theme

To suggest a theme, [open a theme suggestion](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/new?template=theme-submission.yml)
with a name, public source/package link and license/asset permissions. Previews
and author test results are optional. Maintainers prepare the catalogue entry,
run validation and assess inclusion. Authors do not need a fork, repository test
suite or review report. The [theme contribution walkthrough](docs/development/CONTRIBUTING-THEMES.md)
is an optional advanced path; the [Showcase reference](showcase/README.md)
defines the maintainer integration contract. Integration PRs target
`release/next`; they do not publish a release by themselves.

## Documentation organization

Keep README a short user entry point. Put installation, use, recovery and
maintenance instructions behind the [documentation index](docs/README.md).
Keep source/maintainer procedures in [development references](docs/development/README.md)
and dated reports in [history](docs/history/README.md). Do not append a new
release story to every user guide. Update the current instruction in place;
link the original release evidence instead. Clearly separate unpublished paths.
Preserve inbound links/anchors when reorganizing and retain recovery details.

Compatibility documentation may summarize the technical facts a device owner
already reported publicly, with personal identifiers omitted. Results obtained
through private assistance or direct access to another user's TV require the
owner's approval of the redacted draft and its destination. Authorized maintainer
QA can publish redacted technical acceptance for maintainer/project-owned TVs.
See [AGENTS.md](AGENTS.md#installation-results-and-user-consent).

## Reuse release evidence

Build a versioned candidate before physical acceptance, then use
`python3 scripts/release-flow.py pin-build --run-id RUN_ID` to select its successful
run/attempt. Commit observations with the matching `acceptance_build` token and
artifact hashes. Evidence/documentation edits preserve equivalent pinned builds;
product/build input changes require a new build and affected acceptance. Use
`acceptance-report` to review scenario scope and `sync-record` to regenerate the
candidate PR's machine-owned block. See the scoped acceptance and rollout rules
in [Release integration flow](docs/RELEASE-FLOW.md). Do not rerun unchanged manual
cases when their artifact hashes and device/state preconditions still match.

## Short development and release cycles

Use one [verification ledger](docs/RELEASE-FLOW.md#verification-ledger-and-repeat-rules)
throughout development, integration and release acceptance. Before repeating a
test, build or device operation, identify the changed input or missing evidence
and the decision the result will resolve. Moving work between a branch, PR and
RC does not invalidate matching evidence. After fixes, rerun affected checks;
finish the batch before one full candidate dispatch. Retry infrastructure or
policy failures at the failed gate without repeating successful builds or device
operations. Required final artifact acceptance and provenance checks still apply.

Use [TV development](docs/development/TV-DEVELOPMENT.md) for UI-only live feedback
and explicit signed Root package QA. These preliminary results cannot satisfy
the complete release gate. Themes use the existing computer-to-TV receiver.

For subsequent release QA sessions, follow
[planned cases before batch fixes](docs/RELEASE-FLOW.md#complete-planned-cases-before-batch-fixes):
finish the case pass and consolidated failure inventory first, then fix and
verify the batch before merging and freezing one complete candidate. This does
not replace the focused development checks above or require unchanged manual QA.

One coordinator owns the candidate, inventory, build selection and release PR.
At freeze, finish versions and documentation together and explicitly dispatch
the complete candidate build. Hold new features in their working branches until
this release ships. Admit only changes needed to resolve a release blocker;
each such product change requires a new build and affected acceptance.

Loss of control/data/audio, broken update/recovery and regressions in emergency
behavior block delivery. Other findings need an explicit fix-now or documented
follow-up decision, with remaining failures and untested paths visible. No agent
may silently convert a failure to a pass or infer acceptance of a new risk.

Keep one current summary of build, tests and blockers in the release PR, linking
dated evidence. Update affected instructions with the feature, retain reviews of
unchanged guides, and let the existing generated block own inventory/version
facts. Group necessary physical observations into a bounded owner-supervised
session; automate repeatable UI checks where available.
