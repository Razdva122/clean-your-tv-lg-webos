# Root developer references

For normal use, start with the [Root guide](README.md).

## Recovery startup diagnostics (1.3.0, issue #55)

Version 1.3.0 preloads `service/startup-diagnostics.js` before the firmware's
Node bootstrap. The runner still execs Node with the same PID and bootstrap
arguments; registration formats and recovery behavior do not change. A private,
root-owned mode-0600 `recovery-service.json` under `/var/lib/clean-your-tv-root`
records the current startup and terminal exit code. On Node 12.17+/13.7+,
`uncaughtExceptionMonitor` also records a bounded exception name/code/stack
without handling the exception or preventing its normal fatal exit. Node 8 still
records exit codes but cannot capture the exception through that monitor.

The file is replaced on each start and remains below 32 KiB; the exception stack
is limited to 4096 characters. Unsafe paths, symlinks/hard links and diagnostic
I/O failures cannot redirect writes or stop the service. This is exception/exit
instrumentation, not an unbounded stderr log. SIGKILL, default signal termination,
native aborts and failures before the preload runs may leave only an incomplete
startup record or no record. No exit code is invented in those cases.

If `finalize` fails, `recovery-failure.json` retains the failed phase, bounded
numeric Luna/client codes, recognized service/method/permission categories and
safe startup observations. A previous unchanged startup record is marked stale.

The optional `startup_milestone` records startup progress.
`status-registered` means the local handler registration returned,
`status-requested` means the callback was entered, and
`status-response-returned` means the local response call returned. The field
is exported only for a fresh process record or a milestone that advanced during
finalization. It may be absent on older builds, a previously active service or
failed diagnostic I/O. A local response call does not prove delivery to Luna's
client or authorise recovery. No request payloads or response contents are saved.

Luna stdout and stderr are drained with a combined 64-KiB limit; raw RPC text is
not exported. No readiness proof, Home activation or automatic retry is added.

The cytv installer reads this data after a definite failed Root install and adds
allowlisted `root_recovery` fields to that failed attempt's saved diagnostic
report. A per-install `CYTV_ROOT_INSTALL_ATTEMPT` token must match the retained
report; earlier failures cannot be attached to a later attempt. The token is not
exported. Failed/malformed diagnostic reads preserve the original install error.
The manual SSH bundle retains the two private files on the TV; its nonzero exit
alone is not a diagnosis. Review private exception text locally before sharing;
never publish the full file without redaction. Preserve deployment journals,
LS2 snapshots and retained drivers; do not overwrite an older installed driver
to retrofit these diagnostics or rerun provisioning merely to collect a log.

The OLED Flex 42LX3Q9LA / webOS 11.2.0 startup failure is still unresolved. The
firmware bootstrap argument contract and effective LS2 registrations need device
evidence; this change does not implement the report's unconfirmed manifests.d
hypothesis. No hardware, standby or cold-boot acceptance is claimed.

Packaging at freeze: bump/rebuild Root and cytv, synchronize metadata and rebuild
all desktop/console/Android payloads. The new private service file also changes
the generated Root infrastructure and System Updater inventory. Version/rebuild
the supervisor/bootstrap and validate its migration or explicit computer
rebootstrap before shipping; an old pinned inventory cannot accept the new path.
Existing failed installations and rollback baselines must remain recoverable.
Component versions and the release candidate inventory are unchanged here.


## Standalone update verification and lost receipts (#1278)

After the registration scan, Root Updater verifies the recovery service with
an empty `status` request. A concurrent request can produce `Recovery busy`
before the handler runs. Only this read may retry a negative reply from the
Root service with that exact message and either no code (older service) or
`concurrent-status-read`. The handler allows a status child to run for 30
seconds. After waits of 250 ms, 500 ms, 1 s and 2 s, poll at most seven more
times at 4 s intervals. All 12 probes share the original 45-second budget.
A positive reply must still confirm Root.
Existing pinned updater code needs an updater deployment to gain this behavior.

