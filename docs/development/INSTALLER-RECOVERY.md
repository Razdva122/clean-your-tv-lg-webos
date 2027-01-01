<a id="installer-recovery-journey-unreleased"></a>

# Installer recovery journey

`cytv recover` is shared by console, desktop and Android. A pending `install`
delegates to this journey and returns before new installation. The host TV lock
and operation-context snapshot remain in force. `--yes` never approves recovery;
noninteractive execution stops. The inspection and each change have separate
interactive confirmations with No by default. Android carries the confirmation
default as a semantic field and focuses Cancel; desktop uses the existing prompt
default. Existing saved target/edition/port/identity matching remains canonical.

Inspection calls existing `Installer.status()`. Root status may upload/execute
verified support code, so this is not advertised as passive. Only existing
`can_resume_root_setup is True` permits the resume offer. Resume rechecks status,
Root/updater integrity and activation guards itself. An orphan active Root
operation or unknown/incomplete deployment stage blocks even without a host
receipt. Existing current/complete Root removal proof can reconcile its receipt;
no new proof source or orphan adoption is introduced.

During one-time Updater setup for standard Root, the independent observer saves
the matched completion in `installed-terminal.json` before it stops the clients
and clears staging. An interruption can leave `bootstrap.json` at
`accepted-updater` even with this receipt. The receipt covers only that
package. Registration still checks the original bundle, the terminal event and
the installed files. Acceptance alone cannot authorize a second submission,
and saving a receipt does not enable desktop recovery or reconstruct a lost
result from an older installer. Root Beta keeps its existing write after
the observer returns.

After verified full-project removal, the installer reconciles older `install`
and `uninstall` receipts in other saved connections at the same host address,
including other editions and ports. It saves their original bytes as
`operation-superseded-<removal-id>-<receipt-hash>.json` and copies the completed
proof as `superseded-removal-<removal-id>.json` before clearing the active slot.
The install admission gate also applies this to completed removals saved by older
installers, so an already confirmed cleanup does not require another TV removal.
This runs under the existing TV lock. A source with a pending operation, an SSH
identity review, incomplete removal, corrupt target receipt, another action or
host, or a receipt written at/after completion does not qualify. Local file
modification times supply chronology for the legacy format: clock rollback or
external rewriting/restoration of proof files can invalidate that ordering.
This is a local reconciliation heuristic, not a new device transaction proof.

When Root setup finds a pending Developer Mode removal at its restart stage,
the recovery choice offers **Uninstall Clean Your TV** over the saved Root
connection if that connection has a verified local host key and matches the
selected endpoint. It opens the ordinary full-project removal confirmation.
The old No-root receipt is retained until Root removal reaches verified
completion. The owner starts a new installation separately.

After a scoped terminal package removal, cleanup may leave a tree containing
only directories in that package's fixed No-root service slot. This extends the
existing empty Helper application-directory rule to the Helper, Home renewal and
updater service directories. It does not admit package metadata or other app
slots. Each service requires its own package's terminal receipt. The same bounded
inode/owner/directory-only walk runs at sweep, final inventory and resumed
completion; surviving files, links, processes and observed application/service
registrations keep removal pending. `empty_service_dirs_retained` records the
result alongside the existing `empty_helper_dirs_retained` flag. Package install
continues through the vendor endpoint and can repopulate retained directories.

