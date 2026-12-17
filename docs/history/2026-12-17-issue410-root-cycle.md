# W17M Root Beta installation and removal

The [owner's read-only result](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/410#issuecomment-7777683351)
on the LG 60UJ6050-UA (06.10.55, SDK 3.9.0, Node 0.12.2, remote unknown)
matches the TV's `controls-restored` record. Neither a preview nor a support
stage receipt was present. The original Linux x64 CLI 0.28.0 installation
retained Root Beta 0.30.0. The later status check used the preliminary
0.28.10 CLI. [Reported mode 777](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/410#issuecomment-7778367366)
supports the unsafe scratch directory reproduction. It cannot identify the
exact exception in the old run. No removal submission was recorded.
See the [earlier replay](2026-12-15-issue410-root-lifecycle.md).

## Reproduction

Re-extracted the [factory image with the recorded pins](2026-11-20-embedded-home-adapter.md).
Verified the ZIP, EPK, compositor and installer digests. LG signature
authenticity was not independently established. Ran a network-isolated ARM
QEMU system guest with Cortex-A15, Linux 6.1, read-only W17M partitions,
disposable ext4 developer storage and a root-owned 0777 ramfs at `/tmp`.
The guest used factory LS2, Node, appinstalld, SAM, WebAppMgr, notification
manager, DB8 and Activity Manager. The local development bundle was Root
Beta 0.0.1 with the shared native guardian and pinned ARM Python 3.13.17.
No owner files, credentials or live TV connection were used.

| Check | Observation |
| --- | --- |
| Scratch selection | Factory stat returned `0 41ff` and `858458f6`. Factory Node created the private product directory with mode 0700. Refuse an untrusted parent. Preserve the journal and request a cold restart to clear an existing volatile upload or boot marker. Never change the permissions of `/tmp`. |
| Package install | The daemon ran as root and read a private 0600 IPK. The request and independent status subscriptions both returned 35, 37 and 30 with the same fresh path and without a client field. Both installs verified all 166 payload files. |
| Package removal | The earlier guest stalled at 44 with no files and a busy installer. Starting factory notificationmgr allowed the toast close and DB8 cleanup to finish. The real removal returned 31, the installer became idle, the SAM entry disappeared and all three package paths were absent. This identifies a missing dependency of the guest. The reporter did not observe a 44 timeout. |
| Recovery service | Unnamed and modern named calls were denied. The factory private client role names `com.palm.lunasend`. The app's own registration restricts this client to status, restore, its boot callback and read-only adapter status. The lease and Home handlers still require compositor identities. No factory role was edited. |
| Recovery readiness | The embedded status path previously required the manifest that finalize publishes only after status and registration succeed. Pending status now reports integrity unverified. Activation still requires the complete proof. |
| Activity registration | The creator must be allowed to invoke its callback. The factory service canonicalizes the two method schemes to `palm://`. The exact creator, name, callback, trigger, parameters and type flags must match the private receipt. |

The fresh install protocol binds a single submission to a cryptographically
random private path, two live subscriptions, a positive acknowledgement,
matching ordered events and byte-for-byte package readback. A path is not a
caller identity. The desktop and device must agree on the embedded backend
and receipt contract. The original unbound submission remains unresolved
until explicit cleanup. Never replay it, synthesize a client, accept an app
listing as completion or reuse this contract for an updater.

The first coordinator installation returned verified completion with Home
unchanged. The paired receipt, application, private recovery manifest, startup
hook and Activity Manager registration were present. The adapter reported
detached as expected. Removal of that unlaunched app reproduced the no-code
SAM reply even after successful setup. Require the exact completed lease,
original request, current descriptor, paired receipt, idle package service,
SAM and WAM readback and a new boot before accepting this case. Keep the
original interrupted-install checks separate.

The next guest boot reached `controls-restored` and exposed an import of the
Root runtime from the isolated updater directory. Its installed coordinator
contains no such module. Use the already restored descriptor and matching
backup to select the same live alias probe. Do not execute retained code or
skip the restored LS2 snapshot. This reproduction involved a provisioned
app and does not establish which exception occurred on the owner's TV.

With the same environment as the desktop installer, the coordinator on the
persisted disk removed the package and retired the startup hook and activity.
An earlier direct lab invocation had omitted the inherited bytecode setting.
The inventory rejected 34 unexpected cache files. The retry started from
the preceding snapshot with the installer's environment and the same strict
inventory. It checked the original 4,525 files before handing cleanup to
factory Node. After the volatile session disappeared on reboot, the native
lock helper and Node returned `verified-clean` with current and private
cleanup both confirmed. No installer staging directories remained.

On the same disk a new native request named the verified clean predecessor,
obtained a different lease and completed. A second paired 35, 37, 30 receipt
and 166 verified files preceded the startup hook and new activity. SAM listed
the app and the installer was idle. The installed Python launcher returned
successful status with verified recovery integrity. The host accepted the
live stock proof with Home disabled, no active routing and no guardian PID.
The host regression separately resumes a saved `controls-restored` record
with the original removal selectors and a prior volatile support path.

## Interrupted installation replay

On a separate fresh disk, use the 1.34.0 observer and completion matcher
from `676869aa` with the development package and the same factory services.
SAM registered the app. After 120 seconds the original observer had no
matched terminal. The coordinator retained `root-deploy` and the deploy
record remained at `install-submitting` with Home unchanged.

Start explicit removal, restart at the pending preview check and interrupt
the next run immediately after the durable controls checkpoint. Model the
unrecorded upload with an empty private product directory under the same
nonsticky ramfs. The unmodified passive probe returned all five fields of
the public result, including regular locks and an unrecorded support path.
The original store walk raised `ValueError` on the unsafe ancestor.
This reproduces one explanation for the old failure.

The first restart response also carried the older cleanup error, which
the CLI handled before the restart instructions. The corrected coordinator
returned only the current restart request as actionable, preserving the
older diagnostic and the byte-identical saved removal journal. The package
and untrusted scratch directory were both still present before the reboot.

## Limits

The service tests model the Upstart job and display, device identity and
remote hardware. Factory EIM started but did not answer the input inventory
in the guest. The subsequent runs model an empty hardware input list.
The compositor task used for process readback is suspended.
The [earlier QML test](2026-11-20-embedded-home-adapter.md) separately covers
controller death. Physical Home, emergency input, graphics, focus, sound,
standby, cold power, OTA and rollback on the owner's TV remain unverified.
