# No-root Home settings transport

[Development references](README.md) · [Diagnostics](../SETTINGS-DIAGNOSTICS.md)

<a id="unreleased-correction-for-146"></a>

## Service transport correction for #146

The original broker used the Helper application's absolute `state` path from a
jailed JavaScript service. LG documents that JS services can access their own
files but cannot assume access to another app/service's files:
[JS service usage](https://webostv.developer.lge.com/develop/guides/js-service-usage).
A hidden application mount produces `home / write / ENOENT` before the controller
can receive the request. A working native Home controller does not establish
visibility from the renewal service's separate filesystem namespace.

Scoped [project C3 source QA](../history/HOME-CONTROL-TRANSPORT-QA-2026-10-29.md) confirms the
channel and actual jail visibility; it is not frozen release or C1 acceptance.

The regression runs the actual service entry point with a filesystem adapter
that exposes only its own package. Before the correction it reproduces the
reported `write / ENOENT`; afterward the authorized Home RPC completes through
the service-owned channel. This models mount visibility, not an observed C1 mount
table. The exact C1 namespace and effective permissions remain unmeasured;
the subsequent C3 source-QA observations are recorded separately.

## Ownership and protocol

Home submits to `__dirname/state/home-control`. The native controller polls the
corresponding installed renewal-service directory and replies there. The native
Developer Mode environment must expose that directory. This was observed in
the project C3 source-QA run; other devices remain unverified. No jail
configuration or platform mount is changed.

Both the renewal `state` directory and its `home-control` child are packaged as
`prisoner:jailer` (5999:5000), mode 2770. The setgid bit makes files inherit the
shared group across the service and controller's different UIDs. Request and
response files retain mode 0660. Renewal preference/history files retain their
existing private modes. Only these two owned leaf directories receive these
permissions; SDK parents and application/service code directories stay unchanged.

Some firmware leaves the packaged channel at 0775. The Renewal service and
the native controller can share its group but run as different UIDs from the
packaged owner. Renewal therefore creates a private child directory using its
own UID and the existing shared group. Both runtimes check the original
directory and require the child to have mode 2770 before reading or writing
records there. They ignore existing records in the outer directory while it
has mode 0775. If that private child is itself widened to 0775, the Renewal
request writer can reclaim a child it still owns in the shared group. It keeps
the child owner-only while discarding the fixed transient records, then
restores mode 2770. A new request can resume an interrupted repair. The same
procedure applies to a boot-specific child in mode 0775 even when the boot ID
has stayed the same. Other unexpected modes, symlinks and failed mode checks
still refuse access. The usual 2770 directory uses the existing record paths.

The stock Developer Mode startup script on C3 firmware 43.21.96 recursively
sets mode 0777 under `/media/developer` and `/tmp/developer`. When a setup
session has authority over the packaged 5999:5000 directories, it restores
the existing service state and channel to 2770. It closes the channel to the
shared group while discarding the fixed transient request/response names.
At runtime, when the packaged channel is still 0777, Renewal creates a child
for the current kernel boot ID. Both processes check the parent inode and
require the shared jailer group and exact mode 2770 on the child before
handling records. A new boot ID separates the channel from records and open
descriptors from earlier boots. If a reboot reuses the ID and widens its child
to 0777, the request writer can reclaim the child it still owns in the shared
group. It restricts the directory, discards the fixed transient entries and
then reopens it at 2770. The outer directory can still cause denial
of service if its entries are removed or replaced. Requests remain on the
same-package Renewal service path because webOS does not expose the native
application name as a callable service.

Start Helper from the Home panel starts the relay without asking SAM to
relaunch the foreground Home CARD. If the previous controller still holds
its lock, the panel allows another explicit attempt once it exits. Legacy
installer launches retain their existing Home launch behavior.

If both evdev endpoints disappear without a recent power event, the relay
cleans up and exits for the current boot. The next boot can start Helper
normally. Explicit Stop and other cleanup failures keep their existing
persistent safety behavior.

The service still checks the caller application before I/O. The protocol retains
its fixed three commands, boolean validation, random request ID, five-second
expiry, request serialization and correlated response. The sender also uses
a five-second monotonic deadline so a backward clock change cannot keep a
channel busy. It rejects replies after either deadline. This channel uses local files and the same-package service. A stopped
controller remains stopped; unavailable status stays unknown. The native
controller still reads the old channel for older Home packages, with independent
request-ID tracking. New Home submits once to the new channel; it does not replay
an uncertain command through the legacy channel.

Both build paths provision the channel. Installer personalization retains its
ownership/modes. Installed rollback capture retains only its empty `.keep`
sentinel and fixed directory metadata; settings, history, requests and replies
remain excluded from the package. Existing mutable-state preservation handles
preferences separately. A nonempty/indirect sentinel is rejected rather than
copied into a baseline.

## Packaging and acceptance gates

Keep versions unchanged during preparation. At candidate freeze, select new Home
and Helper versions, synchronize manifests, rebuild Home/renewal and Helper,
embedded desktop/console/Android payloads, and verify a compatible signed Helper
transition and rollback pin. The builders compile Helper from source. A Home-only
update leaves the installed Helper in place, so verify the channel with the
matching Helper before announcing a fix.

The changed installed-baseline capture is computer-side setup code; existing
fixed supervisors are not automatically replaced. Verify both a newly captured
corrected baseline and historical rollback packages at freeze. An old Home still
uses its old channel and retains that version's limitations on jailed firmware.

On the maintainer/project-owned test TV, record its model, firmware/webOS, remote
and exact candidate versions, then verify safe diagnostics,
then status, explicit Home off/on, one-time LG Home visit, physical Home/Back and
unrelated keys, triple-Home stop and intentional resume. Separate standby from
true AC-off cold boot. Also verify renewal persistence and no automatic enabling,
a signed whole-edition update/rollback, and service/controller access in their
actual execution contexts. Keep #146 open until delivery and requested device
acceptance on the project test device; a C1 retest is not a release gate.
Results on the project device do not establish C1 or other-model compatibility.

## Idle request polling

On each ordinary controller tick the Helper checks the four fixed request names
inside one checked channel directory session. Absence skips a read for that tick
only. After a successful checked read, the Helper skips up to five consecutive
ordinary polls for an unchanged file. Atomic replacement invalidates the saved
inode. The periodic full read bounds delays on filesystems with coarse timestamps
and inode reuse. New and changed requests still use the bounded, no-follow
record reader with owner and inode checks. When the checked parent has no
private child yet, the Helper clears its request snapshots and skips the four
reads for this tick. The same applies when both the parent and its same-group
`.private` directory have mode 0775. The Helper leaves stale records untouched.
Only the child owner can repair that directory on write, discarding stale records
before restoring 02770. The next tick checks again. Other probe failures retain
the independent reads. See the [W19P comparison](../history/2027-01-01-issue1403-helper-idle.md). The legacy app
channel, accelerated Ribbon checks, Stop checks and relay heartbeat retain their
existing timing.

For [#1092](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/1092),
an offline webOS 1.4 ARM experiment with an empty 2770 channel found 228 lstat
calls per quiet tick before optimization. A shared empty-directory probe reduced
guest process CPU from about 31% of one core to 17–20%, returning to 29% after
reverting the experiment. Synthetic WSS and relay traffic, simulated application
replies and a different kernel limit that comparison. The actual M14 CPU result
remains unverified. Run `node tests/home-control-bridge.cjs` for the one-session
budget, the populated-channel regression (eight full reads across 15 quiet
ticks with four retained requests) and wall-clock jumps. Run
`node tests/controller-home.cjs` for routing and probe fallback.

The No-root relay retains the recipient of each Magic Remote Home press through
repeats and release, even if the routing preference changes. It measures queued
presses using recent kernel event timestamps and uses receipt time for legacy
zero stamps. The host fixture `native/prototype/test_relay_ir.c` exercises both
Magic Remote and IR batches, including six Home edges in one read.