For [#1105](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/1105),
Developer Mode can also retain an empty package directory after an access
denial. Only the exact package with its own terminal removal qualifies. Even
one nested directory, a symlink, an unreadable directory or a remaining
`packageinfo.json` prevents this exception. Cleanup checks the same inode
twice and repeats inventory, catalog, registration and process checks before
completion and on interrupted completion. The result records
`empty_package_dirs_retained`. The package service receives no repeat request
for a terminal package. No permission change or privileged cleanup is added.

For [#1376](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/1376),
a fresh Developer Mode installation checks the same profile's completed
full removal before accepting retained directories. Both before preflight
and after confirmation the installer runs read-only inventory for the current
Home and Helper pair. Each retained slot needs its own terminal removal and
a matching directory category in the result. Files, links, an existing Home
application directory and observed registrations still block installation.
Root SSH and historical package IDs retain strict absence checks.

For `process-idle-unverified`, an observed kernel change can settle opaque
individual processes once every remaining project target has its own terminal
removal. This applies to retained Helper and service trees; unrelated installed
apps do not participate in that target test. Final checks still require an
enumerated process list, no observed project/installer process, directory-only
residue, absent project apps and checked controls/registrations. A same-boot retry
does not establish this exception. The existing durable kernel-change field is
kept across interrupted verified-clean completion, including service-only residue.

The same attempt can obtain missing package terminals after its verified restart.
After package requests finish, cleanup re-reads the current catalog and recomputes
terminal eligibility from the updated receipts before final process verification.
It does not require another user retry merely to refresh the pre-removal snapshot.
Outstanding package/configuration work, observed project processes and unchanged
kernel identity do not gain permission from this refresh.

An inherited install receipt, a closed cancellation observation, or historical
installer directories do not by themselves defeat this terminal cleanup rule.
Current package/configuration requests, original unsettled work and observed
writers still have their own gates. If process observation remains incomplete
after an accepted restart, cleanup blocks with recovery data rather than replacing
the boot baseline and repeatedly requesting another power cycle.

Standard diagnostics export `removal.restart_evidence`: strict booleans for the
boot-probe result and kernel change, process visibility/uncertainty, package and
configuration state, terminal eligibility and retained directory types. Fixed
`phase`, `decision` and `proof_kind` values identify the last branch.
`process_matches` lists fixed categories such as Helper, renewal service or
installer. The process scan checks individual arguments and process links for
project IDs and owned paths. Shell text that refers to project components can
still block removal before a delayed child starts. A single literal print can
proceed through the remaining checks. After an acknowledged startup disable,
the installer gives the specific Helper or renewal service up to 20 seconds
to exit before requesting any package removal. Other process matches keep
the ordinary eight-second window. The private operation receipt stores these under `cleanup_restart_evidence` for later report
exports; they are observations of the latest cleanup attempt, never admission
authority. No PID, process arguments, path, raw kernel ID or proof identity is
exported. `restart-required` also remains visible in the pending-stage projection.

After Stop publication and stock-control restoration, the installer can ask the
vendor package manager to remove a catalogued Helper or Home with its own runtime
still resident. The scan recognizes the installed Helper entry, controller, relay
or detach command, or a Home web process with the exact application argument.
LS2 service hosts still have to exit. Only acknowledged startup services receive
the extended drain window, even when a package runtime is present alongside them.

The private receipt records `cleanup_package_runtime_delegated` before the
package request. Every subsequent attempt requires a positive process check
after the vendor terminal and before the private sweep. A surviving runtime,
missing process listing or unreadable command line preserves the files. The
receipt keeps this requirement across connection loss and restart.

After a generation-bound launch the installer reads bounded controller logs,
checks the PID and command line, and looks for relay READY with Home enabled.
Input loss invalidates READY until the relay signals readiness again. An exit
announcement ends readiness immediately. The final Stop generation check wins.
A negative process scan remains reportable when newer telemetry is unavailable.
Physical Home is recorded separately. Standard reports export fixed startup
states, booleans and a bounded numeric relay exit code. For exit 27,
`relay_release` identifies the observed filter decision (`triple-home` or
`sync-dropped`) when available. `relay_exit_age_seconds` measures the age of
the saved worker exit at observation on the TV clock, capped at 86400 (one
day or older). Missing or future timestamps give no age. Even a recent exit
does not establish that it belongs to the recording or prove a physical
button press. Older Helpers can report 27 without a category. Only controllers
that set `CYTV_RELAY_RELEASE_V1=1` on their relay child receive a tagged exit.
Either mixed-version pairing retains the original numeric announcement.

No-root supports only existing pending install and pending/removing uninstall
receipts. Except for the pre-submission case below, offering removal requires a positive bounded ten-second
`appInstallService/status` response with an empty apps list and rejects conflicting
or unsupported removal records. The existing uninstall guard repeats that check
at mutation. This remains the existing explicit-removal guard, not an alternative
transaction-terminal authority. Matching files, app absence, diagnostic IDs and
advisory plans never reconcile an uncertain install. See the
[No-root authority limits](NO-ROOT-PACKAGE-AUTHORITY.md).

Published #152 correction: both the recovery offer and `uninstall()` use the
same `require_removal_idle` gate. The global monitor is unnecessary only for a
No-root journal with `action=uninstall`, `stage=pending`, no removal entries and
only `action`, `stage`, `diagnostic_id`, `eim_registered`, `removals` keys. This
is an unstarted package removal, not a completed transaction: published code
writes `removing` before any removal submission, then persists `submitted`
before each request. A retained `previous` install, unexpected fields, malformed
removals or any other stage cannot use the exception. The original journal is
re-read after confirmation. `status()` still does not clear it. The existing
terminal wait, stop/restore and absence guards remain authoritative for the new
removal requests; the original diagnostic export does not expose enough fields
to authorize this exception. The correction does not establish why retail
firmware refuses the global monitor, grant permissions or repair #201's lost
terminal outcomes.

Removal restores LG Home and follows existing verified package removal; it may
reset Home preferences. It stops before fresh setup. Unknown/denied/busy state,
timeout, failed proof or mutation error retains evidence and exports the current
attempt report. No unconditional repeat-Remove, reboot/reset, receipt deletion,
new endpoint, new dependency, permission or TV-state file is added. This feature
does not implement cancellation/adoption of unknown Root workers or resolve
#201/#216. Existing individually pinned handoffs remain separate.

`recovery-plan` is a presentation-only event with fixed `review`, `ready`,
`blocked`, `complete` states and localized summary/next-step strings. It is not
persisted or accepted as a backend argument. Frontends clear it between runs,
never use it to authorize mutations, suppress installation-success guidance after
recovery-only execution and prioritize failure-report export. Current recovery
status is included through the existing allowlisted diagnostic projection; raw
plans/device records/addresses are not added to reports. Legacy primary failures
remain unrecorded when the first-stage diagnostic history has no observation.

Rebuild embedding desktop/Android payloads through the normal candidate process.
No component/release version, build selection or physical acceptance is selected
by this focused change. Public downloads still point to the published release.


For a retained Root activation, current installer diagnostics distinguish the
first unverified receipt/routing/files/product/Updater/rollback/binding boundary
and checks not reached or still pending. See [diagnostic fields and limits](INSTALLER-DIAGNOSTICS.md#retained-root-activation-checks-next-candidate-355).
These observations preserve the existing recovery admission; no extra TV checks
or changes are performed to fill the report, and legacy discarded causes remain
unknown.

## Root component state during full removal

Root, Root Updater and System Updater keep disposable component state in
dedicated private directories. After fencing component writers and restoring
controls, full removal retires their contents by directory ownership. New
receipts and caches inside these directories need no filename registration.
The coordinator keeps the original locks and fence records through final
readback and preserves routing and permission inverses before retiring state.
Archives require component provenance and the recorded directory identity.

Keep shared paths and mounted data outside these directories. The private-tree
sweep rejects mounts, hard links and directories with unexpected ownership or
group or other write access. A regular file inside a trusted directory can be
unlinked regardless of its owner or access bits. Symbolic links are unlinked
without following them. Shared registrations, packages and startup hooks retain
their own verification and cleanup rules. Any future state that changes
behavior outside the private directories needs an explicit restoration step
before the sweep.

Full removal retires temporary uploads tied to the current operation. Other
installer artifacts in shared temporary storage may remain after removal.
The coordinator and finalizer check for processes using installer staging
paths before confirming removal.
