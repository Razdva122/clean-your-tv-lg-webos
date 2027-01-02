<a id="installer-diagnostic-evidence-unreleased"></a>

# Installer diagnostic evidence

The shared desktop, console and Android installer now exports diagnostic context
without treating it as recovery authority. Use current released installers; older releases such as v1.5.4 lack this context. No TV compatibility or completed recovery follows
from a diagnostic report.

## No-root migration identity checks

Developer Mode migration and its rollback can use a fresh
`applicationManager/dev/listApps` result for each verification stage.
A component needs a unique ID, its exact Developer Mode application directory
and a valid version matching the on-disk manifest. A missing path or version
still requires the existing `getAppInfo` check. A conflicting value stops
migration. Never infer the path from an ID or use the catalog to establish a
transaction outcome. Original archives, file trees, digests and terminal
replies remain independently verified.

The fixed `migration-<component>-<cause>` reasons cover Home, Helper and
Overlay. Older `cleanup-check-failed` reports from the metadata check cannot
identify a denied call or a specific component. The BX report in
[#1384](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/1384)
does not establish which fields its firmware returns.

## Previous generation conflict

After SSH succeeds, the desktop installer checks installed applications.
An `inspect-tv` failure with `previous-generation-conflict` means it recognized
at least one earlier CYTV component. The same inventory read supplies
`tv.previous_components` with fixed CYTV roles and validated versions or
`unknown`. Save the report and keep pending recovery data. These observations
do not establish the original installer version or authorize cleanup.
An older report with `ssh-connect` and a passed SSH check alone cannot establish
this conflict.

## No-root startup after Developer Mode logout

For LG Apps error A2.46.SA, use **Check TV status** and **Save diagnostic
report** before **Return to LG Home**. With no pending operation and the
No-root Home package missing, compare these fields in the saved `status` object.

- `home_input` describes the CYTV shortcut in the input list (`orphaned`,
  `absent` or `unknown`).
- `eim_last_input_type` classifies `lastSourceId` as `mvpd` when the source
  type contains MVPD, `other` for another valid type, or `unknown` when
  unavailable. The raw source ID stays out of the report.
- `eim_last_input` classifies EIM's `getLastInput` response (`lastSourceAppId`).
- `eim_physical_last_input` classifies `physicalLastSourceAppId` from the same
  reply. It describes the physical source and cannot fill in a missing
  `lastSourceAppId`.

A `cytv-home` last source with an absent shortcut indicates a retained
reference to the missing package. `lg-home` identifies stock Home and `other`
hides the source identity. A denied, missing or malformed value is `unknown`.
Reconnecting or switching apps may already have changed the source. These
snapshots cannot establish the launch at power-on or explain the logout.
They never authorize cleanup.

When the existing Helper stop inventory shows Home missing, Restore reads
these three EIM fields again after requesting stock Home. If either app
field still identifies CYTV, the recovery receipt remains pending and the
report records `stale-home-source`. The user can choose an available physical
input and retry. A missing or rejected read alone does not block the existing
Restore procedure. An unknown source is no evidence of successful rerouting.

### Developer Mode access evidence

The [reported QNED build](https://github.com/Razdva122/clean-your-tv-lg-webos/pull/951)
was unavailable. Offline inspection used the [LG O22N image](https://www.lge.co.kr/support/product-OLED55C3SNA)
43.21.71.01 (W23O, SDK 11.2.0, EPK SHA-256
`1fbc7638893293480481d7bbb73994c9ce306046dc5f43feeebab8cf8ca0c602`,
signature unverified). Under `/usr/share/luna-service2`, the Developer Mode
role for `luna-send-pub` and `client-permissions.d/ares-webos-cli.perm.json`
give `com.webos.lunasendpub-*` the `public` group. The loaded
`api-permissions.d/compat.api.json` includes both EIM reads and
`com.webos.settingsservice/getSystemSettings` in that group.

SettingsService also checks public reads. Its `/etc/palm/settingsservice.allow`
does not list `general.lastInputApp`. Avoid relying on that key. The stock
`/usr/sbin/eim` handler for `getLastInput` constructs a success reply with
both app fields. The offline test replays this shape through the ordinary
public sender command with synthetic values. Actual replies on the affected
TV remain unverified.

On this image the ordinary Input App action in
`/etc/palm/action-condition-weston.json` uses the physical source. The OTT
GIP branch in bootd checks for MVPD and can pass the logical application to
CoverUI. In EIM, `interface_eim_delDeviceById` can restore the physical source
after matching a registered device. A missing shortcut skips that branch.
The public group does not include `setLastInput`. Restore never writes the
last source directly or selects an input on the owner's behalf.

## No-root install conflicts

When the No-root installer refuses a listed component set with
`existing-installation`, look for `tv.conflicting_components`. It records
current CYTV roles from the same application list read. A version must have
three decimal parts. Missing, malformed or duplicate entries give `unknown`
for that role. The exact Home and Helper pair still goes through repair checks.

Older reports and other refusal paths can lack this field. Its absence does
not establish an empty TV. These observations cannot establish ownership,
authorize removal or explain why Home failed to display apps.

## No-root storage preview

For the shared Home and Helper pair, **Maintenance → Check storage only**
uses the saved Developer Mode SSH connection, the installer's graphics
selection and both verified IPKs. It reports one budget across the relevant
filesystems. It does not pair, stage packages or establish installation
eligibility. There is no separate compact variant of this pair.

### No-root 1080p eligibility

The following checks apply to installers with a separate screensaver IPK.

For a measured `tv-storage-full` failure, read `storage_shortfalls` together
with `media_blocker`. Only `compact-shortfall` gives the smaller package's
budget. For `installation-state`, the full budget remains visible and
`media_blocker_detail` identifies the first check that prevented the offer
or stopped setup after confirmation. The exported detail and saved failure
history accept only the fixed codes in `cytv/storage.py`.

- `pending`, `installer-state`, `update-state` indicate local recovery,
  saved installer work on the TV or an external update respectively.
- `project-listed`, `catalog` distinguish a listed component from an
  unusable developer catalog.
- `project-path`, `root-path`, `project-residue`, `registration` identify
  a path check, possible Root files, other project traces or service records.
- `inspection-blocked` covers an unsafe or inaccessible path or a conflicting
  app location. `legacy-unverified` means the visible service registry did
  not meet the [legacy checks](WALLPAPERS.md#legacy-service-visibility).

An older report with no detail cannot distinguish these causes. A successful
app inventory alone cannot establish that the installation is new. Use
**Maintenance → Check storage only** with a saved pairing to inspect current
eligibility without sending packages. Preserve any pending recovery.

## Power-off and standby observations

With a trusted Root SSH connection, use **Installation status** or
`cytv doctor --report`, then **Save diagnostic report** where available.
The report field `tv.power_off` records a snapshot from the existing local
tvpower service and up to eight recognized power event markers from a
bounded suffix of the current TV system log. A marker can include a known
previous state, target state, or `PowerOffReason` when the firmware logs it.
An accessible log with no recognized events reports an empty list.

`boot_identity: different-previous-boot` means the TV retained a journal
entry whose boot identifier differs from the current kernel. It establishes
that a different boot was retained, independently of the adjacent power
events. An unavailable previous journal or unknown identifier leaves the
field `unknown`. Neither result establishes the cause of an individual
shutdown or proves standby, wake or Home routing.

The probes reuse the active connection and omit raw logs, identifiers,
timestamps and unknown values. They are read-only and optional. A failed
probe leaves the operation result and recovery decisions intact.

## TV graphics capability (#897)

The report field `tv.graphics_probe` records the result of the read-only
`getSystemInfo` request for `UHD`. A fresh install records the request it
already makes to select the Home package. To collect a new observation without
installing, use **Installation status** on Android or run `cytv doctor --report`,
then use **Save diagnostic report** where available.

| Outcome | Meaning |
| --- | --- |
| `verified` | The service returned a supported Boolean or string value. |
| `missing-field` | A successful reply omitted `UHD`. |
| `invalid-format` | The reply or its `UHD` value had an unsupported format. |
| `service-rejected` | Luna reported a rejection. |
| `no-response` | The request returned no reply or timed out. |
| `request-failed` | Another failure prevented the request from completing. |

The field contains only a fixed outcome. Raw replies and remote error text are
excluded. The diagnostic observation is independent of the result of the status
or Doctor command. An earlier install attempt remains in failure history when
available. Reports saved before this field was introduced cannot recover the
outcome of their original request.

A verified non-UHD No-root Developer Mode install also records
`tv.compositor_output` as `1280x720`, `1920x1080` or `unavailable`. Compare it with
`tv.graphics_resolution`, the selected package size. The optional output
check runs only during package selection. No Wayland messages, output names
or device descriptors are exported. See [output coverage](HOME-GRAPHICS-RESOLUTION.md#no-root-output-coverage).

<a id="no-root-icon-inventory-next-candidate-311"></a>

## No-root icon inventory (v1.13.0, #311)

The existing No-root inventory read records aggregate `tv.icon_inventory` in
success/failure reports and filtered failure history. It performs no additional
TV calls and does not change icon admission, download limits or fallback policy.
A missing object means this path was not observed by this installer; older reports
cannot be reconstructed. Root's separate icon reader is not instrumented here.

- `schema`: 1. `status`: `unavailable` before catalog/input retrieval completes,
  `reading` during validation/icon processing, or `complete` when inventory returns.
  This describes collection, not successful loading of all icons or Home acceptance.
- `apps`, `embedded`, `fallback`: processed unique visible apps and their icon
  outcomes. Hidden/duplicate entries do not consume these counts.
- `missing_uri`: apps without a nonempty icon candidate in the supported fields.
- `rejected_uri`: candidates rejected for invalid metadata, URI syntax, scheme,
  host, credentials or port. No blocked address is requested.
- `fetch_failed`: accepted candidates whose existing download raises an I/O or
  value error, including TLS/HTTP failures and the existing size check.
- `invalid_image`: downloaded candidates without a supported image signature.
- `skipped_apps` counts non-object launch points and malformed display titles
  replaced with a title from an entry that supplied the same app ID.

Icon failure counters count candidates. `missing_uri` counts apps. One app
can fail a larger candidate and embed a smaller one, so cause counts need not
match fallback counts. Only fixed numeric counters (0–1800) and fixed statuses
are exported and revalidated in report/history projections. No URIs, paths,
application IDs/titles, image bytes or exception text are retained in this object.
The summary does not identify which app failed or prove any suspected device
cause. Status/Doctor alone do not reread icons or reconstruct an earlier attempt.

<a id="retained-root-activation-checks-next-candidate-355"></a>

## Retained Root activation checks (v1.13.0, #355)

For a retained `activate-root` receipt, `tv.root_setup_recovery` adds a fixed
`reason` and `checks` map to the normal report and revalidated failure history.
The ordered checks are `receipt`, `stock-home`, `restored-journal`, `files`,
`product`, `updater`, `rollback-baseline`, `updater-transaction` and `binding`.
States are `verified`, `unverified`, `not-run`, `pending` and `not-required`;
unknown or malformed persisted values become `unknown`. Reasons are `verified`,
`restoration-pending`, `pending`, `not-run` or the failed check plus `-unverified`.

`not-run` means short-circuit evaluation never reached that check. `pending`
means the remote aggregate check was submitted but its substep result could not
be established, such as after transport failure. The existing Updater check now
returns only a fixed failed-boundary marker, distinguishing its integrity/bootstrap
from the rollback baseline/cache/package checks. Its separate service transaction
read remains mandatory. The locked recovery proof reports the failed step as
`binding_step` when available. It never exports identity values, paths,
routes or exception text. Transport failures report `unavailable`.

After boot or explicit Off advances disabled intent, an older restored binding
cannot authorize activation. For a verified product receipt at `enable`, an
unpublished staged trial with both identity fields still zero can report
`home-off-only` and `binding_step: retired-unpublished`. This requires the
same restored routing transaction, exact live LG baseline, all locks and
the usual package and updater checks. Review recovery options offers only
local completion with Home control off. Confirmation repeats the proof
before archiving the receipt. No package or TV setting changes.

These fields explain a generic `observation-unverified` refusal; they do not fill
installation preflight checks that recovery never ran. Recovery checks can execute
retained/support code and take existing locks; this patch does not turn `recover`,
`status` or `doctor` into wholly passive commands. It does not activate, restore,
remove or reinstall anything automatically, and grants no recovery authority.
Do not rerun an operation merely to populate diagnostics. Earlier reports cannot
recover discarded detail. Rebuilt desktop/console/Android installers are required;
no TV package, permission, endpoint or persistent device state is added. No device
recovery or hardware compatibility is established by these synthetic host tests.

<a id="tv-node-version-next-candidate"></a>

## TV Node version

Root and No-root preflight and status checks read `/usr/bin/node --version`
before checking other requirements. Diagnostic `tv.node_version` retains a
validated numeric version, including an older version rejected by admission.
`tv.node_version_status` distinguishes `read`, `missing` (no file or symlink),
`launch-error` (present but execution failed, including a broken symlink or
missing executable permission), `invalid-output` (a successful command without
a recognized version), and `unavailable` (the read could not be completed).
Each new read clears any previous version so an older observation cannot be
reported as current after failure. Both fields survive failure-history export.

This optional read never replaces or relaxes the existing Root, Root Beta or
Helper runtime probes. A version-read failure does not hide the primary failure
or authorize package preparation. Only the validated version and fixed status
are exported; raw command output, stderr and exception text are excluded.
No new TV installation, configuration, permission or endpoint is introduced.

## Root cleanup readback failures

For `cleanup-readback-unavailable`, the installer's saved report includes a
`cleanup_readback` object when the TV supplies it. Its `check` identifies the
call that stopped cleanup. For example, `apps` identifies the standard
application catalog and `activities-info` identifies the fallback activity
query. A successful fallback clears the earlier refusal from this observation.

The `reason` distinguishes a timeout, client startup or stdin error, signal,
nonzero exit, or rejected Luna reply. Recognized rejection reasons include
missing service, missing method and permission denied. A nonzero exit can
include `exit_status`; a rejected service reply can include the numeric
`error_code`. The first failure and a later recovery observation can describe
different calls. Older reports may contain only the generic cleanup error.

When Root removal reports `cleanup-check-failed` at `home-readback`, its Python
coordinator can also identify `home-settings` or `home-profiles`. It records
`timeout` when the Luna client returns no data, `invalid-reply` for a malformed
or incomplete reply, `destination-unverified` for a rejected route, or
`stock-proof-ineligible` when the retained operation cannot use the
alternate stock proof. If the settings query times out, the coordinator stops
before querying profiles. Each reason describes one failed check and never
authorizes cleanup. The report excludes route values, raw replies and
exception messages.

## Root removal journal inspection (#896)

The optional `cleanup_inspect_failure` field identifies why the initial
read-only `inspect` command refused to read Root removal state. It can report
a different removal intent, malformed JSON, unsafe path or permissions,
an oversized record or a record that changed during the read. The report
keeps the original SSH failure code. The first failure and a later
observation can hold different reasons.

The installer accepts only a fixed reason from a bounded reply matching
the current operation and removal intent. It exports the reason code alone.
If the command exits before returning a diagnostic, only the SSH failure is
available. Missing journals still use the ordinary removal continuation.
Previously saved reports cannot recover reasons that were discarded.

## Root input readiness (#1089)

Use **Diagnostics → Check connection and create a diagnostic report** with the
saved Root connection, including when Home activation is pending. Leave the
remote untouched during the check. The installer samples current key-state
flags twice, one second apart, without reading key events or starting Home.
`tv.root_input_readiness` reports separate `magic` and `ir` categories.

- `released` means both samples were clear. `cursor-only` means only the Magic
  Remote cursor-show notification was set in both samples. `held` means a
  button or another flag was present at both checks.
- `changed` means the categories differed. `missing`, `ambiguous` and
  `unsupported` describe discovery and Home/Back capabilities. A failed
  observation gives `state: unavailable`.

These are present-time observations. They cannot establish which flags were
set during a previous attempt. No raw bitmaps, button identities, event
history or device paths are exported. The observations never authorize
activation, recovery or a retry.

For webOS 6, if the Python input sample is unavailable, Root Doctor can
still report `tv.root_input_sysfs`. It reads the kernel's
[input modalias](https://codebrowser.dev/linux/linux/drivers/input/input.c.html#1269)
for each named channel. The `magic` and `ir` fields distinguish
`home-back`, `home-only`, `back-only`, `neither`, `missing`, `ambiguous`
and `unavailable`. These are advertised capabilities. They cannot establish
whether an event node opens, a key was released, Qt received a press or
the emergency gesture worked. This fallback never opens an input device.

## Root Doctor on webOS 6 (#440, #315)

Use **Diagnostics → Check connection and create a diagnostic report** with
the existing Root connection and no pending operation. The installed
compositor status and the fresh native compositor check normally skip
Settings. Doctor adds separate observations in `tv.root_webos6_home` for
these paths, including when a fresh check fails only on Python requirements.

- `bulk` and `single` describe the `keys` and `key` reads of
  `general.defaultApps`. Only `db-miss` on both matches the two negative
  replies required by the W21 factory fallback. `missing` is a successful
  read without a Home value. `lg`, `other`, `rejected`, `invalid` and
  `unavailable` distinguish the other outcomes. No app ID is retained.
- `chain` compares the ordered live filter list, including metadata, with
  the factory base. `factory` means an exact match. `cytv-over-factory`
  identifies the exact CYTV prefix before an otherwise matching list.
  `different` and `unavailable` leave the match unconfirmed. `handler`
  classifies the base system script as `known-w21`, `other` or `unavailable`.
- On an existing installation, `marker`, `failsafe` and `receipt` describe
  the presence of the normal boot marker, failsafe flag and W21 resume file.
  `session` describes the saved session field in the current status. Each
  is `present`, `absent` or `unavailable`. No marker or receipt is created,
  and these fields cannot prove that a previous boot consumed a valid receipt.

The report omits raw replies, filenames, hashes and session identifiers.
The TV still checks its own protected files, active intent and recovery state.
These observations have no effect on setup, automatic restart or emergency Stop.
The first physical Home destination after restart remains a device-only result.

## Root Home activation failures (#1089)

For a failed `deploy.py enable`, inspect `ssh_command.enable_failure` in the
saved diagnostic. After Recovery, check `first_failure.ssh_command.enable_failure`
for the original attempt. A later `observation_failure` describes a separate
operation. The SSH exit status and any independent health observations remain
available.

`reason` identifies the observed refusal. For example, `observer-exited` means
the emergency observer exited before activation. `candidate-readback-mismatch`
means the observed Home routing differed from the requested state. Neither
identifies why the device reached that state. For an unclassified exception,
use `runtime-error` or `driver-error` with `exception_type`, the optional
project source basename and line number, and numeric `errno` when available.
`child-no-diagnostic` means the runtime process failed without a usable reply.

The installer accepts only a bounded failure reply matching the current
driver invocation. It discards the attempt identifier, exception text,
commands, paths and raw replies. Older installations and missing or invalid
driver replies can leave the field absent. Never retry activation just to
collect this field. Existing reports cannot recover discarded details.

## Root driver install failures (source preparation, #397)

A new optional `root_driver` object retains the bounded exception category,
`errno`/child `exit_status` when available, and up to eight fixed project source
basenames with numeric line numbers. It identifies driver callsites, not a
successful installation, a confirmed cause on another TV or recovery authority.

The device entrypoint emits this envelope only for an install with a valid
host-provided attempt nonce. Failed SSH commands still raise their original
`TVCommandError`; only a complete failure JSON response of at most 4096 bytes is
considered. The host filters it, requires the current install attempt and drops
the nonce before report/first-failure/history export. Report projection filters
all fields again. Raw exception messages, stdout/stderr, commands, arbitrary paths,
identities and unknown fields are excluded. Unknown, oversized, malformed or
mismatched responses retain the existing generic failure. No command is replayed,
no receipt is cleared and no extra TV request or state file is introduced.

When the Home integration check refuses Root installation or cleanup, the saved
report includes `home_conflict_paths` with every marker observed at that check.
Its only possible entries are `/media/developer/cleanyourtv`, `/var/lib/luma-home`
and `/var/lib/webosbrew/homechooser`. An empty directory or dangling symlink also
counts as present. The check reads neither directory contents nor link targets.
Support can use **Save diagnostic report** from the failed attempt to identify
the paths. Reports produced before this field was added cannot identify them.

This covers exceptions caught by the driver entrypoint, including device, Node,
bundle and native-admission checks. Module imports before the entrypoint,
argument-parser exits and failures that never deliver a complete envelope can
remain generic. Rebuilt Root support and embedding desktop/console/Android
installers are required. Existing installation guards and runtime behavior are
unchanged; diagnostic metadata is never recovery permission.

Old reports cannot recover discarded output. For #397, the saved report proves
inventory readback succeeded and the install command returned exit 1, but does
not identify which device-side check failed. A normal status report from the
saved connection can add the retained deployment stage without repeating setup;
it may still lack the original exception. Do not repeat installation just to
populate this field. Preserve the original pending operation and recovery data.

## Native Root pending setup without deployment evidence

For a saved native Root `install` in `setup`/`verify`, with no product-operation
selector or pending activation restoration, an observed device
`deployment_stage: absent` and `can_resume_root_setup: false` produce the fixed
assessment reason `root-deployment-missing`. The operation remains blocked for
continuation; `continue-removal` exposes the existing recovery review button.
It is advisory, not package absence, quiescence, stock routing or cleanup proof.

Status/Doctor add a localized explanation without another device request.
Explicit recovery routes to the existing full-project removal confirmation and
`clean-removal-v1` operation. Original receipts and first failure remain separate
from the new removal goal. Existing device ownership, fencing, inverse recovery
and final cleanup proofs remain authoritative. No setup is automatically replayed.
This addresses the recovery dead end, not the original driver failure cause.

## Failed inline native installation after verified removal

For a saved native setup with a product operation, the passive reader checks
the failed `root-deploy` request against the live product lease. A matching
`recovery_required` record with unchanged Home and no detached worker yields
`native-deployment-failed`. The user can decline or explicitly request full
removal. A missing or inconsistent read cannot select this path.

The inline deployment has no worker snapshot to resume. After confirmation,
`clean-target` selects current ownership and `clean-remove` fences the writer
under the installation mutex. Only verified cleanup provides a new predecessor
for a separate install. Keep the old fence plan bound to its original successor.
Never mark the lease terminal by hand or replay a package submission.

## Network connection causes

During `ssh-connect`, inspect typed socket errors, including the values of
Paramiko `NoValidConnectionsError.errors`. `EACCES`/`EPERM` map to
`ssh-access-denied`, `ECONNREFUSED` to `ssh-refused`, and socket timeouts to
`ssh-timeout`. Mixed causes and other errors retain `ssh-unreachable`; a host
unreachable error does not establish that macOS Local Network permission was
denied. Diagnostics export only these allowlisted codes, never the address keys,
exception text or raw errors. Trust, authentication and local key-file failures
retain their separate guidance. Classification is limited to initial connection.

The reason-code guidance above shipped in v1.12.1 (#402). Published v1.13.0
additionally preserves `connection.protocol: "ssh"` and `connection.causes`
for socket failures at `ssh-connect`. This sorted, unique list contains only
`access-denied`, `refused`, `timeout`, `host-unreachable`, `network-unreachable`,
`name-resolution` or `unknown`. Categories come from the existing typed socket
exception/errno (including Paramiko's per-address values), not error messages.
Mixed causes retain the existing generic guidance while the list preserves each
observed category. It is not a diagnosis of the firewall, selected port, Root
availability or TV compatibility.

The shared `create_report` / `failure_summary` path retains and revalidates these
categories in the standard desktop/console/Android export, recorded first failure,
previous attempt and current observation. Old reports without the field remain
valid; discarded causes cannot be recovered retroactively. SSH authentication,
trust and local key-file errors, unrelated phases and successful connections do
not acquire socket causes. There are no extra connection attempts, TV probes,
permissions, endpoints or recovery-state changes. Rebuild the embedding installers
to deliver this diagnostic change (#420); physical Windows ARM64/TV acceptance
remains separate from host synthetic tests.

Desktop connection guidance replaces the scrolling report/checklist at failure
with the cause, next step and explicit Doctor recheck. Doctor checks prerequisites
and status; it does not submit package installation or resume setup. Its usual
SSH trust/authentication prompts and saved-profile checks still apply. Edited
connections are validated before running Doctor. Pending operations keep their
original identity and recovery flow; no new edit/recheck shortcut is offered.
On macOS, settings access is a user action, not an automatic permission change.
Settings may show an older duplicate name; the app does not claim to read that
permission state.

<a id="optional-root-input-inventory-next-candidate"></a>

## Optional Root input inventory

The Root installer reads both fixed Luna catalogs directly over the existing
authenticated SSH transport, as the normal Root installation path rather than
retrying a failed Node subprocess. Each query keeps stdin open until its reply,
has an eight-second deadline and retains the original 1 MiB application / 256 KiB
input response bounds. Queries run sequentially, so two timeouts can take about
16 seconds plus SSH channel setup. No new pairing or permission is requested.

Captured replies are passed as JSON data to the current on-TV catalog/icon
reader through its existing I/O-provider argument. That step still runs Node for
bounded local icon reads and normalization, but cannot load `child_process` to
launch the queries. No TV service or TV package sources change. The installed
service's separate runtime readers are unchanged; this is an installer fix, not
physical Home/input acceptance. No-root retains its existing inventory transport.

Root setup still requires a validated, nonempty application catalog. An unavailable
EIM input snapshot no longer discards that catalog: setup warns and continues
with an empty captured input list. A successful snapshot is preserved; malformed
host envelopes, failed/empty application reads and SSH failures remain blocked.
The shared installer checklist retains `inventory: unknown` for this partial read.
Home can add inputs through its existing live status reader when available;
inputs may remain absent while the TV refuses that reader.

`tv.root_inventory` independently projects `applications` and `inputs` as `read`,
`unavailable`, `invalid` or `unknown`. `unknown` means the boundary did not produce
a classified result. Only these fixed keys/values are exported, including in
failure history. No IDs, names, raw replies or exception text are retained there.
This fixes a reproduced source failure path; it does not establish the cause or
resolution of a reporter's device failure. Rebuild installers to deliver it.
No TV package, permission, endpoint, persistent device state or pairing changes.

<a id="root-inventory-failure-detail-unreleased-397"></a>

## Root inventory failure detail (v1.13.0, #397)

`tv.root_inventory_failures` retains independent `applications` and `inputs`
failures from the fixed Root SSH reader. Each entry contains a fixed `reason`
and, for a negative Luna reply, an optional signed 32-bit integer `error_code`.
Reasons distinguish root-required, client-start-failed, client-error, timeout,
oversized-reply, negative-reply, permission-denied, service-missing,
method-missing and malformed-reply. Unknown categories become `unknown`; raw
stdout/stderr, bus error text, application lists, IDs and filesystem paths are
excluded both at collection and report export. Retrying clears stale failure
detail before collecting the new observation.

These categories explain a current read failure; they never authorize recovery
or relax required application validation. Optional input failure still permits
valid applications with the existing warning. Use the matching v1.13.0 installers and Root service/support packages. New packages cannot recover discarded detail from a historical report. No new
permission, endpoint or user prompt is introduced. Physical reporter-device
acceptance and the original #397 cause remain unverified.

<a id="local-recovery-storage-next-candidate-201"></a>

## Local recovery storage (#201)

Optional `local_recovery` distinguishes host directory ownership/permissions,
directory type/access, unavailable storage, missing/unsafe/changed/invalid capsule
bytes, invalid operation selectors and incompatible retained observer source.
`profile-access` identifies a saved connection file that could not be read. Windows
profile reads retry after 50, 100, 200 and 400 ms for sharing or lock violations
and for permission errors without a Windows code. The latter can also indicate
permanent denial, so `profile-access` alone does not establish a lock. Explicit
access denied (Windows error 5) stops immediately. Operation receipt reads
retain the shorter 50 and 100 ms delays. `operation-access` identifies an unreadable operation receipt and holds
recovery before SSH. Once readable, the existing removal receipt is reused.
Status and doctor can offer
readable connections; recovery still requires verification of its saved identity.
It appears in current errors and revalidated first/current-observation history.
Only fixed `reason` and `location` (`profile`, `ancestor`, `capsule`, `operation`)
categories, an optional four-digit octal `mode`, and an optional `owner`
(`root`, `current-user`, `other`) cross the export boundary. Unknown values are
filtered; paths, account names, numeric IDs and raw exceptions are excluded.

A local ancestry refusal happens before capsule content is read: it does not
prove that a file disappeared or changed, and is separate from TV Luna refusal.
Before a new No-root receipt, local storage validation exercises a temporary
private write/flush/fsync and directory sync. Failure creates no pending journal
or capsule and does not invoke the TV observer. This is an early usability check,
not a reservation of disk capacity; later failures retain ordinary pending state.
Starting a fresh No-root setup also checks the destination before opening the
SSH connection. A refusal during these checks produces computer-storage
guidance. Setup can be retried after the user corrects the problem and the
installer finds no pending operation.
No ownership/permissions are changed, no old source is executed, and no recovery
or removal confirmation is bypassed. Existing old reports cannot gain a newly
invented cause. These source changes require rebuilt installers.

## Report contents

The result screen and issue draft use the operation, phase and reason from the
selected report. A pending operation may supply the goal. Retained failures
appear as history. Doctor records prerequisite checks under `preflight` and its
subsequent status read under `status`. Its completion does not verify setup.
`last_passed_check` identifies the most recent checklist pass still valid at
export. Older reports with multiple passes have no evidence of completion order.

For a failed No-root architecture check during installation or Doctor, the
editable draft can distinguish two results of inspecting `/bin/sh`.
`shell-abi-unconfirmed` means the probe could not identify the ABI.
`shell-elf-not-arm32` means the shell header matched ARM64 or another ELF
format. The draft reports the kernel architecture separately. Neither result
establishes which other binaries the TV can run. An interrupted probe keeps
its original reason. These draft labels do not change the saved report or
the Home Helper requirements.

For No-root Home recordings, the editable issue draft includes the selected
scenario, recording completeness when available, the owner's answer and counts
of recorded Home, launch request, result, timeout and unconfirmed IR events.
These counts cover the captured window only. A missing event cannot establish
that the owner did not press a button, and a launch result cannot establish
which screen was visible. App IDs and raw event records stay out of the draft.

### No-root Home launch evidence

During a Home recording, match `presentation-outcome` to `launchSequence`.
Helper still takes three window samples. A listed Home can be an `overlay` or
`card`. For slow launches Helper follows the latest local renderer record
every two seconds after the initial checks, up to about 40 seconds from the
request. A new press, a different recording or stopping the recording ends
observation of that press. There are no extra SSAP queries or launch retries.

- `received` identifies the entry path (`initial`, `launch` or `relaunch`) and
  host. `readyMs` measures time from receipt to the ready renderer handling the
  request. `elapsedMs`, `visible` and `focused` refer to the reported stage.
- `blur`, `hidden`, `pagehide` and `back` identify interrupted startup. `startup-timeout`
  is the card's 35-second guard. `activation-error` records a failed activation.
  A stale or refused presentation still follows normal grant validation.
- `full` or `overlay` identifies the selected presentation. `frame` includes the
  mode after two animation callbacks with the same visible presentation. Only
  the viewer can confirm that the TV actually displayed it.
- `no-signal` means no matching renderer record reached Helper by its deadline.
  Missing launch delivery, unavailable telemetry and an older Home build can
  look alike. A single slot can skip intermediate stages. A short recording
  can end before the deadline.

The correlation token stays on the TV. The installer exports only validated
fields from this record.

The next recovery candidate adds a fixed semantic `frontend` field:
`console`, `desktop` or `android`. It is separate from the existing Python
runtime/operating-system fields; an Android installer must not be inferred from
the Python platform name. Original installation failure, current inspection or
authentication failure, source package versions, observed installed components
and physical outcomes remain separate. Unknown old failure causes stay unknown.
Do not repeat installation, doctor or status merely to populate these fields.
The safe clean-removal summary contains only fixed state, stage, reason and
original-outcome categories. It does not export the original receipt, private
recovery data, operation IDs, tokens, paths or raw replies, and grants no mutation
authority. [Failure-injection matrix](INSTALLER-RECOVERY-MATRIX.md).

Published v1.13.0 also keeps the first Root cleanup `failure` separate from
`last_failure`, which describes the latest failed attempt and its cleanup stage.
For bounded Luna reads these contain only a fixed call identifier, a fixed reason
(permission denial, missing service/method, negative/malformed/oversized reply,
timeout or client startup failure), and an optional signed 32-bit error code.
Both the TV producer and host exporter filter these fields. Raw error text,
request payloads, inventories and routes are excluded. Existing old failures
remain unchanged; new detail cannot reconstruct an earlier discarded exception.
These fields diagnose a blocker and never authorize skipping control restoration.

Published v1.13.0 Root cleanup adds `cleanup_step` to `status.product.failure` and
`status.product.last_failure` when control restoration fails inside an instrumented
boundary: `routing-inverse`, `runtime-restore`, `provision-rollback`, `startup-hook`,
`legacy-lockdown`, `registration-restore`, `legacy-permissions` or `home-readback`.
This distinguishes subprocess failures sharing `original-writers-fenced`; it does
not expose the child's command, output or detailed cause. Failures outside those
boundaries omit the field; old records remain unchanged. Both worker and host
allowlist values; unrecognized persisted/remote values export as `unknown`.
The operation-matched coordinator reply feeds the existing host status summary,
Save diagnostic report action, `observation_failure` and retained first-failure
history projection. Rebuild Root coordinator/Updater and embedding installers
through the coordinated release; host source alone cannot add TV-side context.
No new TV call, state file, recovery admission, timeout or cleanup ordering is
introduced. Saved backups, original receipts and failure-before-package-removal
behavior are preserved. An old exit status cannot identify its historical step;
these fields neither authorize a retry nor prove recovery or physical Home.

When the Root finalizer returns `owned-process-still-used`, its optional
`process_guard` identifies the check that stopped cleanup. Values are
`cmdline-unavailable`, `app-identity`, `interpreter-script-unverified`,
`shell-reference` and `owned-path`. The current coordinator reply carries
the field under `status.product`. A failed resumed finalizer can carry it on
the operation-matched SSH error. The field contains no process identifiers,
command lines or paths. Earlier reports cannot identify the check retroactively.

New package rejection reports preserve the fixed `install failed` and
`remove failed` Luna states. When the original reply includes `details.reason`,
optional `luna.reason` retains only the nine fixed LG OSE IPK failure categories
listed in the [packaging comparison/source record](../history/2026-11-04-package-install-diagnostics.md).
Other strings, structured values and null become `unknown`; absent stays absent.
Current errors and retained history are revalidated at export. This next-cycle
change cannot recover details discarded by old reports; do not repeat an
installation merely to obtain them. Payloads, permissions, transaction parsing
and pending guards are unchanged; #307's installation/recovery remains unresolved.

The existing schema-1 fields remain. Additive fields include fixed `reason_code`,
checklist IDs/statuses, a filtered `status` projection, and `first_failure` with
`failure_history`. Known model/firmware/SDK values and observed project component
versions are included when available. Missing observations remain missing, never
inferred from an installer note or package target. A best-effort read with a five-second reply timeout
(and the existing SSH channel-setup deadlines) of the existing `tv.systemproperty/getSystemInfo` endpoint asks
only modelName, firmwareVersion and sdkVersion after trusted SSH sign-in for
install/status/doctor. Denial, timeout and unsupported fields do not block setup;
no serial, network identifier, pairing operation or permission change is requested.

Doctor exports the result of its existing status call, rather than collecting a
second status result for the file. The projection includes only known CYTV app
versions, fixed Helper/product/deployment states and relevant readiness booleans.
It excludes app inventories, addresses, profiles, UUIDs, paths, raw command output,
exception messages and free-text checklist details. Matching app versions still
cannot establish installer completion, service registration or physical Home.

Successful setup, status and restore also offer a report through the existing
Save diagnostic report control. Optional report-write failure does not turn
successful TV work into a failed command. `doctor --report` remains explicit.
Review every report before sharing. The special Home-button recording retains
its separately documented application-ID/timing scope.

An install report includes a `debloat` object when selected settings were
processed. It maps known setting keys to fixed outcomes. The pairing outcomes
are `pairing-rejected`, `pairing-timeout` and `pairing-unavailable`. A
negative reply to a write is `write-rejected`, while a transport failure or
invalid reply is `write-unavailable`. After a confirmed write,
`verify-mismatch` means the value differs from the target and
`verify-unavailable` means no value could be read. An `unavailable` result means the installer skipped a promotion setting whose
original value could not be read. Other outcomes are
`already`, `verified` and `journal-failed` (the original value could not be
saved locally). Maintenance restoration records only the selected key, with one of
`restored`, `restore-already`, `restore-unavailable`, `restore-unverified` or
`restore-failed`. The export excludes setting values and raw TV responses.

<a id="recovery-journal-summary-unreleased"></a>

## No-root removal reservation check

During status or recovery review of pending Developer Mode removal,
`status.removal_binding` reports the local capsule check and reservation
observation separately. The capsule result is `verified`, `no-original-install`,
or a fixed category such as `capsule-missing`, `capsule-changed` or
`source-incompatible`. The reservation result is `matched`, `absent`,
`conflict`, `unverified` or `interrupted`. The latter identifies a partially
published cancellation marker. The confirmed path verifies it before continuing.
A refused removal can also report
`removal_binding` alongside its error. The report omits operation identifiers,
paths and capsule contents.

The review publishes no cancellation marker. If only the capsule is missing,
removal can use the original local receipt and its matching private TV plan.
It checks the operation and diagnostic IDs, source and configuration hashes,
package versions and reservation identity. An active or prepared reservation
requires a verifiable private plan and a matching owner. If both reservation
paths are absent, incomplete private history can remain while the existing
writer and package checks run. The report can show
`capsule-missing` with a `matched` reservation. This path is only available
for removal. Confirmed removal checks the binding again and uses the existing
cancellation and writer checks before modifying packages.

A reservation conflict does not establish that another process is running.
Use the original saved connection and recovery data to review the same removal
goal. Temporary IPK staging is not evidence of reservation ownership.

## Recovery journal summary

Additive `recovery` is computed from the original local journal snapshot already
used by the report, without another TV query or receipt rewrite:

- `category`: `none`, `other-edition`, `removal-not-submitted`,
  `inherited-operation`, `interrupted-install`, `removal-started`, `unknown-journal`.
- `next_action`: `none`, `review-recovery` for an original pre-submission No-root
  removal, otherwise `retain-evidence`. These are advisory codes, never capabilities.
- `removals`: only `home`/`helper` keys with `submitted`, `terminal` or `done` values.
  Unknown IDs, values, paths, receipt identifiers and nested operation data are omitted.

The exact pre-submission predicate is shared with `require_removal_idle` (#256),
so a nested prior operation, unexpected field or malformed removal map cannot be
presented as the safe pre-submission case. Runtime mutation still re-reads its
private journal; exporting or editing a report never grants recovery authority.
A current `recovery-status-rejected` guidance code identifies a definite TV
package-status refusal during No-root removal/recovery. `removal-not-submitted`
guidance offers explicitly confirmed inspection after a failed original removal.
Original error capture/history behavior is unchanged; these fields do not reconstruct
legacy first failures or establish that a submitted package transaction terminated.

When the No-root cleanup adapter requests a restart, `removal.restart_triggers`
records the checks that requested it: `controller-still-running`,
`protected-package-access`, `startup-disable-unverified`,
`resident-installer-evidence`, `prior-operation-unresolved`,
`process-idle-unverified`, or `invalid-helper-stop-record`. For an invalid
Helper Stop record, cleanup requires a changed kernel boot ID, confirmation
that startup was disabled, and a fresh process check before package removal.
The installer saves the codes with the restart
checkpoint so they remain available in both status and failed-retry reports.
Root cleanup exports the same field. Each code identifies a check that required a restart.

| Root restart trigger | Observation |
| --- | --- |
| `controller-still-running` | The controller was still running after the stop request. |
| `startup-disable-unverified` | Cleanup could not confirm that a legacy startup service was disabled. |
| `resident-installer-evidence` | Cleanup found operation records from the resident installer. |
| `updater-transaction-unresolved` | The updater transaction indicated installation, rollback or pending recovery. |
| `process-idle-unverified` | The process scan could not rule out a running worker before its deadline. |
| `prior-operation-unresolved` | The original install request had no completed outcome. |
| `owned-process-still-used` | The final cleanup helper reported project resources still in use and requested a restart. |

An older checkpoint may omit the field. The codes describe the saved decision.
Resuming a Root reinstallation checks current cleanup before proceeding.

Both Root installation paths calculate the replacement budget from the
validated packages once. Before removing an existing installation, they
check current capacity without counting space that removal might release.
Insufficient or unreadable capacity stops replacement here. After verified
cleanup and fresh runtime checks, the installer measures capacity again
and chooses staging before recording or uploading the new install. A failure
at this point blocks delivery and cannot undo the completed removal.

<a id="root-admission-and-connection-advice-unreleased"></a>

## Root admission and connection advice

Optional `guidance` contains only an allowlisted advice code and a Boolean pending
flag. Root `tv.root_capabilities` uses two fixed check keys with allowlisted
results, including `service-absent` for an explicit missing System Profile
service reply and `setting-not-found` when the settings service reports no
database match for `general.defaultApps`. Both describe failed interface reads.
`root_capability_codes` retains only bounded numeric Luna error codes for these keys.

With a verified payload that supports the native Home backend and an explicit
missing System Profile reply, fresh Root Doctor records independent Home
observations. It retains the original preflight failure. For example, a failed
Node check remains `root-requirements` even if the Home observations succeed.
The added reads do not install or stage software. Existing runtime readiness
checks can create and remove temporary smoke-test files.

- `tv.root_compositor_failure` retains the primary host admission result.
  `c1-probe-failed` means the C1 identity or native read raised; setup does
  not fall back after this exception. Doctor can still observe the fallback's
  failure in `tv.root_compositor_observation`.
- `tv.root_c1_probe` distinguishes C1 admission, request failure, rejection
  or mismatch of the identity reply, and an unsuccessful native Home check.
- `tv.root_keyfilters_probe` records separately whether the configuration
  request failed, is unset, or returned a compatible or incompatible chain.
  For an incompatible chain its fixed `predicate` names the first structural
  failure: config object, entry list/count, entry object, file, path, handler,
  or missing/duplicate system filter. An explicit rejection can retain a
  bounded numeric Luna error code.
  For `path-outside-contract`, `nonstandard_count` counts registrations outside
  the LG path pattern, including duplicates. `entries` keeps their order.
  Each `source` identifies an exact Luma or CYTV path and handler pair,
  a path in the Home Chooser directory, or an unknown source. A directory
  match alone does not establish ownership. One read-only metadata query
  checks the paths without loading scripts. Each `file_state` is `present`,
  `missing`, `not-file` or `unknown`. Only confirmed missing targets count
  toward `stale_count`. Unsafe paths, access errors and unavailable probes
  remain unknown. Reports omit paths and handler names.
- `tv.root_native_home_probe` distinguishes a readable native executable,
  a failed request or unavailable path, and a specific validation failure
  (output, metadata, size, filesystem, mode, shell header, or Home header).
  A `readable` result includes the existing single-hard-link check
  (`stat %h`). A group ID (`stat %g`) cannot establish this condition.
  A script is reported as `home-script`. A mode rejection can retain
  four octal digits in `tv.root_native_home_mode`.

When a script is observed, `tv.root_native_home_mount` describes only the
mount layout seen by the SSH session. `absent` means there was no separate
mount on Home, `/usr/bin` or `/usr`; `unknown` means the layout could not
be established. In interactive Root setup a single private file mount can
still be restored with the existing private preview, explicit confirmation,
mount and ELF verification, and a new preflight. A script with stacked or
covering mounts reports `foreign-home-handoff-required` when it blocks
setup. Manual Restore reports the same guidance before staging or creating
a restore receipt if it positively observes this combination and verifies
that no current Root recovery footprint is present. Existing retained or
uncertain Root footprints follow the existing authenticated recovery route.

When System Profile and KeyFilters are confirmed absent, `tv.root_ribbon_probe`
records the Surface Manager Home state result. A valid Home entry still lets
interactive setup offer No-root over the existing Root SSH connection.
Setup can also offer No-root when it confirms native Home is unavailable after
KeyFilters pass or return a definite rejection. In the latter case the original
KeyFilters failure remains in the report. An unconfirmed Home capability stops
setup. An older verified Node.js version can also trigger the No-root check.
Each offer requires a successful independent No-root preflight using the
same Root SSH connection. Separate Doctor observations do not change setup decisions.

The report excludes raw replies, command output and Home routes. The installer
revalidates these fields when exporting current and retained failures.
See the [preflight and guidance contract](INSTALLER-PREFLIGHT-HELP.md).

<a id="root-activation-evidence-unreleased"></a>

## Root activation evidence

Root activation now preserves existing typed installer errors instead of replacing
SSH command failures or definite TV launch rejections with a generic activation
error. SSH failures retain only their numeric exit status and fixed Root action
and execution boundary; launch rejections retain the existing allowlisted Luna
metadata. Fresh reports and retained first failures use the same action allowlist,
including `enable`, `restore` and `uninstall`. No remote output or exception text
is exported, and existing reports cannot reconstruct evidence already discarded.

Pending activation stages remain unchanged. An error does not retry activation,
repeat a launch, clear the recovery journal or establish that Home is active.
This installer-only correction does not fix or identify the original device
failure in [#282](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/282).
See the [investigation and verification record](../history/2026-11-04-root-activation-evidence.md).

## Standard Root upload timeouts

During `coordinator-upload`, the computer budgets each verified file at
16 KiB/s plus two 90-second acknowledgements, with a 10-minute minimum and
a one-hour maximum. The rate sets the budget. The installer does not discard
a slow packet solely because it falls below that rate. Every SSH write can
wait up to 30 seconds for progress. Opening the command and receiving the
verified upload reply each have up to 90 seconds within the same file limit.

An `operation-timeout` can include `ssh_command.root_boundary` in the
original failure and its retained history. Older reports lack this detail.

| Boundary | Last host operation |
| --- | --- |
| `upload-staging` | Preparing storage or creating directories |
| `upload-open` | Opening the SSH command for a file |
| `upload-stalled` | Waiting for the channel to accept more bytes |
| `upload-deadline` | Reaching the absolute file deadline while sending |
| `upload-receipt` | Finishing input or waiting for the verified reply and exit status |

The receiver still checks the file mode and SHA-256 before replacing its
destination. Sending the last byte cannot establish that the receiver
finished. A timeout keeps the receipt pending and stops before submitting
the package request. The transfer is never replayed automatically.

## New Root worker evidence

Newly built Root coordinator code retains only a fixed worker exception category
and bounded numeric subprocess exit status / OS errno in its existing request
record. The first categories survive later status and continuation failures.
Raw command arguments, paths, stdout/stderr and exception text remain private.
The host copies the revalidated categories only from its already-returned,
operation-matched coordinator reply; it does not reread a worker log or repeat an
operation for the report. This is a source/runtime change requiring rebuilt Root
coordinator packages and installer payloads at candidate freeze. Old coordinators
cannot retrospectively supply these fields. Even a subprocess exit code does not
establish the child's detailed cause or authorize recovery.

## Root upload and request checkpoints

The ordinary desktop Root installer saves `coordinator-upload` before uploading
the payload and `coordinator-submitted` after upload, **before** calling the TV
coordinator. Both are local checkpoints of an interrupted install. Neither can
establish that a package request reached the TV or advanced to final readback.
Use a matching TV observation for the device step. A passive `missing` result
can refer to any required record and leaves the TV step unknown.

An upload timeout in `first_failure` belongs to that saved attempt. A later Status
report with a different initiating failure cannot determine how the timed-out
attempt ended. Keep the current check and the saved history separate.

## Primary versus later failures

New host operation receipts receive a private random `diagnostic_id`. It is
reserved against caller override and retained through checkpoints. It is not a
TV operation UUID, signature, lease, resume proof or authorization. Existing
receipts are not rewritten or upgraded to add it.

Only the invocation that created a receipt can save its initiating failure.
`diagnostic-failures/ID.json`, inside the private per-TV host directory, is created
exclusively and never replaced by later errors. The failure summary contains
allowlisted action/phase/type/reason, installer version/time, safe command/Luna/
Python/recovery categories and observed checks/metadata. A later status/doctor
report exports this saved primary separately from its own current failure.
The receipt is snapshotted before releasing the normal TV lock, so another
session cannot attach its new receipt to this invocation's error.

For legacy or unobserved failures, `first_failure` is null and
`failure_history=not-recorded`. A later status failure must never be relabelled as
the original deployment cause. Unsafe/corrupt/unreadable evidence is
`failure_history=unavailable`; it is retained, not repaired or bypassed.

A failure before an operation receipt exists can be retained separately as
`previous_attempt_failure`. It is historical context, never proof about a later
pending operation. Successful setup clears only this previous-attempt pointer;
existing reports and per-operation failures remain. Different TVs and new
operations do not share a primary-error association.

History is diagnostic-only private state. Its creation/read errors do not alter
operation results or journals. Every loaded history/status/metadata field is
revalidated at export. Unknown strings become fixed unknown categories; no raw
logs or free-form exception messages are added. Diagnostic evidence never
clears pending, launches recovery, retries a package transaction, enables Home,
clears emergency stop or changes permissions.

<a id="setup-outcomes-unreleased"></a>

## Setup outcomes

`tv.setup_outcome` distinguishes fixed package verification, launch request,
startup observation and owner-reported physical Home results. These are
invocation-local evidence, not deployment authority. Unknown or extra persisted
values are removed/reclassified at export. See the [outcome contract](INSTALLER-OUTCOMES.md).

## Passive Root submission status (next cycle)

Root install status at `coordinator-submitted` reads original-operation data
through system Node without staging a coordinator or executing retained Python.
The additive `status.product.passive` projection contains fixed status,
operation-consistency, worker and Python-byte categories only. Recovery-required
remains; it cannot finish a pending record or grant resume. Matching interpreter
bytes are not execution proof and a later status cannot identify the original
SSH-127 deployment cause. See [the passive contract](ROOT-PASSIVE-DIAGNOSTICS.md#original-operation-bootstrap-and-path-selection)
and [dated checks/limits](../history/2026-11-02-root-pinned-passive-inspection.md).

For an ordinary Root install, the desktop installer keeps the matched request
ID in memory until it selects the failed step for the recovery summary. The
export omits that ID. At `root-updater`, Status can report the original request's
exception type and a recognized check from the bound worker traceback.
A bootstrap journal phase alone cannot identify that check. For a valid
`accepted-updater` event, `updater_failure.journal_terminal` can distinguish
a missing receipt from a completion saved before observer shutdown.
`matches-acceptance` means both global events identify the same Updater,
installer client and IPK path. A conflicting receipt gives `inconsistent`.
An unsafe, unreadable or changing pair gives `unavailable`. The journal
may belong to a different attempt. Without the local
receipt, a matching active TV request can explain the failure while the
`foreign-operation` restriction remains. These observations cannot prove package
completion, authorize a retry or change Home routing.

For a direct native install, `current_app_manifest: present` requires the
expected app ID and the installed `appinfo.json` digest from the pinned release.
A different file with the same ID yields `other`. An unsafe read or missing
pin yields `unavailable`. The post-removal product reader reports conflicting
bytes as `manifest_read: inconsistent`. Older product records without a host
release digest can show only that the ID was present. A matched manifest
cannot supply either installer event.

For client-bound installations, a terminal event must agree with the
acceptance on both client and IPK path. Older journals may keep the upload
path and acceptance together in the deployment checkpoint. When the terminal
also records these fields, both must agree. A private submission requires its
own paired receipt even if client fields are present.

For Root on Node.js 0.12.2, `status --read-only` preserves the start and completion of
`apply`, `refresh` and `finalize` in `tv.root_beta_state.deployment_stage`.
A start checkpoint precedes the child process and cannot establish its outcome.
At `provision-finalize-starting`, optional `unbound_finalize_failure` contains
only recognized categories from the last readable recovery failure. It may
predate this operation. Missing or unsafe records leave the checkpoint visible.
Neither field proves package state or authorizes continuation.

<a id="inspect-the-current-root-beta-startup-task-410"></a>

## Inspect the current Root startup task on Node.js 0.12.2 (#410)

For an interrupted embedded Root installation after verified removal, the
maintainer can use the original installer account and its pinned SSH profile.
This is an explicit live service query. Ordinary passive status stays unchanged.

```sh
cytv status --read-only --edition root --check-root-activity
```

The check requires the saved operation and both original manifest hashes.
It checks the matching open product lease, request, finalize checkpoint,
private activity definition, intent and pending proof before and after one
Activity Manager inventory read. It also checks the paired private IPK receipt
against the original upload on both reads. The stock client uses its default
identity.
Only the category leaves the TV. No restart, installation, registration,
cancellation, file update or recovery action is requested.

| `startup_activity` | Meaning at the time of the read |
| --- | --- |
| `matched` | One task has the expected creator, name, callback, trigger, parameters and required type flags. |
| `absent` | A nonempty, valid inventory contains no task of that name. |
| `mismatch` | The same name has a different owner or definition. |
| `unavailable` | The binding, local evidence, service reply or uniqueness check was insufficient, or the task was already `complete`, `cancelling` or `stopping`. |

A match permits investigating finalization without resubmission. It cannot
identify which request created the task, establish callback execution or
authorize recovery. Absence cannot distinguish a failed submission from a
later disappearance. Preserve the original operation in every case.

## Candidate: retained Root activation observations (#334)

`tv.root_diagnostics` is an additive, revalidated projection. It contains only
`components` (`root`, `root_updater`, `system_updater` versions), fixed
`component_reads` outcomes, optional `runtime_release`, and `health_log`.
App metadata and release metadata are observations, not verification of private
runtime bytes. Existing recovery integrity/current-product checks remain separate.
Product readback merges its result into the retained status rather than erasing
runtime/readiness observations. The `status.observation_phase` field dates the
runtime observation only. The product summary can come from an earlier read.

- `before-enable` retains the last runtime observation before the enable attempt.
  Older installers could keep this label after replacing the runtime fields
  during recovery. Treat the timing in those reports as uncertain.
- `after-enable-attempt` means a subsequent status reply returned observable
  fields. During recovery these can already reflect restored LG Home. Assess
  recovery from its separate verification result. A later inactive guardian
  cannot establish why startup stopped.
- `after-enable-unconfirmed` means the subsequent read failed, was refused or
  lacked a usable observation. Preserve the original enable error for analysis.

Root activation receives the advisory
`root-activation-pending` recovery category instead of `other-edition`.

For an installed recovery-only Root, status/doctor/recovery sends a bounded,
stdlib-only program through the already selected verified interpreter. The
program imports no retained deployment/runtime code and writes no TV file.
Uncertain submitted product install/remove paths keep their earlier inspection
boundary. Reads check ancestors, file ownership/type, links and unsafe modes;
metadata reads are capped at 64 KiB and only a 64 KiB emergency-log tail is read.
Collection failure never hides a primary error or authorizes another operation.
The program is embedded data, so frozen desktop and Android builds do not need
an unpacked Python source file.

Enable captures an ephemeral log cursor before the command and observes after
its reply/failure. A validated same-file bounded overlap permits `since-enable`;
rotation, truncation, changed/lost overlap or missing cursor falls back to
`historical-tail`. Only complete lines are classified. `health_refusal` is
`generic` for the old fixed ValueError or one of the seven existing reason codes;
`supervisor_error` indicates a supervisor error anywhere in the window.
For system-profile Home, the latest `emergency-recovery` must be followed by a
`bound-exit-decision` with the same private transaction and reason. The report
then includes `health_log.bound_exit_decision.reason` (`escape`, `observer_exit`,
`device_removed`, `input_lost`, `heartbeat_timeout`, `channel_error`,
`bad_protocol` or `supervisor_error`). Earlier reports only captured supervisor
decisions and omitted the reason field. An absent pair cannot distinguish
deliberate Off from failsafe recovery. The summary also contains the
prior `phase`, `enabled`, `shutdown`, `home_present`, `failsafe_present` and
`same_session`. The last two flags can be null when the check was unavailable.
Both records must be in the same log window. Conflicting decisions are omitted.
This records the recovery decision before the restore runs. It cannot establish
that restore succeeded. An absent refusal is not evidence of success.
Raw lines, timestamps, transaction IDs, PIDs, boot/session identities, token
values, paths, cursor identity/hash and arbitrary exception text are not exported.
Historical evidence cannot establish the current cause; concurrent TV writers
cannot be excluded by this cursor. Reports and retained failure history revalidate
all fields, including hostile structured reason values.

The separately confirmed Home-off completion archives the original local receipt
and repeats existing activation eligibility checks before resolving that pending
activation. It neither enables Home nor updates code. See the [candidate recovery
path](../RECOVERY.md#candidate-finish-verified-root-setup-with-home-control-off).

## No-root package rejection and cleanup (#1105)

For a failed install, `luna.component` comes from the authenticated request
slot. A pending removal can recover `restart_evidence.failed_install_component`
from a surviving original IPK failure receipt, even for an older host. Missing
evidence leaves the component unknown. A terminal removal does not identify
the failed install slot.

For access failures during the private sweep, `no_root_cleanup.packages` lists
fixed component, filesystem operation, error code and residue categories.
`metadata` means the only entry observed was a regular `packageinfo.json`.
No file contents, names from directory listings or arbitrary paths are
exported. These observations cannot authorize clearing a pending operation.

No-root Ribbon personalization keeps the same SDK parent directories as the
builder, following the [opkg reproduction](../history/2026-11-04-opkg-parent-reproduction.md).
The extractor can report success despite missing files. This is a separate
compatibility check from the retail installer's `FAILED_IPKG_INSTALL` reply.

## Temporary storage on ramfs (#434, #410)

When `df` reports all-zero block counts for the `/tmp` mount and a read-only
filesystem type check confirms ramfs, No-root over Developer Mode can proceed
if the `/media/developer` budget passes. On the investigated 2017 LG firmware,
`appinstalld` extracts package metadata under `/media/developer/tmp` and `opkg`
writes application files under `/media/developer/apps`. The system `/tmp` still
holds temporary `opkg` metadata and file lists. No-root reports that available
temporary capacity could not be measured and uses the existing package service.

No-root over root SSH also accepts confirmed ramfs with unmeasurable capacity.
It stages packages under `/var/lib/clean-your-tv-installer` and still checks the
budgets for `/var/lib` and `/media/developer/apps`. A fresh setup on ramfs pins
the observer journal in the owned `0700` `private` child of the staging root.
The installer refuses conflicting old and new evidence and checks directory
ownership and writes before package submission. Retained capsules keep their
original path. Root-to-No-root handoffs retain their original storage contract.
For root SSH removal with a root-owned `0777` `/tmp`, restart verification uses
a changed kernel boot ID. Existing marker proofs retain their original rules.
Measured shortfalls and unconfirmed zero-block results still stop installation.
Root checks the disk staging copy and available scratch RAM separately on
confirmed ramfs. Unverified RAM capacity still stops Root installation.

<a id="no-root-observer-failures-next-candidate-376-and-378"></a>

## No-root observer failures (#376 and #378)

The published Developer Mode storage selector adds `command: storage-select`.
It performs only metadata reads before the existing `storage-check` and pending
creation. An unsafe existing location or ambiguous pair of roots is a refusal,
not permission to erase recovery data. Selection is never run for an existing
capsule or Root SSH. See [storage selection and recovery binding](NO-ROOT-PACKAGE-AUTHORITY.md#developer-mode-private-storage-selection-unreleased).

An optional `no_root_observer` object identifies the fixed observer `command`
and `failure` category. It is revalidated in the current report, `first_failure`
and `observation_failure`. It contains no operation identifier, command text,
Node environment, filesystem path or remote output. Numeric SSH exit status
stays in `ssh_command.exit_status`; existing insufficient-storage guidance is
preserved. The SSH receive deadline now has the fixed reason `operation-timeout`.

| Failure | Established fact | Next investigation or correction |
| --- | --- | --- |
| `observer-error` | The launched Node invocation returned a matching error envelope. | Inspect the fixed `exception_name`, `exception_code` and `observer_reason` categories. The envelope is always rejected as an observation; it cannot authorize recovery. |
| `command-failed` | The SSH command returned nonzero. | Use the numeric status to narrow shell/runtime/storage investigation. Status 127 can mean a missing command, but does not identify which one. Do not infer an IPK failure or change permissions from it. |
| `timeout` | The SSH receive deadline expired or the transport raised a timeout. | Inspect the original operation using its saved connection when available; timeout does not prove cancellation or allow resubmission. |
| `connection-interrupted` | The existing transport identified connection loss. | Restore the existing trusted connection with the TV awake; preserve recovery data. |
| `transport-error` | Another transport exception prevented observation. | Maintainer investigation is required; arbitrary exception text remains private. |
| `invalid-json` | The command response could not be decoded as JSON. | Investigate runtime output/encoding privately; do not treat raw output as recovery evidence. |
| `invalid-reply` | JSON was returned with the wrong top-level shape. | Investigate the response contract; do not continue setup. |
| `foreign-operation` | The response did not identify the expected original operation. | Retain the original receipt and investigate the mismatch; never adopt another operation's response. |
| `invalid-status` | The matching response failed status validation. | Investigate the status schema/evidence; do not weaken validation or clear pending. |

Observer launch uses POSIX shell `unset NODE_OPTIONS NODE_PATH` before Node,
removing the dependency on an `env` binary with `-u` support. Failure to unset
stops before Node; the command is never retried. The trusted observer program,
its hash, original capsule and package/configuration protocol are unchanged.
This is a portability correction, not evidence that the affected TV lacks `env -u`.

The current launcher wraps synchronous observer execution with a bounded error
reply. `exception_name` admits standard Error/TypeError/SyntaxError/ReferenceError/
RangeError names; `exception_code` admits fixed module, permission, storage and
filesystem codes; `observer_reason` admits the observer's fixed guard reasons.
Unknown values become `unknown` on the TV and again during current/retained report
export. No exception message, stack, path, operation ID or arbitrary object is
exported. `ENOSPC`/`EDQUOT` retain the existing TV storage guidance and
`tv-storage-full` reason. A handled runtime failure returns a JSON error envelope
on stdout; it is not a successful observer result or a numeric SSH failure.
The host checks the operation binding and rejects every error envelope, including
empty or malformed detail. There is no retry, extra probe, permission repair or
receipt cleanup.

The wrapper does not change the bound `PROGRAM`, protocol or existing capsule
hashes. It covers synchronous runtime/guard errors in the current invocation,
including `prepare` and `status`. Shell/Node startup failures, parse failures
before execution and later asynchronous/detached-worker failures can still use
`command-failed`, transport or existing terminal evidence; absence of a runtime
category does not identify the cause. No TV compatibility is inferred.

A measured pre-install `TVStorageShortfall` includes `storage_shortfalls` in the
JSON report. Each failed filesystem group has an installer-defined `location`
and integer `required_bytes`, `available_bytes` and `shortfall_bytes`. The
required amount includes the reserve. Successful checks and unknown capacities
produce no rows. Retained failures pass through the same field validation.

For Root with confirmed RAM-backed /tmp, the first package estimate already
charges the retained staging copy to /var/lib. A shared filesystem gets one
reserve. The same check reports measured disk and temporary RAM deficits
together. An unavailable RAM reading cannot erase a measured disk deficit.
The editable issue draft recomputes each current shortfall in MiB from the
validated byte counts. Private Python provisioning has its own earlier check.

<a id="filesystem-failure-context-next-candidate"></a>

### Filesystem failure context

For synchronous `observer-error` replies, the launcher additionally projects the
existing exception's `syscall` and `path` into two optional, allowlisted fields:

| Field | Values and meaning |
| --- | --- |
| `filesystem_operation` | Native filesystem operation: `lstat`, `stat`, `open`, `read`, `write`, `mkdir`, `rmdir`, `link`, `unlink`, `rename`, `scandir`, `readdir`, `fsync`, `fchmod`, `fchown`, `fstat`, or `close`; otherwise `unknown`. |
| `storage_area` | `private-storage` for the invocation's private observer root or descendants; `public-staging` for its public staging root or descendants; `storage-parent` for an ancestor of either root; otherwise `unknown`. Applies to Developer Mode and Root SSH roots. |

Classification uses only a normalized absolute pathname already carried by the
exception, with directory boundaries preserved. It does not resolve symlinks,
read metadata, or identify a physical mount. The original pathname, syscall
text outside the allowlist, exception message, stack and operation identifiers
are never exported. Relative paths, missing/non-string paths, descriptor-only
errors (such as `fsync` without a path) and unknown operations remain `unknown`;
there is no inference from the exception message or another filesystem probe.
Both fields are revalidated in current reports and retained failure history;
older envelopes/records without them remain valid and do not gain invented data.

For example, `storage-check` / `EACCES` / `mkdir` / `public-staging` narrows a
failure to creation in SDK staging. For a fresh install, a generic failure in
`storage-select` or `storage-check` reports `storage-preflight-failed` before a
new receipt or package request. The report keeps the command and failure details.
Typed SSH and storage errors keep their existing reasons. A foreign operation
reply or reservation still reports `pending-operation`, and a lost reply
after a package request still requires review of the original operation.

The launcher wrapper adds the context. Interactive desktop and console setup
inspect storage before running the existing write probe. If the observer
classifies the failure as `storage-preflight-failed`, the user can repeat the
failed read-only check once with the original TV connection. Installation
requires a separate confirmation after a passing retry. Developer Mode and
Root SSH capsule source bytes and hashes remain unchanged. Detached and
asynchronous worker errors are outside this synchronous error envelope.

`first_failure` belongs to the pending operation's diagnostic ID, not the TV's
entire installation history. Different timestamps across exports do not establish
that the same operation's first failure was overwritten. Preserve original
records and investigate the intervening workflow privately; do not publish the
private operation receipt or repeat installation to populate history.

Old `pending-operation` reports cannot recover the discarded command exit code
or distinguish these categories retrospectively. Do not repeat installation to
populate a report. A new report may describe a later observation failure while
the original cause remains unknown. Neither these categories nor the portable
launch establish recovery or compatibility on the reporting device. See the
[source verification record](../history/2026-11-07-no-root-observer-evidence.md).


### Shared contract context

See the [shared contract reference](SHARED-CONTRACTS.md) for implemented APIs and
authority boundaries, and the [dated verification ledger](../history/2026-11-10-shared-contracts.md) for host evidence and acceptance limits.

Standard reports include fixed `contract_events` for shared storage refusals,
Helper power/relay/cleanup outcomes and malformed recovery observations. Each
records the component, operation, phase, field, expected rule, safe actual
metadata and decision. Storage metadata can include numeric UID/GID, mode,
size/limit and errno; unknown payloads expose type/length only. Identifiers at
remote and persisted export boundaries must belong to the concrete producer
vocabulary. Arbitrary identifiers, paths, credentials, exception messages,
application inventories and raw log lines cannot cross that boundary.

The operation recorder is bound/reset with the normal operation context. The
first failed operation's diagnostic ID retains its original bounded cause;
later status or optional collection failures cannot replace it. Reports share
one first-cause/recent-context window across current and retained records:
at most 32 events/16 KiB of compact event projection, each at most 512 bytes.
Duplicate copies of the same envelope occupy one exported location. Repeated
runtime observations retain bounded counts in contract snapshots.

An already authorized No-root status/read probe streams host-owned canonical
support to read only checked `controller.log` and `controller.log.previous`,
limited to 128 KiB each. Ordinary logger appends pin/compare a no-follow
file descriptor; rotation uses the existing checked staging/rename rules.
The collector returns only the safe projection. `contract_telemetry` is `read`,
`legacy` (no instrumented evidence), or `unavailable`; none means that device
acceptance passed. Failed log writes cannot hold cleanup or replace the
operation failure. Unwritable storage cannot retain new telemetry.

Creating or saving a report uses local evidence only. It never starts Helper,
repairs storage, adds a permission/endpoint or repeats a TV test. Desktop and
Android export the same bounded standard report. Diagnostics remain advisory;
existing storage, lifecycle and recovery proofs still authorize every effect.


## Noninteractive console results

Add `--result-json` to read one JSON object on stdout. This also enables
`--non-interactive`. The process exit code retains its existing meaning and
also appears as `exit_code`. Existing status fields remain at the top level.
An exported report's location appears as `report_path` when available.

Use `outcome.state` and `outcome.action` when deciding what the caller can do
next. `retryable-check` offers a read-only check. `waiting-for-evidence` keeps an
unresolved operation attached to its original request. `verified-completion`
requires current proof for the operation. `owner-input-required` identifies
actions such as restoring the trusted connection, supplying confirmation or
restarting the TV. A successful read with no verified operation can return
`checked`. A noninteractive `status` uses read-only observations and keeps the
saved receipt. The plain console saves a redacted report if the check fails or
can only gather partial TV information. `status --result-json` returns its
result on stdout without writing a report. Some Root recovery proofs require an
interactive review with verified support code. Installation results report the
physical Home-button check separately under `setup_outcome`.


## Stock-compositor cleanup probe failure (source preparation)

The isolated Python stock-compositor observation previously retained only its
outer `CalledProcessError`, exit status and `home-readback` cleanup step. Upcoming
Root support preserves an optional `cleanup_probe` inside the existing product
`failure` / `last_failure`: inner exception type, bounded errno/child exit status,
and up to eight allowlisted project basename/line frames. Both the worker and
host revalidate the fields; commands, full paths, messages, bus replies, routes,
stdout/stderr and local variables are excluded. Invalid, oversized or unavailable
child diagnostics leave the existing generic failure. Import/launch failures
before the reporting wrapper may remain generic.

During webOS 5 Root removal, an initial successful SAM read with an absent
or empty string `appId` now follows the same guarded ribbon recovery as a failed
read. Only a verified factory handler, stock destination, stable filter chain
and stopped guardian permit one Home key launch. The alternate SAM service
must report LG Home or Live TV, the compositor must show a stock HOME window,
and the final SAM read must match. A conflicting initial app ID does not
trigger this launch.

After webOS 5 ribbon recovery or when webOS 6 shows LG Home over content,
removal rechecks the foreground app. If that final application manager call
fails, `cleanup_probe.restore_check` records `stock-foreground-unavailable`.
A successful reply with a missing or changed app ID yields
`stock-foreground-unverified`. A later routing mismatch still yields
`stock-routing-unverified`. All three failures keep removal pending.

When runtime restoration fails with ui_release_failed, a supporting guardian
can include cleanup_probe.close_result for the owned window close. Values are
command-failed, invalid-reply or rejected, optionally followed in the rejection
case by a hyphen and a signed decimal code of up to four digits. For example,
rejected-41 records code 41 and rejected--42 records code -42. The raw message
is excluded. On Root uninstall, status and recovery, editable issue drafts
label the recorded close result by its source (failure or last_failure).
An older guardian or a failure confined to the subsequent LG Home
launch can leave this field absent. Absence does not prove a successful close.

On webOS 6, a failed Root removal can also include `cleanup_probe.surface_result`
from the existing Surface Manager check. `cytv-visible` means the foreground
list reports the Root window. This includes a visible Root overlay paired
with a single card matching the application manager's foreground app.
`home-unconfirmed` means no visible LG Home was established. `other-visible`
records another visible window alongside LG Home. Unavailable or malformed
replies yield `unreadable`. Ambiguous observations, such as a Root card
competing with the foreground content card, yield `unknown`. These categories
describe the last surface readback and cannot establish whether a close or
launch succeeded. The field contains no window details.

During webOS 6 removal after a UI release failure, an empty list or a single
visible card matching the foreground content app can precede LG Home. The
installer waits 250 ms and reads Surface Manager once more with a 750 ms
timeout. It never repeats the launch. The second read must satisfy the usual
stock window checks, and the foreground app, routing and stopped guardian
must still agree. A conflicting window stops recovery immediately.

Only the same child invocation's bounded failed reply supplies this context. It
still exits unsuccessfully and propagates the original subprocess exception; it
never supplies stock-routing proof or changes cleanup admission, ordering,
timeouts, inverse backups or writer fences. Successful observations preserve the
existing result shape. The operation-matched coordinator result reaches the
standard Save diagnostic report, current observation failure and retained
first-failure projection through `status.product`. Old discarded child errors
cannot be reconstructed. A passing Doctor runtime check does not verify cleanup
or physical Home recovery.

Rebuild Root coordinator/Updater support and embedding desktop/console/Android
payloads through the release coordinator. No new state file, permission, endpoint,
TV call, version selection or physical-device acceptance is introduced here.


### Root inspection after removal

A blocked Root installation inspection now includes `status.product.failure`
in the standard diagnostic report. It carries the existing bounded worker
exception summary and, when recognized, an `inspect_check` code from the cleanup
readback. The installer uses this evidence for diagnosis only. A previous
verified cleanup and a later inspection failure can both be valid observations.
The later inspection must still verify the retained receipt and current TV state
before a new installation is allowed.

When native installation stops with `clean-handoff-refused`, check
`status.product.failure.inspect_check`. A `route-changed` value means the
current stock Home proof failed. It does not identify which routing check
failed. The worker exports only recognized codes from the stock proof helper.
Command arguments and raw output stay out of the report.

## Review support outcomes across releases

### Find recurring symptoms before requesting more reports

From the repository root, export the review window in UTC. For example, to
review December 5 through 11, including closed issues updated in that window,
run the following in a shell with pipeline error checking enabled.

```sh
gh issue list --state all --limit 1000 \
  --search 'updated:2026-12-05..2026-12-11' --json number,title,body,state |
  python -m scripts.support_review
```

Split large windows if the export reaches the search limit. The script runs
offline and prints fixed categories, issue numbers and validated versions.
It counts each issue number once and rejects conflicting snapshots. It reads
the issue body only for structured fields. A later observation in an older
draft supersedes the earlier reason and has an unknown version. Helper
recordings use the selected scenario. Review phase and title matches as leads.
The manual row includes ambiguous drafts and unclassified reports. Check the
latest comments on each candidate before acting.

Pass `--minutes local-minutes.json` to the Python command to rank groups by
measured active time, then by issue count. For example, `{"42": 18, "51": 0}`
records 18 measured minutes on one issue and a measured zero on another.
Omit unmeasured issues. Allocate shared work once and exclude waits. Coverage
shows how many issues contribute to each total. Keep the file local. With
incomplete coverage the totals are lower bounds.

For a recurring reason, compare the affected step and versions across reports.
Check for linked duplicates and project QA before drawing conclusions. If
reports share a failing check, reproduce it in a fixture and test the common
path across affected installers. Compare the next release over the same
follow-up interval using the measures below.

### Measure outcomes

Use public issue evidence when comparing installer releases. Assign a report to
the version that produced its first diagnostic. For recovery, also record the
version used to resume the operation. Count each affected operation once across
follow-up comments and linked duplicates. Keep project QA in its own sample.

| Question | Count | Also report |
| --- | --- | --- |
| Could the installer finish a pending operation? | Of reported pending operations, count those that reached verified completion through the ordinary recovery workflow. | Separate confirmed unresolved operations, recovery through another method, and cases with no final evidence. A working LG Home alone does not establish complete removal. |
| Did the first report identify the next step? | Of issues with a standard diagnostic attached at first contact, count those where that diagnostic identified the blocking check or a specific next action without another diagnostic request. | Give the number with no initial report separately. A later request to confirm a shipped fix does not invalidate an actionable first report. |

For each count, include the numerator, denominator, release and evidence cutoff.
Compare cohorts after the same follow-up interval. Record a Home confirmation
against the model, firmware, edition and [transition actually tested](TV-DEVELOPMENT.md#select-device-checks-and-owner-actions).
An issue's open state or support label alone cannot establish either outcome.