When a status rejection triggers automatic rollback, the transaction keeps
`candidateStatusFailure` with the candidate phase and a bounded reason
(`busy`, `permission-denied`, `service-missing`, `method-missing` or
`negative-reply`). It is diagnostic only. A later rollback error can replace
`error` without erasing that observation. Older journals lack this field.
A later desktop recovery report cannot reconstruct the original reply.

Desktop `recover-root-update` distinguishes a missing rollback result even
when a normal OTA has no desktop recovery archive. Under the exclusive worker
lock, a recorded rollback submission without a terminal receipt can still be
in `rolling-back` before boot reconciliation changes it to `recovery-required`.
Both states report the same unknown outcome. Live polling continues to wait
while the worker can still record the receipt. Once the recovery submission
is reserved, a lost installer observation is reported as an unknown install
outcome on the first attempt. Neither condition permits another submission.
Retain the transaction and inspect the original installer evidence. Manual app
launch and a working LG Home cannot establish the package outcome.

## Current source delivery

The paragraph above retains its original 1.3.0 implementation/freeze context.
Current component versions are in [1.4.0 release notes](../docs/RELEASE-1.4.0.md);
use the [release flow](../docs/RELEASE-FLOW.md) for packaging.
See [current runtime contract](runtime/README.md), [source bundles](package/README.md),
[original-supervisor OTA compatibility](../docs/development/ROOT-OTA-13-COMPATIBILITY.md)
and [Homebrew private DATA authority](../docs/development/HOMEBREW-INSTALL-ACCEPTANCE.md#cold-boot-data-authority-correction).


## Home Chooser mode (#997)

Optional Root mode in which the separate Homebrew app Home Chooser
(`org.webosbrew.homechooser`) owns the Home button. Root installs as usual, but
Change Home is never enabled: no Home guardian, broker lease or CYTV key filter.
Root Home declares `appCategory: ["home"]` for discovery.

For the private Homebrew integration build, add `--home-chooser` to
`root-edition/build.py --single-tile` in the offline candidate procedure.
Open Home Chooser once before installing Home. The build adds the
`org.webosbrew.homechooser.applications` permission to the nested Home app,
keeps both application ACGs and checks the package against the release flag.
The ordinary build omits this permission because some TVs reject installation
until Home Chooser has registered it. A chooser-only payload cannot submit a
local activation, including after preparing Python.

The adapter checks root, permission and API level 2 or later before reading
`listApps`, `listInputs` and ordered batches of up to 64 `getIcons` items.
It can display the grid before the owner selects Home. A snapshot seeds an
untouched grid in memory. It never authorizes pruning a saved layout.
The tile skips privileged inventory capture for this variant. The launcher
uses no private catalog fallback and never requests Home selection itself.
See the [offline evidence and remaining TV cases](../docs/development/HOMEBREW-INSTALL-ACCEPTANCE.md#home-chooser-integration).

Paths:

- Desktop/console/Android: an interactive Root install or reinstallation reads
  whether Home Chooser is installed. Only then it shows a separate step, **How
  should the Home button work?**, with **CYTV Home Replace** (default, standard
  Change Home setup) and **Home Chooser Home Replace**. A reinstallation reads
  `external-home.json` first: with a valid record, Home Chooser Home Replace is
  the default and `--yes` keeps it. Without a record the default stays CYTV Home
  Replace. If the record or, with a record, the Home Chooser state cannot be
  read, the step is shown even with `--yes` unless Home Chooser is confirmed
  absent. The installer uses its selected Python to read only a regular,
  root-owned record in the protected state directory. Empty, unsafe and
  malformed records require a choice. Only desktop reinstallation saves
  the answer before removal in the host removal receipt
  (`root_reinstall_home`: `cytv` or `home-chooser`); continuing after verified
  removal uses the saved answer without asking again and refuses a different
  `--home-manager`. A continuation without a saved answer shows the step.
  Without Home Chooser, or when the read-only probe cannot tell and no
  mode is recorded, there is no step and no install prompt. `--home-manager home-chooser` selects
  the mode without a prompt; it is bound before the install paths branch, so it
  also applies to replacing an unfinished `activate-root` receipt and to the
  continuation after verified cleanup. With the option a missing Home Chooser is
  an unmet prerequisite (`home-chooser-missing`); there is no fallback to Change
  Home. The fresh single-tile handoff rejects the option: the TV review screen
  owns the choice. Legacy and C1 native-gate installs skip `activate_root` and
  record the mode instead (`cytv/home_chooser.py`).
- Homebrew Root Setup uses Home Chooser whenever installed and offers
  direct activation only when Chooser is absent. An unknown state blocks
  activation. Returning from Chooser never submits an installation. The
  driver checks again before activation. A Homebrew setup marker keeps
  this policy across boots, including old markers with a saved CYTV choice.
  Chooser-only payloads still require Chooser. Restore CYTV routing before
  switching to a different launcher.
- Recording (tile worker): inside the product lease at the `readback` stage,
  before completion and before `retire_staging()` removes the staged payload.
  `record_external_home()` checks the staged runtime binding, runs
  `runtime/cli.py external-home home-chooser` and reads `status` back
  (`external_home`, `persistent_enable_available: false`, routing not enabled).
  Only then is the request `complete`. A failure leaves the request at
  `readback` with a non-terminal lease and the staging retained; the ordinary
  final-readback continuation (`--resume --final-readback-only`) records again.
  The driver passes its operation ID (`external-home home-chooser <id>`). While
  the product mutex is held the runtime accepts the call only if
  `operation.json` is that operation's unfinished `product` journal at stage
  `readback` and its `request-<id>.json` carries the same lease, stage
  `readback` and `home_manager: home-chooser`. A matching retry stays
  idempotent; a different request or one without an ID is refused. A failed
  recording leaves the request `recovery_required`; after the continuation has
  verified the original request and lease it checkpoints `pending`/`readback`
  again before it retries the write.
- Recording (host): after packages are verified, an existing No-root Home Helper
  is stopped and verified idle (`stop_root_helper_for_activation`, never
  `enable`); then the mode is recorded and read back, and only then is the
  pending receipt finished. A resumed setup with `home_manager` repeats both.
- Recording is refused unless Clean Your TV routes nothing: recovery integrity
  verified; stock Home effective (`sam_home`, default and idle profiles); either
  never activated (no trial journal, no guardian, intent `None`) or explicitly
  off (guardian inactive, intent disabled). C1: stock proof, no own mount, no
  healthy filter, no guardian, intent disabled. A legacy bounded trial with
  `profile-trial.json` and a live guardian is refused.
- Admission on desktop, console and Android (#875). When all nonstandard
  KeyFilters point to existing files under the Home Chooser directory, setup
  checks for the installed app and asks the owner to select LG Home before
  proceeding. In [Home Chooser 0.3.0](https://github.com/webosbrew/home-chooser/blob/v0.3.0/app/src/views/useHomeChooser.js#L241-L254)
  this restores the stock list and removes the Home key hook. Several handlers
  can share [one generated script](https://github.com/webosbrew/home-chooser/blob/v0.3.0/service/src/homekey.c#L418-L427).
  Wait for both the state directory and Home mount to disappear, then repeat
  full admission, including any verified-removal check. A mixed chain, missing
  target or failed recheck stops setup. The generic takeover action cannot
  replace these filters. Home Chooser mode also requires the app and checks
  the choice file and Home mount during normal admission.
- Physical Home check: after installation, the host compares Home Chooser's
  [stored app ID](https://github.com/webosbrew/home-chooser/blob/v0.3.0/service/src/policy.c)
  with `com.cleanyourtv.root.preview` (display title **Clean Your TV Home**).
  Only a boolean leaves the TV. The desktop worker polls while waiting, then
  offers another check after 60 attempts. Console checks are user-triggered.
  **Later**, cancellation and unavailable readback preserve the verified install
  and leave Home untested. Only the owner can confirm a physical press.
  Non-interactive runs only print the selection hint.
- Removal: unchanged and sends no extra TV command. The Root removal
  confirmation of `cytv uninstall` always shows a static reminder to select LG
  Home in Home Chooser first. The Homebrew tile shows a reminder on its removal
  confirmation screen while its earlier read-only inspection saw another
  launcher selected.

New persistent state:

- TV setup writes `homebrew-setup.json` in the private Root state to retain the
  installer policy after Restore revokes temporary approval. The existing
  activation token also identifies older TV setups while it is present.
- TV: `/var/lib/clean-your-tv-root/external-home.json` (`0600`, root,
  `{"schema":1,"manager":"home-chooser"}`), written by
  `runtime/cli.py external-home home-chooser` only under the conditions above.
  It lives in the Root state directory and is removed with it by normal
  removal.
- Host: the pending install receipt carries `home_manager`, so a resumed setup
  records the mode instead of activating. A desktop Root reinstall's removal receipt
  carries `root_reinstall_home` with the choice made before removal. The Homebrew submission and request
  records carry the same field; the request result carries `external_home`.

Runtime enforcement (defense in depth): while the record exists, `enable`,
`setup-enable`, `intent-trial`, `confirm`, `trial` and `emergency-trial` are
refused before any routing change; `boot`, `restore` and `status` still work.
An unreadable or unsafe record fails closed. `status` reports `external_home`
and disables persistent activation while the record exists. If Home Chooser
appears later on a TV-managed installation, status instead reports
`home_chooser_detected` and blocks new activations without forging the record.
On standard profile boot, recovery revokes pending resume when routing state
exists. It never writes Home Chooser's selection. Desktop setups without either
TV policy or the external record retain their existing explicit choice.

C1 status: on webOS 6-9 Home Chooser bind-mounts its own gate over
`/usr/bin/com.webos.app.home` while a launcher is selected. The native stock
proof then fails and the backend derives `intent.phase = recovering`. With the
record present, no own mount, no installed or active CYTV filter, no healthy
routing, no guardian, intent not enabled and Home Chooser's own gate verified,
`status` reports `phase: disabled` with `external_home_active: true`, so
Settings does not poll a CYTV recovery. The gate counts only if every mount at
that path has Home Chooser's staged copy (`.../homechooser-runtime/home-gate`,
or `.../home-gate/homechooser-home-gate` as Home Chooser 0.3.0 mounts it) as its
bind root on the device of the root-owned `/tmp/homechooser-runtime`,
the same match Home Chooser uses; an unrelated mount there does not. Any own
routing keeps the original recovery reporting.

C1 boot: `runtime/cli.py boot` checks the same projection first. With the
record present, no interrupted CYTV activation (`c1-keyfilter/pending.json`)
and the verified gate, it returns that status and does not run the backend's
restore, which would otherwise record `recovering` and fail with "Home identity
changed". Residual CYTV routing (leftover filter, guardian) or an unverified
gate still runs the ordinary boot recovery. Both paths then reapply saved
domain blocking on a normal startup; with the verified gate, boot waits for the
normal-start marker itself because the backend's boot did not run.

`cytv doctor`: `Installer.root_external_home_owned()` accepts this verified
external ownership as a diagnostic state on C1. It is not stock proof; host
operations that need LG Home still require `root_setup_inactive()`.

Homebrew tile: a verified completed Home Chooser install (`home_manager` and
`result.external_home`) retires the saved request, as a finished activation
does. The receipt can outlive Root, so the tile remembers the Root edition for
daily launch only when the current inspection confirms the installation. While
the record exists and another launcher is selected in Home Chooser, the installed
screen offers **Check status** instead of **Restore LG Home**: only Home Chooser
can bring LG Home back then.

For reinstallation after LG Home is reselected, the Homebrew edition
reader recognizes an explicit null override with stock profiles, supported
idle Home and an installed Chooser with no selection. The coordinator verifies
the launcher gate as well. Only a pending product request bound to Home
Chooser can initialize this null override through the existing one-shot LG
Home setup journal. An unrelated or inactive request cannot authorize it.

Home Chooser can clear the settings service's `defaultApps.home` override
to explicit JSON null. Removal requires an installed Chooser with no
selected launcher or gate, no local routing evidence and LG Home in both
the default and idle profiles. A managed Root installation uses the
external manager receipt (`chooser-stock`). Without that receipt, the
installer requires the independent stock-profile checks, including a
verified handoff for a No-root successor and an empty routing backup
(`chooser-profiles`). Retries and final cleanup recheck the recorded
route before reporting success. A missing key follows the existing
stock-profile rules. Removal never writes a replacement Home setting.

For the non-compositor Chooser setup, restoring the service files alone
can leave optional feature APIs attached to the SDK manifest. Before checking
live control grants, removal validates the manifest against its original
layout, the saved permission receipts and the current API files. It detaches
only those entries, refreshes registration and still requires live rollback
verification. An interrupted attempt can resume from the baseline manifest.

Root Home (also with `intent: null` on a never-activated legacy install, where
the status line reads "Home opens the launcher selected in Home Chooser."):
**Open LG Home** becomes **Restore LG Home in Home Chooser** with the hint
"Select LG Home in Home Chooser."; it launches Home Chooser, where the owner
selects LG Home. The Root Home window stays open behind that side panel: with an
empty foreground the TV would start the selected Home again and close the panel.
Until a valid status reply identifies the manager, the visit button is disabled.
There is no queued launch. Back remains available. In Home Chooser mode the
status line identifies the manager. Change Home and its startup controls are
hidden and skipped during navigation, including during a status refresh.
The visible restore button opens Home Chooser without changing the selection.

The installer runs the optional selection read through the Python interpreter
already chosen for setup. Settings reads the manager before startup sources,
skips them for Home Chooser, and retries a busy status every 500 ms up to
12 times. Opening the side panel does not trigger an immediate status refresh.

For a standard Root installation with the Home Chooser record, removal checks
the rolled-back LS2 snapshot and live registration while the preview is still
installed, including after a controls-restored checkpoint. Compositor packages
require an exact missing-service reply for the retired lease alias. Other
packages require permission readback without residual private controller grants.
A failed check stops before package removal. A lost preview removal reply
preserves the rollback evidence for retry.

The [A1 reinstall report](https://github.com/Razdva122/clean-your-tv-lg-webos/pull/1085#issuecomment-7717063168)
on Windows feedback build 1.34.1095 recorded an ls-hubd SIGSEGV during package
removal. After restart the package was absent and continuation succeeded.
The [OLED48A19LA 03.53.45 LS2 replay](../docs/history/2026-12-19-issue997-a1-removal.md)
showed that one scan after restoring the modeled registration retired the
lease alias on the factory W21U hub. The same removal attempt uses that scan
only for the matching snapshot and still checks live absence. A new attempt
after controls were restored requests a fresh scan for the compositor package.
The earlier A1 restart predates the redundant scan. Its cause remains unknown.

Verification: host tests only (`tests/cytv/test_home_chooser.py`,
`tests/cytv/test_root_reinstallation.py`,
`root-edition/tests/test_external_home.py`,
`root-edition/tests/test_install_home_chooser.py`,
`root-edition/ui/test-settings-home-chooser.cjs`, Homebrew `bridge.cjs`/`ui.cjs`).
On one OLED A1 (webOS 6.5.3, Home Chooser 0.3.0) a development build without the
0.3.0 mount path, open window and early press handling above showed that physical
Home opens the selected launcher, and the faults these three points address.
The [subsequent A1 test](https://github.com/Razdva122/clean-your-tv-lg-webos/pull/1085#issuecomment-7680300428)
confirmed the panel and Home behavior. The selection, Settings and removal
follow-ups above still need device confirmation. Cold boot remains unverified.
