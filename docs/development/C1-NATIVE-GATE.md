# Experimental compositor Home routing

<a id="unpublished-capability-based-compositor-admission-364"></a>

## Experimental capability-based compositor admission (#364)

The installer extends the existing mount-free protocol to capability-admitted
Qt TVs with a stock ARM32 native Home. Model names and
SDK numbers are recorded observations, not an allowlist;
55NANO77SRA / SDK 9.2.2 / firmware 23.25.55 is the motivating report, not hardware
acceptance. This experimental path is packaged in published releases from v1.11.0; target-TV physical compatibility remains unverified.

Fresh experimental installations select schema3 for stock native Home or schema4
for verified embedded Home. C1 uses the same capability checks as other TVs.
Model, firmware and SDK identify the observed environment for re-enable checks.
Only an explicitly absent System Profile permits either experimental route.

Shared sources use the compositor Home name. The build preserves the installed
module and filter paths, backend ID, state locations and lease methods.
Existing schema1 mount recovery and schema2 C1 identity and recovery formats
remain supported. Restore stays independent of re-admission. The common installer
requires `admission_schema:3` and a mount-free release with
`compositor_admission:3`.

<a id="shared-root-runtime-variants-unpublished-beta-packaging"></a>

### Shared Root runtime variants

The common installer selects the Root package for Node.js 8+ or exactly
0.12.2. The latter requires explicit interactive confirmation. Both builds use
the same host selector, device admission, Python backend, QML filter and native
guardian source. The guardian is compiled once and reused. The QML filter
remains byte-identical, without Node compatibility shims. On 0.12.2, schema 4
also requires the [private package receipt](TV-DEVELOPMENT.md#w17p-root-beta-package-completion).
All compositor variants remain fresh-install only with signed product updates
disabled on both the TV and computer.

Successful Home profile reads retain the normal profile backend. Only the exact
absent-System-Profile reply permits alternative admission; permission errors,
timeouts and malformed replies never authorize it. The two runtime bundles
cannot be substituted for each other. The host-only legacy prototype and old
mount backend remain excluded from the 0.12.2 build. Schema3 admission
now uses capabilities at every boundary (host preflight, device selection and
lease broker), without a numeric SDK floor. Schema2 retains its historical C1
identity rule. ARM32, input, ownership and foreign-state checks remain required.
A synthetic SDK 3.9.0/native-Home fixture passes; the actual #410 TV has not passed
those checks and no fix for that report is established.

The vendor filter files must resolve inside the protected vendor KeyFilters tree;
the common `/usr/lib/qt5` alias is accepted without writing through it. The live
filter verifies its Qt key/policy, timer, Luna and application-manager APIs before
subscribing. Missing APIs leave Home with LG and prevent guardian activation.

### Emergency input channels

The ARM32 observer opens the exact `LGE M-RCU - Builtin [0]` and `LGE RCU`
channels read-only when present. At least one is required. Each observed name
must be unique and its opened character-device descriptor must advertise Home
(773) and Back (412). ABI, nonblocking/no-follow opens and capability checks
apply to both channels. An inaccessible, ambiguous or incompatible channel
refuses admission.

When only one channel is present, the observer checks for the other every
half second. It keeps the original descriptor, queued events and any partial
gesture while adding a validated, released channel. A failed validation
reports input loss. The guardian still checks deadlines at its 20 ms poll
interval. It reads at most one available frame per channel per pass and
rewrites the health file only when the timestamps or routing mode change
or the file needs to be republished.

Each channel has its own triple-Home state. Events from different channels and
different device instances cannot combine into a gesture. Held keys on either
channel prevent readiness. Loss of either previously validated channel enters
the existing input-loss protocol. A rescan must recover every previously
observed name, validate capabilities and key release, and process fresh events
before renewing health. A remaining M-RCU device cannot substitute for a missing
IR device. Existing guardian acknowledgement, Stop and explicit Enable rules
still apply.

The [UP750 report](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/315#issuecomment-7262206559)
observed Home press/release only on IR. Offline pipe and ioctl fixtures exercise
this topology, loss, reconnection and gestures. Physical UP750 emergency recovery
and Home routing still require device acceptance.

### W18H embedded ribbon

The W18H embedded ribbon on firmware 05.50.70 uses the stock KeyFilters
loader with a volatile configd transaction. The first implementation binds the
exact factory compositor, loader, system-key handler and configd bytes to the
offline evidence. Its filter acquires Home only after the existing native guard
and the named stock KeyFilters client establish the lease. Off removes the
owned entry and verifies the stock chain. Automatic Home return, boot rearm and
OTA remain unavailable for this path. [W18H verification](../history/2026-12-05-issue964-root-home.md#volatile-keyfilters-adapter)

### Root Doctor input observation

During a fresh Root Doctor preflight, the installer uses the existing TV Python
to open input devices read-only and query their names. For exactly one
`LGE M-RCU - Builtin [0]`, it queries the advertised Home (773) and Back (412)
bits on that same descriptor. It skips a stale character node only when the
open returns `ENXIO` and sysfs confirms there is no registered device. The
saved report records `tv.root_mrcu_probe`
with state `unique` and boolean `home` and `back` fields. Other states are
`missing`, `ambiguous` and `unavailable`. An absent field means no observation
was recorded. The probe reads no events and requires no keypress or deployment.
Device admission and physical emergency-stop acceptance are separate checks.

### Stock executable ownership

The host preflight, schema2/3 compositor reader and native guardian accept a
stock Home executable up to 16 MiB. UID 0 remains the ordinary owner. Any
non-root owner requires SquashFS. The device reader and guardian also require its
opened descriptor's filesystem to be read-only. The reader runs the existing
`stat -f -c %t` utility against its inherited `/proc/self/fd` descriptor, with a
five-second deadline. Missing/unknown filesystem evidence refuses admission.
A read-only bind mount of a writable filesystem does not qualify.

This exception applies only to the fixed stock executable. Private runtime,
state, recovery files and their generic secure reader retain their original
ownership rules. Trusted ancestors, no symlink, one link, executable/nonwritable
mode, stable full-file read, SHA-256 and pinned device/inode/size/mtime remain
required, alongside the independent stock manifest, mount, vendor-filter,
System Profile and emergency-input checks. Legacy schema1 executable-mount
admission is unchanged. No system file is chowned, chmodded or rewritten.

Rebuild the common computer/Android installer and ordinary/Beta Root support
bundles with the matching runtime and guardian. For historical device evidence
and limits, see the [initial UID 1001 investigation](../history/2026-11-10-issue454-stock-home-admission.md).

A configured KeyFilters field alone does not prove compatibility. The existing
guardian authenticates `/usr/bin/com.webos.app.home` and returns to LG by launching
that native application. This schema2/3 native-Home path refuses firmware with
an in-compositor ribbon, a web/Flutter Home or no native executable. The separate
[embedded LG Home adapter](EMBEDDED-HOME.md) reuses the shared leases and guardian
with schema4 when the compositor exposes the required entry-file and stock-policy
capabilities; it does not relax the native-Home path's admission checks.
Glasshouse uses a different recovery
mechanism for its standalone/ribbon mode: it clears its Home mapping and injects
a 100 ms key press after a delay; its source also records a B8 HDMI regression
when forcibly closing the foreground app. That mechanism is not part of this
native-Home backend. See the [pinned implementation](https://github.com/rorygallagher2024/glasshouse/blob/0d5007aac997d23d2405cfe4f7aad42a1685bb1f/server/lib/home.js#L1335).

The same fresh-install, emergency-stop, explicit re-enable, restore and disabled
OTA rules apply to both runtime variants. They share the same LS2 caller policy.
Host tests are not physical TV acceptance.

Before device installation reservation and before activation, admission checks
the observed model/firmware/SDK, native ARM32 Home, 32-bit interpreter/input ABI,
protected stock native app manifest, vendor Qt Home-filter chain/scripts and
independent read-only emergency channel. System Profile must explicitly report
its exact absent-service reply. Permission denials, unknown replies, C++
compositor generations, Home-covering mounts, known other Home integration state
and nonvendor filters refuse this path. An existing Home binding in Input Hook
also refuses admission; that configuration is only read and is never exported or
modified. No foreign integration is removed or repaired. A remote product
name alone is insufficient: each observed emergency channel must advertise Home and Back.

Schema3 configd writes use `volatile:true`; exact readback is mandatory. The
durable inverse precedes writes, and failure retains the transaction. Restore
first stops native routing and retires the lifecycle controller, then reconciles
only the owned filter against the current chain, preserving other entries and
metadata. Controller records include a boot UUID, so previous-boot PIDs are never
followed or signaled. Changed native Home identity permits owned-filter removal
after confirmed retirement, but retains disabled recovery state and refuses to
claim stock proof or delete evidence.
If configd resets the volatile filter, the lifecycle controller stops its lease
and cancels return; it never automatically reinstalls the filter.

### C3 with no Settings Home override

The candidate checks the return route on OLED55C37LA, firmware 23.20.54,
SDK 9.2.1, before reserving a fresh Root deployment, before enabling Home
and after retiring the owned filter. The desktop connection check reports
the bulk and single-key Settings observations and the destination under
`tv.root_c3_home`. Only fixed categories are exported. The TV checks the
protected files independently.

The [factory replay for #133](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/133#issuecomment-7192861173)
identified a direct LG Home launch. If both Settings requests return valid
`defaultApps` objects without a `home` key, the device requires the matching
native Home size, the live 18 filters in factory order and the exact factory
system-key script digest. An explicit foreign value, a null value, a failed
read or changed handler cannot use that path. CYTV does not write Settings.
This recovery proof alone only permits the current session. For automatic
continuation the candidate also pins the SHA-256 of the native executable
and the complete ordered filter list from W23O build 2604. The list uses
compact JSON with sorted object keys. Enable checks the handler again before
installing the volatile filter. Changes to both the base and live list cannot
grant boot authority.

On successful persistent activation the private `c1-keyfilter/c3-home-resume`
receipt binds the route (explicit LG or direct handler) to the active token
and startup session. A previous receipt alone has no authority. The intent
format stays compatible with older recovery tools. A C3 installation without
a matching receipt needs one explicit Enable on the updated TV runtime.
Switching between explicit LG and the direct handler during boot also
requires explicit Enable.

After the normal startup marker, the C3 callback allows up to eight seconds
for an absent remote to appear. It waits outside the operation lock and
checks the intent again under lock. Existing startup, failsafe, shutdown,
retirement and emergency input requirements still apply. The previous grant
is consumed before the new filter transaction. A successful activation
rotates the token and session. A duplicate callback does not repeat activation.
Manual Off, triple Home or lost input veto automatic continuation. The user
can explicitly enable Home control again after a verified return to LG.
During manual activation the persistent input observer allows one extra
750 ms interval to release a lone Enter or OK key. New Home activity cancels
activation, and input health still requires all keys released.

Recovery rechecks the native identity, environment, chain and stopped guardian.
A failed readback leaves the intent recovering. Removal still needs the
original inverse, live compositor checks, package absence and private cleanup.
The [device report](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/133#issuecomment-7674665012)
covers a connection check on an already clean TV. The owner later confirmed
[physical Home and loss of routing after a power cut](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/133#issuecomment-7701126541)
and [manual reactivation](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/133#issuecomment-7708665629).
[Remote power-on and a subsequent triple press](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/133#issuecomment-7711011766)
are separate observations. The owner saw delayed recovery on normal power-on
and could not re-enable after the three presses. The exact input failure and
the behavior of the new code on this TV remain unverified.

The [next setup report](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/133#issuecomment-7695524894)
stopped before activation. A boot restore can expose a stopped guardian
while the C3 destination check is still running. Setup briefly polls status
for that same attempt. An unverified native identity also produces this
observation and must still block activation.

For a completed native install after cleanup, **Review recovery options**
can check the original operation. A matching terminal record only authorizes
inspection. Fresh support checks the saved hashes, package, recovery files,
registration, inactive guardian and factory route under the operation locks.
After confirmation it checks the same attempt again before finishing an
interrupted readback. The installed runtime must independently report stock
routing before normal activation. No package is resubmitted. The report field
`tv.root_c3_setup` identifies the check without file names or attempt IDs.

The [December 27 reinstall](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/133#issuecomment-8117371490)
reached a completed product operation with stock routing still unverified.
Polling during delivery cannot resolve an existing host receipt at setup.
Across desktop builds with the same Root package ID, **Continue Root
reinstallation** can enter the same recovery review for a saved native setup
after cleanup. The original host key,
operation and package hashes remain pinned. A missing terminal observation
or changed receipt stops review. This path cannot continue removal, install a
replacement payload or reconcile a pending Root Updater submission.
The clean Desktop build rewrites the passive reader to expect
`click.cytv.root.home`. A completed `com.cleanyourtv.root.preview` receipt
from the older installer can only direct the owner back to the original
installer for review. It cannot authorize staging or activation in the new
build. The offline replay models the terminal response. The live package and Home
checks for this interrupted installation remain outstanding.

### webOS 6 without a defaultApps setting

On schema 3, some webOS 6 systems have no System Profile service and
return an undefined-key error for `general/defaultApps`. The candidate
distinguishes LG's exact database-miss reply from a permissions error.
Both the bulk and single-key reads must agree. For this path, the entire
live filter chain must match the protected factory list, and the system
key handler must match a W21 script verified to launch LG Home directly.
If any proof is missing, a generic manual activation can still work for
the current session. A denied read never grants automatic continuation.

Enable rechecks the route before the volatile filter write. The private
`c1-keyfilter/w21-home-resume` receipt binds the active token and session
to either explicit LG settings or a digest of native Home, the ordered
filter chain and the verified handler. The next boot needs the same proof,
a new normal session and successful retirement of the previous guardian.
Off and emergency stops still veto continuation. Recovery checks the LG
destination after removing the owned filter. No Settings value is written.
See the [#440 evidence and device limits](../history/2026-11-20-issue440-stock-home-overlay.md).

#### C1 cold starts

In the development build, a fresh schema 3 installation on a recognized
webOS 6 C1 can wait up to eight seconds for the remote before consuming its
previous authorization. The wait starts after the normal boot marker. It
allows a missing input or a device node that vanished during discovery.
An ambiguous remote, permission failure or other I/O error ends the attempt.
The wait runs outside the operation lock so Off can win. Admission checks
the session, marker, stock route and input again before enabling control.
The separate first-screen policy still decides whether to open the UI.

The [C1 boot replay](../history/2026-12-17-c1-boot-g6-shortcuts.md)
also covers direct deployment without Root Updater. The startup guard
requires the matching completed private installation. A retained schema 2
installation still restores the original LG route. Reinstalling after
restoring LG Home requires explicit confirmation and removes preferences.

### webOS 5 ribbon

On LG 65NANO913NA with firmware 04.64.00 and SDK 5.6.2, an explicit Enable
can authorize one rearm after a verified normal startup. The active intent
records the existing volatile startup session alongside the kernel boot ID.
The boot callback requires a new session, the normal startup marker, no
Homebrew failsafe, no pending filter write, a clean vendor chain and native
retirement of the preceding guardian. The preceding guardian can retire
without a latch after abrupt power loss or with a normal-shutdown latch
after systemd confirms that the system is stopping. Other stop reasons
veto continuation. The callback consumes the previous authorization
before starting a new guarded activation. The filter remains volatile. Any refusal or activation failure takes the boot path back
to stock routing without requesting a foreground app change. Explicit Off
and native safety stops require another explicit Enable. An older intent with
no startup session grants no automatic rearm. The C3 direct-handler proof
above does not apply to this ribbon.

On this firmware the factory short-Home handler follows the Settings Service
`general/defaultApps.home` value. Enable and automatic rearm require an explicit
LG destination, either `com.webos.app.home` (ribbon) or
`com.webos.app.fullhome` (fullscreen). An absent, unreadable or third-party
destination does not authorize activation. CYTV does not write the setting.
Explicit Restore retires our routing and checks the factory chain and setting
without forcing Home into the foreground. The ribbon can leave Live TV or HDMI
as SAM's foreground app. Check the next physical Home press to verify which
surface actually opens.

The same LG firmware uses the vendor local-activity switch in the private
recovery runner. This lets the startup service dispatch its recovery methods
without waiting on LG per-request activity creation. Persistent registration
for the normal startup callback still uses Activity Manager. See [#710](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/710).

Changed model, firmware, SDK or Home fingerprint requires fresh admission; recovery does not require fresh admission.
No SAM/input daemon restart, Home/checkpoint mount, CRIU change, input injection
or network endpoint is added. Normal OTA remains disabled; there is no in-place
migration from another Home integration.

Local fixtures cover schema3 selection, broker authority, volatile/readback
transactions, foreign changes, interrupted writes, boot/PID identity, changed
Home recovery and legacy schema protection. Existing filter/native tests cover
independent leases, paired releases, unrelated keys and emergency stops. Physical
controls, sound, HDMI, standby, cold boot and recovery remain untested. No reporter
operation or further diagnostics are requested.

The temporary configd selection is informed by [Home Chooser's live filter
research](https://github.com/webosbrew/home-chooser/blob/1123add757aafdf6922ce2b630e3bc192c408c38/docs/home-key-hook.md).
No vendor script is copied or patched; this implementation retains the existing
private filter and native lease barrier instead of Home Chooser's executable gate.

## Existing C1 selection and recovery

This backend originated with [#298](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/298).
This section describes retained C1 installations.

## Selection and recovery

Legacy schema2 markers retain the original C1/webOS SDK 6 identity rule.
They intercept physical Home through a private compositor key filter and watch
application lifecycle events for return after content closes. LG Home remains
installed and may appear briefly during return.

The implementation uses no bind mounts, checkpoint changes, CRIU operations or permission changes to checkpoint directories. Existing schema 1 installations retain their original mount guardian and recovery path; do not replace their helper or marker to migrate them. A fresh installation is required after verified recovery/removal.

Triple Home, Open LG Home, terminal lease failure, controller loss, trial expiry or handled shutdown latches routing off. Explicitly enable Change Home again after a safety or power stop. Boot reconciliation restores rather than automatically rearming. Unknown foreground state and conflicting SAM/compositor observations cancel return; a new content event cancels the one-second return delay.

On the persistent keyfilter path, a compositor subscription gap immediately
leaves Home with LG. The filter retries the private subscription with the same
attempt token and ignores the previous stream's callbacks. The guardian accepts
renewal only within 15 seconds of the last broker pulse, with its controller
still live. A fresh recovery pulse blocks routing for a further two seconds so
queued emergency input can be processed. Explicit Off and the emergency latch
remain terminal. The existing channel checks still apply to input and controller
loss. No power-state subscription is required.
If a Home dispatch reports a broker transport failure before the lease expires,
the filter opens LG Home, keeps ownership of the paired release, and waits for
a new authenticated subscription before capturing another press.

State is root-owned under `/var/lib/clean-your-tv-root/c1-keyfilter` (0700), with volatile guardian state under `/tmp/clean-your-tv-root-keyfilter`. The selected marker remains `home-backend.json`. A native guardian requires independent emergency-input, lifecycle-controller and service-broker leases. The filter expires its own in-memory lease and passes Home to LG when authority is lost. Healthy Home requests and lifecycle returns both use the guardian's fixed `--home TOKEN` operation. Durable stop revokes authority before waiting for an in-flight launch and closing only the owned Root app, then requesting LG Home. Recovery never signals a journal PID. SIGKILL cannot execute guardian UI cleanup: the compositor lease expires independently, but explicit Restore may still be needed to close retained Root UI and reconcile the owned chain.

When the native Home launch latches `home_failed`, Doctor can add
`home_failure_reason` beside `original_stop` in `tv.root_diagnostics.compositor`.
Check the same path under `first_failure` for the saved activation attempt.

If the initial keyfilter launch fails, the installer tries to restore LG Home
first, then reads the stop record again. It updates only the compositor summary
for the matching attempt. A stop recorded by Restore itself (`explicit_off` or
`boot_recovery`), a different attempt or an unavailable read leaves the
earlier snapshot intact.
The original launch error and recovery result are preserved.

When the compositor boot callback cannot verify continued routing, Restore
records `boot_recovery` in both `stopped` and `outcome` for a matching enabled,
active intent. Doctor can report `original_stop=boot_recovery` even without
the native log when config, intent and current boot agree. This identifies
the callback, not a power loss. The intent still becomes disabled. Like
manual `explicit_off`, this stop cannot authorize another boot resume.

Older guards and callbacks without a matching active intent (including
never-armed setup) can still record `explicit_off`. When a boot callback
first sets this latch or replaces `normal_shutdown`, guards supporting
boot attribution append a token-bound
`boot-restore-off` event to the existing private `native.log`. A matching
diagnostic reports `restore_origin=boot` alongside `original_stop=explicit_off`.
The event identifies the caller only. It cannot establish an AC interruption,
a failed prerequisite or the owner's intent. A repeated callback preserves a
prior Off, fault or emergency stop. Older guards, an unavailable or rotated
log, and mismatched boot evidence can leave the origin unknown. Never infer
permission to resume from this observation or its absence.

| Reason                  | Observation                                                                            |
| ----------------------- | -------------------------------------------------------------------------------------- |
| `launch-rejected`       | The launch reply contained `returnValue: false`.                                       |
| `launch-timeout`        | The launch command exceeded its two-second deadline.                                   |
| `launch-invalid-reply`  | The output was malformed, exceeded the read limit or lacked a boolean acknowledgement. |
| `launch-command-failed` | The command could not run, could not be collected or exited unsuccessfully.            |
| `interrupted`           | A signal interrupted the Home operation.                                               |
| `post-launch-unhealthy` | webOS acknowledged launch, then the routing health check failed.                       |

The guardian replaces a single private `home-failure` file (0600) after
recording the stop. Doctor accepts only a listed reason for the same token
and boot. Neither identifier nor the raw launch reply is exported. Older
guardians and missing or unverifiable records leave the reason absent.
This observation cannot authorize recovery or confirm that Home appeared.

#### Retained launch failure on 32LQ63006LA

The [#971 recovery report](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/971#issuecomment-7784787417)
from Windows x64 (cytv 0.28.0) retains the earlier cytv 0.26.3 / Root 0.28.2
activation. It stops at `enable` before the installer's own launch request.
The stock route is verified and the filter is absent. In v1.34.0 the recovery
branch accepts only `input_expired` for a retained retry, so `home_failed`
cannot get past the token check. A verified stopped launch can now finish
locally with LG Home still selected.
The installer rechecks the disabled intent, matching attempt, inactive
routing, recovery integrity and pinned files after confirmation. It archives
the receipt without granting the old runtime another activation attempt.

On 2026-12-17 the [LG support download](https://www.lg.com/uk/support/product-support/cs-32LQ63006LA.AEK/)
for 04.60.91 (ZIP SHA-256 `a23e5ca07d114bb18e26f792e703166c92c5e92c2df9ab95525f9bc95ed3d891`)
passed ZIP integrity checks. The K8AP image identifies itself as
`04.60.91.01-HE_DTV_W22L_AFAAATAA`, SDK 7.6.0.
`epk2extract -s -n` at `a0ccd8a4b4f48d05675a4cddd233f8780ee36767`
reported 241 successful verifications. Inspection with dissect.squashfs 1.12
found the expected native Home, the privileged luna-send role, the SAM
service alias and the launch schema requiring a string ID.

The host guardian fixture at `02eecba4` used the factory Home file and mode
for identity checks. Simulated SAM success produced `home_launched`.
Both rejection and malformed output produced `home_failed`. The image
cannot establish the live SAM reply, lease timing or the installed app's
registration. The old runtime did not save a detailed reason. Physical
Home routing and activation remain unverified.

The activation diagnostic records `activation_timeout_phase` when the guardian
hits its startup deadline before acknowledging activation. The first missing or
stale signal is reported in input, lifecycle-controller, then service-broker
order. Input diagnostics distinguish initial readiness, a stale `PING`, and a
stale input rescan `WAIT`. `activation-deadline` means the startup deadline
elapsed with fresh signals, for example while the observer was waiting for the
input device. Input watchdog expiry after activation uses `input_timeout_phase`.
If the launcher cannot verify the controller's initial `WATCH` reply before
the guardian starts, the report records `controller_startup: watch-unacknowledged`.
On the generic compositor backend, the controller retries one short
`configd` filter read before retiring its lease. In the development build,
the first read gets 150 ms. The retry reserves at most 150 ms of the remaining
one-second budget for terminating its Luna process and uses the rest for the
reply. A missing filter still stops routing immediately. If both reads time out, the
report adds `controller_timeout_phase: configd-read` to a matching controller
stop. An optional return-to-Home check skips the return when its filter read
times out.
After a failed physical Home check, the development installer takes another
bounded snapshot even if the status command cannot answer. Only a stop from
the verified activation can replace its earlier compositor observation.
With the updated Root runtime, a matching controller stop can include
`controller_exit_phase` (for example `native-status-timeout`, `filter-read` or
`filter-missing`). The latest reader fault appears as `last_input_fault`
and a failed write to a closed guardian pipe as `guardian_pipe_closed`.
A recovered disconnect can precede an unrelated stop. Pipe closure alone
does not identify the cause. The bounded log may omit earlier records.
No token, raw event, device path or key data is exported.

The durable `input_expired` stop still drives the existing recovery contract.
Older reports can also use `waiting-for-ping` for a startup deadline.

In the development build, schema 2 shares the schema 3 budget of 400 ms
for optional return checks. A timeout skips this return. The two-second
controller lease is unchanged. An Active snapshot during power preparation
cannot authorize the return. When input disappears during the launch, only
a native `home_refused` response identifying the same reconnecting guardian
and active attempt can leave supervision running. The controller discards
that launch and checks health again before its next heartbeat. This path
cannot restart a retired controller or clear a stop. See the
[standby replay](../history/2026-12-17-home-standby.md).

Persistent compositor routing, including the embedded Home adapter, can wait
through device removal in the same guardian process. The reader reports
timestamped progress while rescanning. During that wait the live filter passes
Home to LG, the controller cancels pending returns and the guardian refuses
launch requests. Controller and broker leases still apply. The guardian also
stops if the waiting reader ceases to make progress. Only a freshly validated
remote with released keys and a fresh monotonic check can renew the input lease.
Explicit Off and emergency gestures still cancel recovery. Pending Home gestures
are processed before rearming.

The runtime selects the waiting protocol only for a matching verified guardian.
After verified normal boot, a previously authorized resumable guardian can
start in the waiting state while LG handles Home. A repeated lifecycle callback
preserves that guardian. First-time activation requires a validated remote.
Earlier guardians retain their bounded reader protocol, including the original
embedded input-loss behavior. Trial activation still requires timely input.
These paths do not require a firmware power notification.

The private Root service owns the LS2 alias `com.webos.cleanyourtv.root.lease`.
Provisioning adds it to the existing activation file's semicolon-delimited `Name`
field and snapshots the original. The developer package advertises only its
application-prefixed service. The alias exposes `c1Lease` and `c1Home` to the exact
authenticated LS2 sender names `com.webos.surfacemanager` and
`com.webos.starfish.keyfilters`. The inspected W21U, W21O and W21A factory Qt
clients on 03.53.45 register the second name for the filter, and their compositor
roles also permit the historical name. The broker reads the sender service name
from LS2. Lease, token and Stop checks still apply. System Profile provisioning
does not activate the alias. Factory inspection and host fixtures leave
activation and physical Home routing on target hardware unverified.

An existing finalized experimental installation keeps its recorded LS2
registration. To adopt the corrected caller policy, use verified full removal
and then a fresh experimental install. Removal restores the recorded LS2 bytes
and ownership before package removal. Normal Root OTA excludes this backend.

Restore retires the guardian and controller before removing exactly the owned configd chain entry. Foreign entries are preserved. Concurrent or unexpected edits, failed UI release and uncertain retirement retain recovery evidence. Do not delete journals, private files or stop latches to bypass refusal. Full C1 removal still refuses when other No-root components remain; remove those through their normal flow first. Root and System Updater reject experimental/orphaned state.

## Build and internal developer commands

The common builder compiles `gate/keyfilter.c` once with pinned Zig 0.14.1 into a static ARM32 executable and embeds both graphics variants. The existing backend key `c1-native-gate` remains for installer compatibility; the routing marker distinguishes the implementation.

```sh
python3 root-edition/build.py --output /absolute/new/bundle \
  --experimental-c1-keyfilter /absolute/c1-keyfilter-guard
```

Internal `setup_gate.py` supports status, trial, enable, restore and uninstall; applying operations requires a separately authorized device. Users install through the common installer without a backend flag.

If Python is unavailable, schema 2's native stop/recovery command is:

```sh
/var/lib/clean-your-tv-root/runtime/c1-keyfilter-guard --restore
```

It stops routing and requests stock UI. Python reconciliation is still required to remove the owned configd entry and prove complete restoration. Effective stock proof requires `stock_verified:true`, `mounted:false`, `healthy:false`, `filter_installed:false` and `routing_active:false`. Preserve evidence on any failure.

For existing schema 1 mount installations, retain their original recovery command:

```sh
/var/lib/clean-your-tv-root/runtime/c1-home-gate --restore
```

Do not remove that helper or its journal until its native stock/mount proof and normal recovery checks succeed.

## Source basis and verification boundary

### System images and interrupted fresh setup

Capability admission distinguishes a whole immutable `/usr` system image from
a mount replacing Home. A separate SquashFS `/usr` mount must expose its
filesystem root on a read-only internal MMC partition (major 179, minor below
256), with both critical Home paths on that device. The
[original device probe](https://gist.github.com/metaljay/8a1e63060c7fe7cc1d90fe34fe97e386#11-device-probe-record-2026-11-04)
records this layout.

For the BSP layout reported in [#389](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/389),
the driver verifies a read-only `/usr` overlay filesystem with exactly
`/overlay/bsppart/bsp/usr:/usr` as its lower layers and no upper or work layer.
It requires distinct read-only MMC SquashFS roots at `/` and `/overlay/bsppart`
and checks the device numbers of the BSP layer, Home binary and Home app
directory. Overlayfs can expose a lower-layer file on an anonymous major-zero
device distinct from the overlay directory device. For this case only, both
probes additionally require that the BSP layer cannot shadow
`bin/com.webos.app.home`: its `bin` must be absent or a trusted directory without
that entry. Symlinks, unreadable paths and nested mounts covering the BSP Home
path are refused. Other device mismatches remain refusals.

An offline Linux replay with two synthetic SquashFS images reproduced this:
the base Home was `7:0`, merged Home `0:79`, overlay directory `0:76` and BSP
`7:1`, with no BSP Home entry. The regression fixtures use the reported MMC
layout and cover acceptance plus shadow, symlink and mount refusals in Python
and the final Node cleaner. This validates the filesystem behavior, not TV
acceptance; hardware acceptance of this layout remains pending.

The later [#519 report](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/519#issuecomment-7052820546)
retains the native stop reason `escape`: the emergency reader sends `ESCAPE`
after three released short Home presses and the native guard latches that stop.
Its status snapshot has no input history to establish which physical or firmware
events triggered it. This BSP admission change does not clear the stop or
resume interception automatically.

An early native admission refusal can leave a host pending attempt without a TV
deployment journal. Missing files do not resolve that attempt. Explicit full
removal preserves it and fences original writers, then may use current verified
compositor support to prove stock Home without the unavailable Home settings
APIs. This path requires empty preserved/live CYTV routing evidence and a fresh
native identity, manifest, vendor chain, mount and emergency-input observation.
It records `stock-compositor`, never `never-applied` or installation success.
The final Node cleaner independently rechecks stock identity/hash, manifest,
vendor chain, exact missing service, mount layout and foreign Home integrations
before retirement and final acknowledgement. The cleanup recheck validates the
same immutable BSP layers and device identities as the Python stock probe.
Later read-only inspection uses the same current proof; it cannot delete anything.

When No-root removal recorded an absent `general/defaultApps` setting,
capture and cleanup still require absence. After verified removal, selecting
LG Home in Home Chooser can leave exactly `{"home":"com.webos.app.home"}`.
The native LG Home recheck accepts that value without rewriting the receipt.
Additional fields, other launchers, unverified settings and conflicting Home
state still block the handoff. The binary, mount, manifest, profile service
and vendor filter checks still apply.

For a retained native installation, successful restoration keeps its backend and
inverse journals as evidence. Those journals must not be interpreted as an
untouched installation. Current authenticated recovery support returns the
SHA-256 of the backend selection only after native restore confirms success
and the selection bytes remain unchanged. The existing removal receipt stores
this digest as `native_restored_sha256`; it does not enable or resume Home.

A matching preserved selection may admit only its exact native inverse names
(schema 1: `c1-gate/active`; schemas 2/3: `c1-keyfilter/ownership.json` and
`c1-keyfilter/pending.json`). Other profile-routing evidence or a profile
override still blocks this proof. Live selection must match the saved bytes,
and the other native backend tree must be absent. The existing current
`stock-compositor` observation is repeated before destructive continuation;
it verifies stock target identity/hash, mounts, vendor filters and foreign Home
state. The final Node cleaner permits only the digest-bound saved native
inverse and requires every live routing marker absent, both before private
runtime retirement and before acknowledgement. The native digest never admits
`never-applied`. Original inverse, old attempt outcome, writer fences, package
receipts, restart and final absence checks remain independent and mandatory.

After verified full removal, the installer selects a new native request through
the shared coordinator. The coordinator revalidates cleanup under its mutex,
moves only pinned component fences, and deploys the selected compositor bundle
under a new lease. The isolated deployment child inherits that mutex FD. The
previous request cannot resume or submit packages again. Initial fresh setup
and retained native recovery keep their existing paths; no updater is installed
by this handoff. These are source/host checks, not physical device acceptance.

The design follows compositor Home filtering and lifecycle return used by [Lightkeeper](https://github.com/chiotas/lightkeeper), including its [one-second C1 return timing](https://github.com/chiotas/lightkeeper/blob/5f26515fe6fd9cc74d29b04a342a2ed6abf424f0/app/service/lightkeeper-init#L63). The owned-chain approach also follows [GlassHouse](https://github.com/rorygallagher2024/glasshouse/blob/25ac2c93171f394884d9fde76e5e6bcedcb98e33/server/lib/remotekeys.js#L567). Root presentation requires its own visibility checks; the current candidate uses the ordinary full-screen Home CARD. The activation format follows the [LS2 multi-service parser](https://github.com/webosose/luna-service2/blob/5bc38aa348b35f5799f1bf9ed7c6cb513bc5f702/src/ls-hubd/file_parser.cpp#L468). LG's [service naming rules](https://webostv.developer.lge.com/develop/guides/js-service-usage) also apply to package metadata.

Host process tests cover independent leases, malformed state, stop persistence, child deadlines, launch/restore ordering and PID-reuse avoidance. Python and Node fixtures cover chain ownership, cancellation, conflicting foreground observations, stale callbacks, key pairing, unrelated buttons, binary authority, legacy recovery and package isolation. Static ARM cross-compilation is a build check. These checks do not establish TV Home routing, standby/cold boot, audio/media/HDMI or physical emergency behavior. No new owner tests or diagnostic collection are requested by this implementation.

## Retained schema 1 safety corrections

The legacy mount path retains #327 overlay/stock-return handoff checks and #330 read-only checkpoint preflight before installation or activation. Unsafe leaves or nonsticky writable ancestors refuse that path without changing vendor permissions or checkpoint data. These checks do not solve the historical CRIU restore failure. Schema 2 uses its own admission and never depends on checkpoint paths; the earlier checkpoint warning does not apply to fresh compositor-routing bundles. Legacy recovery remains available without new admission. Neither backend has new physical acceptance from this integration.
