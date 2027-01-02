# Fast TV development

These are source-checkout maintainer tools. Run from the source checkout with Node.js 20.19+, Python 3.9+ and the existing dependencies:

```sh
npm ci --ignore-scripts --no-audit --no-fund
python3 -m pip install -r scripts/build-requirements.txt
python3 scripts/tv-dev.py --help
```

Choose the feedback path that matches the change. UI staging tests rendering and
navigation with simulated TV APIs. Direct signed Root QA tests a real package set
through the installed updater after explicit owner authorization. Neither path
satisfies final release admission; follow [Release flow](../RELEASE-FLOW.md) for
full frozen-source checks, pinned builds, physical acceptance and publication.

## Capture the first Root input wait on the C3

For [#1227](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/1227),
use a supervised mains test with active Desktop Root on the project C3.
The saved QA host must match its installer Root profile with pinned SSH
and unattended authentication. Check the installed version and idle recovery
first. Do not run installer operations while the collector holds the host lock.
From the checkout on the Mac, before the power cycle, run

```sh
report=$(mktemp -t cytv-c3-boot) && echo "$report" &&
  .venv-cytv/bin/python scripts/c3-boot-qa.py --arm | tee "$report"
```

Wait for `armed` before the planned AC interruption. Keep the Mac awake.
After power returns, leave the remote idle and do not send network commands
until `window-ended` or a failure. Record any required power-on input and the
actual mains interruption separately. A new session alone cannot prove AC loss
or the absence of input. The tool sends no keys, installs no hook and starts
no background job. It waits up to ten minutes for the first readable new
session and samples for two minutes from that point, subject to SSH timeouts.
Ctrl-C stops collection. Keep the local report private.

Each JSON line gives monotonic TV uptime, intent, strict `guardian` readback,
independent fresh guardian `pulse` and input `lease`. Compare consecutive samples.
The repeated event list is cumulative within an attempt. Each entry gives
reader ordinal, uptime, reason and channel. Match `keys_held` to `check_sent`
then `ping_sent` or `wait_sent` for the same attempt and reader. These are pipe
writes only. The installed reader traces only the first prolonged wait.
Earlier events can be recovered from the appended log, but live health starts
at the first successful SSH sample. Missing events, `gap` (rotated, truncated
or oversized log), `unverified` lease or interrupted sampling are inconclusive.
A completed window is not a pass. Review the evidence before further input.

## Reproduce firmware-dependent bugs offline

Start with the reporter's model (including its regional suffix), firmware,
webOS/SDK version, CYTV version, failed operation and first recorded failure.
Use the diagnostic or existing observations to identify the smallest boundary
to test: a factory setting, filesystem layout, native command, or service reply.

1. **Locate the image.** Search LG's support page for the exact model and
   firmware. Check the archive's applicable model list and record the source
   URL, model, firmware, platform/build identifier and SHA-256. If the exact
   image is unavailable, choose a comparable image using the platform and the
   component under test. Record what matches and what differs before using it
   as evidence. An available SDK emulator can exercise web app behavior.
   Factory firmware behavior requires evidence from the image or a device.
2. **Inspect the files.** In a disposable workspace, verify ZIP integrity and
   extract the EPK with a reviewed, pinned extractor. The previous LG image
   investigations used [epk2extract at a pinned revision](https://github.com/openlgtv/epk2extract/tree/a0ccd8a4b4f48d05675a4cddd233f8780ee36767)
   with `epk2extract -s -n firmware.epk`, then `unsquashfs -ls` and
   `unsquashfs -cat` for the specific files in the root filesystem and BSP
   partitions. Record the signature verification result separately from
   extraction success. Keep archives and vendor files outside Git. If the
   available tools cannot read the image, record that blocker and continue
   with the accessible factory files, prior evidence, or a bounded fixture.
3. **Run only the component you need.** Check the executable's architecture,
   ELF interpreter and library dependencies with `file` and `readelf`. In an
   isolated Linux container or VM, mount the extracted filesystem read-only,
   disable networking and run selected binaries unprivileged. For a 32-bit ARM
   image, use `qemu-arm -L "$sysroot"` with the image's own loader and libraries.
   Recreate only the relevant filesystem or process condition inside the
   disposable environment. For example, with `/tmp` already mounted as `ramfs`
   inside the test environment, run the stock BusyBox applets:

   ```sh
   qemu-arm -L "$sysroot" -E LD_LIBRARY_PATH="$sysroot/lib:$sysroot/usr/lib" \
     "$sysroot/bin/busybox.nosuid" df -Pk /tmp
   qemu-arm -L "$sysroot" -E LD_LIBRARY_PATH="$sysroot/lib:$sysroot/usr/lib" \
     "$sysroot/bin/busybox.nosuid" stat -f -c %t /tmp
   ```

4. **Replay the failure.** Feed the actual files or command output into the
   affected CYTV release and compare the failure stage, reason and trace. Use
   the same inputs with the candidate and include a control where it helps
   isolate the cause. If a live service such as `configd` is needed, model its
   reply or state transitions and say which values are simulated. Record the
   source revisions, image and tool versions, commands, observed result and
   remaining device-only questions. Factory files show defaults. QEMU user mode
   runs individual processes on the test kernel. A replay can verify a code
   path while leaving the reporting TV's live state and hardware behavior open.

Prior examples:

- [#101](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/101):
  C2 04.40.90 factory files and a modeled mount table reproduced an installer
  rejection of the stock BSP overlay.
- [#541](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/541):
  stock ARM BusyBox in QEMU reproduced the zero `df` output and `ramfs` type,
  which were replayed through CYTV's storage check.
- [#389](https://github.com/Razdva122/clean-your-tv-lg-webos/pull/559):
  the C1 03.53.45 factory filter chain passed. Adding an old CYTV filter in
  modeled `configd` reproduced the reported removal stage and trace.

### W17P Root Beta package completion

The [43UJ635V-ZF report](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/1069)
describes Root Beta 0.30.0 from v1.34.0 (Linux x64 CLI 0.28.0) on firmware
06.10.50, SDK 3.9.0. The TV registered the package while the installer waited
for a terminal event attributable to its request.

The bench ran the stock ARM `appinstalld`, LS2 hub, `luna-send` and their
service dependencies from the [LG 06.10.50 W17P image](https://su.lge.com/GlobalSWDownloadCdn.laf?IMG=/202301/starfish-dvb-secured-k3lp-629.dudhwa.k3lp-62912-06.10.50-prodkey_nsu_V3_SECURED%5B0%5D.epk)
in a network-isolated QEMU system VM (Cortex-A15, Linux 6.1 armmp).
The factory partitions were mounted read-only. Developer storage was
temporary. The EPK SHA-256 was
`ae17c8c7b73a8eb3df1416f83fc765e272f3c469fae2701bb227431c09a63830`.
The guest's `/usr/bin/sha256sum /usr/sbin/appinstalld` returned
`72123c05e83549682c1e7b04527c7ee642eb35b88a7860bd764a8e95165c956c`.

With an empty initial `appInstallService/status` subscription, submit a test
web IPK to `appInstallService/dev/install` with `subscribe: true`. Both
the request subscription and the independent status subscription observed:

| statusValue | details.state | details.client | id, details.packageId, details.ipkFile |
| --- | --- | --- | --- |
| 37 | ipk parsing | key absent | Both IDs and the staged file path matched the submission |
| 30 | installed | key absent | Both IDs and the staged file path matched the submission |

Using the permitted caller name `com.palm.lunasend` produced the same two
events with the field absent. With the first request still subscribed,
submitting the same package ID from a second staged path produced 17 events
for the second path on the first request's subscription. The terminal state
and matching package data on both streams therefore cannot identify the caller.

Replaying the factory checksum through the host installer stopped a new Root
Beta attempt before package submission. This check is scoped to the measured
binary. The earlier operation on the reporting TV still requires a verified
recovery procedure. This bench exercised a test web IPK and the host preflight.
Physical Home routing, standby, updates and rollback were outside the test.

The [W17M replay](../history/2026-12-17-issue410-root-cycle.md) exercises a
separate fresh-install receipt for the embedded QML backend. It requires a
root-only IPK path, a verified idle reader, matching live subscriptions and
full payload verification. It cannot validate an old interrupted submission.
Keep the W17P refusal for paths without this contract. The
[W17M callback report](../history/2026-12-28-issue410-activity-callback.md)
records why the legacy-role Activity Manager cancelled the registered
activity and which permission and adoption changes address it.

For an interrupted direct native installation, use `cytv status --read-only`
with the same saved connection. This allows hidden SSH credential entry without
enrolling a new key, saving a profile or reconciling receipts. The passive
reader reports only fixed states for the original bundle and release digests,
app manifest, deployment lease, startup and request evidence. An inaccessible
developer mount must not hide the private journals.

On the same isolated factory Node.js 0.12.2 guest, replaying synthetic journals
produced `missing` at submission, `unverified` for absent and foreign terminal
clients, `matched` for a bound pair, and `unavailable` for malformed JSON.
The positive control models a different firmware response. It does not show
that this appinstalld supplies a client. After disconnect, separate installs
from different paths produced indistinguishable registrations and idle
status. Neither app presence nor idle status recovers the original caller.

New native deployments preserve the accepted event and upload path beside
the terminal event. To offer completion with LG Home, Recovery requires the
original upload, matching 37 and 30 events, both manifest pins, a completed
deployment and lease, current installed files, recovery integrity and inactive
Home control with stock routing. It repeats the checks after confirmation
before archiving the host receipt. This path does not install, remove or
activate anything. Older unresolved submissions without this proof stay pending.

### Replay interrupted W17P and W17M observations

Set `ROOT_DIAGNOSTIC_NODE` to a local Node.js 0.12.2 executable. From the
repository root with the project virtual environment active, run

```sh
PYTHONPATH=tests/cytv:. python -m unittest test_root_passive \
  -k direct_manifest -k direct_native_request -k product_manifest \
  -k beta_status_cli -k interrupted_beta_startup
```

The W17P fixture models an unreadable app manifest with a writable file.
That reproduces the [saved categories](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/1069#issuecomment-7650377279)
but cannot identify the original filesystem condition. A matching file still
leaves the submission open. The W17M fixture models the later finalize
checkpoint after removal, with a synthetic paired receipt and Activity Manager
inventory. The [reported absence](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/410#issuecomment-7895217789)
with a satisfied trigger and missing hook receipt cannot establish whether the
task was created or ran. Neither replay exercises physical Home or boot.

## Compile UI without a TV

```sh
python3 scripts/tv-dev.py ui --stage-only
```

The output defaults to `build/tv-dev-ui`. A custom `--output DIRECTORY` must be
separate from sources. The command refuses symlinks and existing directories it
did not create. It compiles the current Root UI through the ordinary Chromium 38
Babel/PostCSS/ES5/CSS gates, using the public preview inventory and mock bridge.
It needs no webOS CLI or TV connection. Offline staging requires npm/Python build
dependencies and the verified Chinese font source cache from a prior preparation;
see [automatic font preparation](../TV-WEB-BUILD.md#chinese-ui-fonts).
Compilation failures preserve the previous successful output.

The staged metadata uses `com.cleanyourtv.dev.ui`, without Home category or
privileged ACG permissions. Its ordinary opaque CARD window delegates activation
and relaunch to webOS, matching the current single-Home window contract. LocalStorage and IndexedDB access use the
`cytv.dev.ui.` namespace, including when a hosted CLI reuses its own origin.
The native bridge is disabled before loading the preview simulation, then the
mock is locked against replacement. A single bootstrap loads product scripts only
after isolation succeeds; a readonly native API stops startup safely. `webOS.service.request`, PalmSystem and
webOSSystem cannot reach native services. CSP permits same-origin bundled assets
needed by the theme engine, permits validated blob images and blocks connections
to external endpoints;
settings, launches, Root activation, audio and firmware actions are simulated.
Bundled video wallpapers use their verified local MP4 files in this UI-only
package, rather than the disabled native media-cache service. External/personal
media retains the browser Blob fallback and may depend on the TV decoder.
No Root service, updater, startup hook or Home routing configuration is staged.

`com.cleanyourtv.root.preview` is the **production Root app ID**, despite its
name. Never install the historical Root preview staging to speed up UI work.
Use this entrypoint instead.

## Reload compiled UI on a TV

Use an already configured, trusted named webOS CLI device with the owner present:

```sh
python3 scripts/tv-dev.py ui --device lgtv --owner-present --watch
```

This runs `ares-launch --hosted build/tv-dev-ui -d lgtv`. The TV and computer
must be able to reach each other over the development network. The command does
not pair, discover a device, replace a connection key or configure Home routing.
It watches the UI, fonts, preview fixtures and compiler sources, debounces edits
and compiles a complete generation. A successful rebuild stops the hosted
process, replaces the managed directory, then relaunches that complete generation.
A failed compile keeps the last running generation. Ctrl+C stops the host process.
Without `--watch`, the initial compiled generation remains hosted until stopped.

LG's [CLI developer guide](https://webostv.developer.lge.com/develop/tools/cli-dev-guide)
documents the SDK container ID `com.sdk.ares.hostedapp`, automatic reload from CLI
1.12.0 and the exclusion of JavaScript services. Thus the actual hosted container
has the SDK's identity while the staged app metadata retains our separate dev ID.
Keep the extra storage namespace even when the SDK origin is reused. The CLI can
install or reuse its SDK container; this is still an explicit device operation.

Use the real TV renderer to inspect text, geometry, focus, remote navigation and
animation. UI preview does not verify real app launching, services, physical Home
control, sound recovery, standby, cold boot, OTA or rollback. Record those as
untested until exercised on the appropriate real package candidate.

## Dispatch and obtain signed Root QA packages

Use authenticated GitHub CLI with access to the repository's Actions and protected
signing environment. Select a committed named branch, exact 40-character source
SHA and the numeric unpublished release version in that source's frozen plan.
The release must advance the stable baseline. This command never connects to a TV:

```sh
python3 scripts/tv-dev.py candidate \
  --branch release/next --source-sha EXACT_40_CHARACTER_SHA --tag vX.Y.Z \
  --output work/private-tv-qa
```

The entrypoint dispatches `tv-candidate.yml`, waits for its exact successful source,
then uses the existing candidate admission inspector. The direct artifact contains
Root IPK, Root Updater IPK and Root infrastructure archive with source, versions,
run/attempt and public-key provenance. Affected runtime checks run before artifact upload. Desktop and Android executables
are not prerequisites for this preliminary TV payload build.

It dispatches protected `publish-release.yml` tools on `release/next` with
`publish=false`, `preliminary_root_qa=true` and `direct_tv_qa=true`, waits for
signing, and downloads the exact signed artifact. Protected signing verifies the
archive without executing candidate source with signing credentials. The host
checks Actions digest/size/source/attempt, flat inventory, production RSA signature,
source-bound notes, public-key hash, all three versions and package hashes, then
rechecks the selected build and signing artifact. No private signing key is needed
on the computer. No stable release, feed or shipping notice is published.

The signed artifact is named
`signed-root-candidate-BUILD_RUN-BUILD_ATTEMPT`; its own Actions provenance points
to the separate **signing** run. `DELIVERY.json` retains that signing receipt
alongside the six original signed files. Keep the directory private and unchanged.
A verification failure leaves diagnostic evidence without a verified receipt;
do not install it.

To resume after a wait/connection interruption without dispatching another build,
select the original `--run-id BUILD_RUN`; add `--sign-run-id SIGNING_RUN` if signing
already started. Use a new `--output` directory. Ambiguous concurrent dispatches
stop rather than guess a run. A changed branch, attempt or artifact requires
review and a new selection; the tool does not silently follow a newer source.

## Select device checks and owner actions

Use the smallest case set that can establish whether the changed behavior is
safe to ship. Record the changed input, expected behavior, artifact and TV
state in the verification ledger. Reuse a prior result when the relevant
inputs, TV state and artifact match. A new branch or release number alone
does not select a physical case.

Run `scripts/test.sh remote` for focused offline input replay. The same
checks run in `tv-runtime`. The real C relay consumes simulated evdev input
and sends its protocol to the JS controller with simulated storage and Luna.
Cases include Home tap, hold, disabled routing, Back, navigation and volume,
a broken triple sequence, and emergency triple Home. Verify intact forwarding,
Stop, key release, cleanup and LG launch order. Separate tests cover IR and
watchdog handling. The pre-dispatch workspace check runs the seven linked
cases with the unified Home and Helper identities.

### Select and run No-root checks

Use a clean checkout with the project Python environment. For local execution
install the JavaScript dependencies with `npm ci` and have Node.js 22, a C
compiler and OpenSSL available. The default command prints a JSON plan
without device access. Supply the previous ledger's full
source SHA to narrow the plan. With no baseline all groups are selected.

```sh
python scripts/no-root-qa.py
python scripts/no-root-qa.py --since "$BASE_SHA" --run
python scripts/no-root-qa.py --since "$BASE_SHA" --artifact "$SIGNED_QA" --prior-catalog "$PREVIOUS_QA" --run
```

The last form reads GitHub to verify the current pin and signed inventory.
It compares the previous signed bootstrap catalog in the supplied directory
with the selected Engine and both Home/Helper resolutions. Check the previous
catalog digest against the ledger. Differences can only expand the source
selection. A missing prior catalog with a supplied artifact selects all groups.
Source-only plans are useful before packaging. Preserve the mandatory RC gates
and original case IDs. Reuse an observation only after matching the package,
firmware, starting state and input path. No report grants release acceptance.

During authorized device QA, append either or both flags
to a run. Explicit device cases run even on a metadata-only diff.

- `--network-home card`, `--network-home overlay` or `--network-home stock` runs the paired SSAP procedure
  from Media Player once and checks stable foreground. Use the existing
  `tv-qa.py home` command for another starting app or an HDMI case.
- `--device-replay` uses Zig 0.14.1 to build a standalone ARM simulation. On
  the maintainer Mac it requires the matched QA TV and one idle, pinned
  Developer Mode No-root SSH profile. It runs under the developer account,
  compares the complete relay output with host results, and removes its
  temporary files. On interrupted cleanup inspect only this run's private
  `/tmp/cytv-qa-replay.*` directory. No Root fallback or fresh pairing.
  The simulated relay never opens input nodes, starts the installed Helper,
  or dispatches keys to the TV UI. The controller runs on the host.

Keep synthetic ARM results, SSAP routing and physical Magic Remote observations
separate. A physical case remains open when its specific evidence is missing.
Collect the JSON report and the associated ledger entry. A failed independent
check does not suppress the rest of the selected checks.

### Select owner actions

Treat general control lists in acceptance procedures as case libraries.
Before requesting a manual check, record the changed behavior or observed
failure, the risk and the specific evidence missing after automated checks.
An installation or rollback alone does not select a full remote or audio check.
Keep required safety gates and previously selected cases in force.

| What changed | Agent checks first | When to involve the owner and exactly what to ask |
| --- | --- | --- |
| Installer setup, retained receipts, file permissions, cleanup or edition handoff | Run the ordinary installer and check original operation identity, package versions, protected state, Stop and terminal readback. Use a verified software restart for reboot-dependent file and cleanup cases. | If SSH fails to return, check discovery and the saved connection. If the screen is off, ask the owner to turn it on with the remote. Apply the AC criteria below if recovery still needs a verified full restart. For an on-screen pairing prompt, ask the owner to approve it and report the outcome. |
| Home launch, foreground routing or a launcher surface | Start from a known app or input, send one network HOME and check the exact foreground or surface. | If the change affects the physical input hook, or the network path fails to exercise the affected route, ask the owner to open the named app/input, short-press Home once and report the screen that opens. |
| Native key filter, relay event delivery, key release or emergency Stop | Feed synthetic down/up events through the real filter/relay and check Stop, ungrab and key release. Check persistent Stop and stock Home on TV. | If the change affects physical key timing, device selection, hardware input release or the physical emergency path, ask the owner to open the named app/input, press Home three times within two seconds and then short-press Home once. Ask whether LG Home opened and stayed open, and whether arrows and volume still work when those controls are in scope. |
| Power handling, active Helper startup or behavior after loss of mains | Check startup status, actual processes, file modes and Home routing. Use a verified software restart for cleanup and permission checks when it preserves the case preconditions. Use standby for same-boot power behavior. | Request an AC cycle only for a selected case that requires loss of mains and lacks applicable evidence. Ask the owner to unplug for 10 seconds, reconnect, turn on the TV and report when the screen returns. Leave Helper controls untouched until the agent reads its automatic state. For a physical standby case, use the remote with mains connected. |
| Audio routing, input restoration or a physical display state | Use available readback for the expected app, input and settings. | Ask for the smallest observation the agent cannot measure. For audio, name the app/input and the expected result, such as audible video and one volume change. A volume indicator alone does not establish audible playback. |

For a Home transition regression, select the row matching the report. Record the
edition, model, firmware, remote type, starting screen and expected destination.
Use the normal release ledger for each selected case.

| Reported symptom | Reproduce the transition | What establishes the outcome |
| --- | --- | --- |
| First Home from Live TV fails | Start on the internal tuner. Preserve any reported idle interval, then send one short Home press through the affected input path. | Record the destination, time to visible Home and whether it stays visible. A second press could hide a first-press failure. |
| Back exits to LG Home | Launch the named app from its CYTV tile. Use separate short Back taps to exit, including the app's exit confirmation if it appears. | Record the foreground after exit and whether CYTV returns without another key. Preserve any observed intermediate LG Home screen. |
| First Home after standby fails | Start with Home control active. Reproduce the reported standby trigger and Quick Start+ setting. After waking, use the first short Home press. | Record the wake screen, destination after the press and available Helper/controller state. A later successful press is a separate observation. |
| Audio continues beneath full-screen Home | Play audible content in the named app. Open Home using the reported theme and presentation mode. | Record the visible surface and whether playback remains audible. Ribbon can deliberately keep underlay media playing. Record a continuing network stream separately from audible playback. |

Do not unplug the TV as part of the default release pass. Select an AC cycle
only when a changed startup hook, boot-state reader, permission repair used
during automatic startup, or power-loss recovery path could affect the result,
when reproducing a failure observed specifically after loss of mains, or when
recovery requires a verified full restart and no safe software restart is
available. A software restart that changes the precondition, for example by
latching Stop while an active Helper shuts down, establishes the need for AC
evidence only for that affected case. Reuse applicable evidence when available.

Before requesting the owner's help, record the affected behavior, expected
failure and why standby, a verified software restart, fixtures and existing
device evidence cannot answer the question. Compare the actual packaged files
and trace the changed branches. Carry forward an AC result on the same
model, firmware and relevant starting state when the startup path and its
dependencies are equivalent. Record the earlier build and the relevant
comparison. A version bump, different aggregate IPK hash, or a change confined
to a Stop or removal path does not by itself require unplugging the TV. Run
those affected branches with the final package using the ordinary operation,
verified restart or matching regression fixtures.

Software restart on the tested Root-accessible C3 uses ordinary
`/sbin/reboot` through the saved SSH identity. Use it only after checking
that the active operation is safe to restart. Confirm uptime reset and a
new installer boot session or disappearance of a unique temporary QA
marker. Preserve the existing operation receipt and verify that the ordinary
continuation accepts the restart. A kernel boot ID can be reused. Standby or
Quick Start can leave the same session running.

On OLED55C3RLA firmware 43.21.71, software restart and AC power loss both
expanded Helper file modes to 0777. Software restart with an active Helper
latched Stop before boot after input cleanup failed. AC power loss let the
same Helper start automatically and restore its private key mode. Reuse
software restart for equivalent cleanup and permission cases on this setup.
Pause standby/wake, software restart and AC tests if the TV shows an OLED
Pixel Cleaning notice in progress or repeatedly reports incomplete cleaning.
Let the cycle finish in standby with mains connected. LG identifies loss of
mains and early wake, including HDMI-CEC wake, as causes of interrupted
cleaning. [LG Pixel Cleaning guidance](https://www.lg.com/us/support/help-library/how-to-stop-repeated-pixel-cleaning-notifications-on-your-lg-oled-tv--20155440799135)

Keep AC recovery and physical key evidence distinct. A network HOME message
has no specified press duration. Three network messages opened LG Home
briefly on this C3 without triggering native emergency Stop. The relay
simulation covers valid timed down/up pairs and release behavior.
[Recorded C3 comparison](../history/2026-11-11-release-1.17.1-candidate.md#c3-software-restart-versus-ac-power-cycle)

### Next C3 Desktop Root mains restart (R05)

1. Include [#1227 capture](#capture-the-first-root-input-wait-on-the-c3)
   in the same planned cold start. Verify active Root and wait for `armed`
   before requesting the AC cycle. Record a failed preflight as a blocker
   for this observation. Keep independent R05 checks in scope.
2. After power returns, collect the idle window before physical or network
   input, except required power-on. Record any early input or missing interval.
   In the verification ledger note the build, first sample uptime, held channel,
   CHECK followed by PING or WAIT, strict Guardian, pulse and lease transitions
   for the same attempt. Mark missing evidence unknown. Keep raw output private.
3. Inspect the cover and active Home surface before the first Back, then complete the
   planned controls and recovery checks. A successful Home route cannot
   establish active protection. Do not repeat the cycle for missing samples.

## Network readiness and Home routing

Run these checks only on a maintainer-owned or project-owned test TV within an
authorized QA session. On the maintainer Mac, use the existing owner-only
`~/.config/clean-your-tv/webos-qa/` profile with its `host`, `mac` and
`client-key` files. The directory needs owner-only access and the files need
owner-only read access. Keep the profile outside Git. Use a local Python 3.12+
virtual environment with the existing source-checkout dependencies and install
the [maintainer-only SSAP client](https://pypi.org/project/aiowebostv/2.0.1/).

```sh
.venv-cytv/bin/python -m pip install aiowebostv==2.0.1
.venv-cytv/bin/python scripts/tv-qa.py
.venv-cytv/bin/python scripts/tv-qa.py readiness --hdmi 1
```

The default reads the current foreground app without changing it. The paired
SSAP client also opens its remote socket during connection setup. Readiness
sends no button or launch command. Check the specific HDMI port as soon as the
plan selects it, before scheduling the device case. `connected` is the TV's
SSAP connection flag. It tells you whether to proceed to the next HDMI check.
Physical picture and audible playback require their own evidence.
`disconnected` means the TV explicitly reported the port disconnected.
`unknown` means the CLI could not obtain a usable flag for that port.
Both give a blocked result. Continue independent
cases while resolving the input. If the required source is disconnected, ask
the owner to power on the named source connected to that port and report when
it is on. Then rerun the readback yourself. Resolve `unknown` against the
saved connection and available readback first. Ask for local confirmation
only if the selected case still requires it.

The CLI checks the saved IPv4 address against the local MAC neighbor table.
If the address cannot be verified or the connection fails, it uses bounded
SSDP discovery. A discovered address is usable only when its MAC uniquely
matches the saved identity. The CLI leaves the profile as saved, never
requests pairing and stops if the TV rejects the saved registration or
asks for a prompt. Resolve any pairing blocker through the usual authorized
pairing workflow before rerunning.

Use `home` when the selected case calls for a network HOME action. The case
must name the expected destination. `--stock` selects LG Home
(`com.webos.app.home`). For a custom Home, pass its exact app ID with
`--expect-app`. The default start is Media Player
(`com.webos.app.mediadiscovery`). Use `--start-app` for the case's specific
starting app or HDMI ID. An HDMI start requires a connected readback before
the launch.

```sh
.venv-cytv/bin/python scripts/tv-qa.py home --stock
.venv-cytv/bin/python scripts/tv-qa.py home --stock --start-app com.webos.app.hdmi1
```

The CLI launches the starting app and confirms it in the foreground before
sending one network HOME. It polls the foreground every 250 ms, allows up to
12 seconds for each of the start and destination phases, and requires another
matching foreground sample at least one second after the first match. Copy
the start, expected and last observed foreground, ordered transitions, and
network HOME path into the verification ledger for the selected artifact.
Custom IDs appear as requested roles, and other apps appear as numbered
foreground values. Record any unresolved case from the reported blocker.
For a case about overlay focus, visible picture, audible sound or physical
remote input, collect that specific observation separately.

For a Home performance comparison, use the same test TV, starting app, edition,
theme, visible tile set and input path. Keep cold launch and return from another
app in separate groups and record the firmware and package hashes. The CLI
reports `first_expected_foreground_ms` from sending network HOME to the first
matching SSAP sample, and `stable_foreground_ms` after the one-second stability
check. The nominal polling interval is 250 ms. Slow SSAP replies can increase
the interval and their response time is included in the observed latency.
For visual performance, record from HOME input to the first visible frame and
then to the first visible focus move after a directional key. Keep those
observations separate from the SSAP timings and retain individual samples
alongside any summary.

### Correlate one network HOME from Live TV

For an authorized No-root case, reuse the installer's **Home from Live TV**
recording (`live-tv`). Its normal prompt assumes physical input. For this
network case the QA command supplies the **only** press. Start with the
tuner already tuned, wait for the recording to start and run the selected
case once. Keep both JSON files private outside Git. This example expects
full-screen Home. For Ribbon replace the target with
`--expect-overlay click.cytv.overlay`.

```sh
.venv-cytv/bin/python scripts/tv-qa.py home --trace-live-tv --expect-card click.cytv.home > "$qa_dir/trace.json"
```

The trace requires the tuner CARD alone for 12 seconds without launching
anything. It records the host epoch at send and samples for another 12 seconds
at 250 ms intervals, even after a match. Home must be the sole foreground
CARD or Ribbon must be the sole Overlay above the tuner, as selected.
A match must persist for at least one second and through the last sample.
A missing read, gap over 500 ms or insufficient time to confirm stability
blocks the check. A complete window with only LG Home and tuner cards fails.

Use the saved installer report from the same run and the independently
measured TV minus host clock difference in milliseconds. Use zero only for
verified synchronized clocks. Without a reliable offset keep the two records
separate. The following command runs offline and never connects to a TV.

```sh
.venv-cytv/bin/python scripts/tv-qa.py --correlate "$qa_dir/trace.json" "$qa_dir/report.json" --tv-offset-ms "$offset_ms"
```

Read `layers_status` separately from Helper coverage. The timeline orders
SSAP samples and Helper events relative to send, subject to clock uncertainty
and polling latency. A recording must span the window without a restart or
gaps over 2.5 seconds (Helper samples roughly once a second). Partial coverage
or multiple relay Home events block attribution. `not-observed` means no
`home` record in covered time. Helper groups HOME and IRHOME together.
Compare cached blank, cpcover, LG and tuner events, `watchedExit` and
`openingKept` against launch sequences, generation matches and renderer
outcomes. Missing fields are unknown. Watched-list membership and raw
activation generations are unavailable in this export. Card samples alone
cannot establish input delivery, event order or rendered pixels.

### Time Root screensaver Preview on the project C3

For [#1189](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/1189),
use the paired Mac setup above during authorized QA. Start Media Player full
screen, open Root Home → Settings → Screensaver, select Clock only and verify
the enabled Preview button has focus. Confirm the saved test profile belongs
to the C3. Keep other remotes idle. The flag confirms this starting state
and enables network input. SSAP cannot identify the focused DOM element.

```sh
.venv-cytv/bin/python scripts/c3-preview-qa.py --preview-focused
```

The first OK establishes a baseline. Each of 250, 1000 and 6000 ms is then
tested after Back and after OK. The final Back closes the seventh popup.
The first layer check pins one of two visible backgrounds for the entire
series. JSON records `background` as `root-card` for Root Home CARD alone
or `media-player-root-popup` for Media Player CARD with Root Home POPUP
([earlier and native Root observations](../history/qa-1.41.0.md)).
Before each launch only that background may be visible. During Preview
the sole addition must be the Screensaver POPUP. The script checks it
again one second after detection before dismissal. A background change
(even to the other supported layout), unexpected layers or a 12-second
transition timeout stop the run without speculative input.
Inspect the screen before resuming any interrupted case.

Keep the JSON rows with the artifact, firmware, SDK and installer details
in the QA ledger. Record the failed phase and partial rows on exit 2.
Exit 0 means the sequence completed. It sets no latency threshold.

- `after` identifies the previous dismissal. Compare `actual_gap_ms` from
  first observed absence to the next OK with `requested_gap_ms`. The final
  layer check adds a network round trip to the requested pause.
- `ok_to_popup_ms` runs from sending SSAP ENTER to receiving the first
  matching visible saver popup sample. `last_absent_request_ms`, when
  present, marks the start of the preceding negative probe. Sampling waits
  100 ms between replies and the next request. Transport time is included.
- `dismiss_to_absent_ms` starts at the current row's `dismiss` key.
  A null duration means the transition was unconfirmed. Verify restored
  focus separately. These measurements cannot establish first paint,
  physical key delivery or the internal cause of a missed launch.

### Inspect Home or Ribbon on a rooted test TV

If the selected case needs a visual check and screen capture is authorized,
use `capture` immediately after the network HOME check. An overlay may leave
the foreground ID unchanged. This separate command samples the current screen
once. It never launches an app, presses Home, pairs or changes TV settings.
It uses the same MAC check and requires exactly one saved Root installer
profile for the matched address, its original SSH host pin and unattended
authentication. Capture is blocked if any profile at that address has a
pending installer operation or an operation has lost its saved profile.

```sh
qa_dir=$(mktemp -d)
.venv-cytv/bin/python scripts/tv-qa.py capture --output "$qa_dir/home.png"
```

The default `GRAPHIC` request targets the UI layer. Use `--display` only
when the case requires the composed display and the owner authorizes capturing
video too. Either image may reveal private information. Protected content or
some layers may be absent. The [capture API reference](https://github.com/Scoty/lg-dev-manager/blob/fdff4744c782861dd1c628206b5db717d2be0c1e/apps/bridge/src/devices/info.ts#L94-L116)
describes the legacy service used when the modern service is missing and the
1920 × 1080 retry for a legacy size error.

The output must be a new PNG in an owner-only directory outside Git. The tool
checks the image (up to 8 MiB and 4096 × 2160) and removes its private TV
temporary directory. If cleanup is unconfirmed or the process is killed,
check the TV's `/tmp/cytv-qa-*` directories privately. Remove only the
`frame.png` and empty directory belonging to the interrupted run.

`captured` means the image was saved. Inspect it locally for the expected
surface and focus indicator, then delete it. Keep screenshots out of diagnostic
exports, issues, PRs and the verification ledger. Record only the redacted
observation alongside the foreground result. A still image cannot verify
key handling, stability, sound or the physical panel. If the surface is missing
or the command is blocked, leave that observation unverified and obtain the
necessary local evidence.

## Explicit device preflight and installation

Use an existing saved Root `cytv` connection profile and a previously verified SSH
host key. These commands reuse the normal profile store (`--data-dir` can select
an existing alternative), existing identity/SSH agent authentication and the
receipt-authenticated installed Python binding. They reject an unknown host key,
missing/ambiguous profile or unresolved installer operation. They never discover,
bootstrap, provision or repair a TV. Existing `cytv` Python dependencies are
required; see [source build requirements](../BUILD.md).

First obtain owner authorization for this particular test with the owner present:

```sh
python3 scripts/tv-dev.py preflight \
  --bundle work/private-tv-qa --host SAVED_TV_HOST --owner-present
```

The read-only device admission rechecks the signed build and exact signing artifact,
then runs the existing [Root acceptance controller](SIGNED-ROOT-CANDIDATE-ACCEPTANCE.md)
with `preflight`. It does not upload executable code or write the TV's cache,
profile, journal, lease or Home state. An error is a stop. Use ordinary status and
supported recovery; do not delete state, substitute a supervisor/key or force retry.

For an explicitly authorized install, capture the **current running production UI**
with `RootProfile.capture({system:true})`, save its full returned JSON privately,
and restrict the file to owner access. This includes real configuration, order,
language/layout and embedded icons. Never create an empty profile or reuse a
historical capture merely to pass admission.

Fresh discovery can include an empty optional icon color. Capture omits colors
outside the canonical six-digit hex form from its copy of that inventory; it
does not rewrite the live catalog or relax validation of a stored/received
profile. A valid existing color is preserved.

```sh
chmod 600 work/current-root-profile.json
python3 scripts/tv-dev.py install \
  --bundle work/private-tv-qa --host SAVED_TV_HOST --owner-present \
  --profile work/current-root-profile.json
```

Install always runs read-only preflight before the separate install request. The
controller then repeats admission under the original device lease, passes the
actual captured profile to the original Manager and starts its unchanged worker.
Installed trust, rollback caches, recovery journals and profile restoration remain
in force. Equal-version, backward or component-identical candidates are refused;
there is no force/downgrade option. A maintenance release whose TV bytes did not
change should reuse applicable evidence, not reinstall equal components.

A returned admission phase means the worker was started, not that installation
completed. Observe ordinary System Updater status, real launcher/profile health,
original component hashes and supported rollback. Apply the
[owner action criteria](#select-device-checks-and-owner-actions) separately
to each affected control or audio path after update and rollback. Record actual model, firmware/webOS, remote if known,
versions, installer platform, tests, failures, workarounds and untested cases.
Keep raw profiles/logs private. Share results only within the authorization and
redaction rules in [AGENTS.md](../../AGENTS.md#installation-results-and-user-consent).

## Theme-only changes

For author CSS/assets, reuse the existing theme toolkit rather than rebuilding TV
packages. On a matching theme-enabled TV, open Settings → Themes → Add theme → Receive from
computer, then use the preview's **Send to TV** or the existing command:

```sh
node "$THEME_TOOLKIT/bin/theme.cjs" send themes/ocean \
  --runtime "$THEME_RUNTIME" --tv TV_PRIVATE_IPV4 --pin SIX_DIGIT_PIN
```

The receiver sends a fixed compiled snapshot; inspect and apply it on TV. A new
edit needs a new receiver session/PIN. Hosted UI simulation cannot exercise this
native receiver. Follow the [theme contribution guide](CONTRIBUTING-THEMES.md#7-try-the-theme-on-your-own-tv)
for toolkit setup, current transfer behavior and its acceptance limits.

## Local verification

```sh
python3 -m unittest discover -s tests/setup -p test_tv_dev.py
python3 scripts/tv-dev.py ui --stage-only --output build/tv-dev-check
node tests/tv-dev-ui.cjs
```

Tests model native-bridge traps, storage separation, staging failure, unsafe paths,
command construction, exact signed artifact identity, package tampering and the
existing admission controller transport. They never connect to a TV. Final release
checks and device evidence remain separate.


Fresh System Updater registration refreshes the LS2 service scan and restarts the
exact edition launcher process before reporting completion. A page reload alone
retains the old client's grants and can refuse `restoreProfile`. The normal
close/relaunch does not enable Root or clear emergency Off. If close or relaunch
is refused, keep bootstrap evidence and use the supported continuation; do not
edit permissions or readiness receipts.

## Agent-operated project C3 QA

Use the existing project C3 profile, trusted SSH device pins, the project virtual
environment and the authorization in AGENTS.md. Keep the release checkout clean
and use the selected run and attempt from the current verification ledger. Check
the actual starting state before every transition. Preserve the active operation
on a refusal, timeout or unexpected screen.

1. Run `python scripts/tv-qa.py readiness`. Use the saved network remote and the
   private GRAPHIC procedure for navigation. Before confirming any action verify
   the foreground, prompt and selected control again. On the project C3 a new
   LG prompt can be answered with the existing paired remote only after initiating
   that request from the verified Helper surface. Never accept a stale or unrelated
   prompt. Verify the resulting controller independently. Delete each frame.
2. With no visible Overlay, run the applicable command below. It launches Media
   Player, requires a sole starting CARD, sends HOME once and requires exactly one
   matching visible CARD or Overlay for a second. For Ribbon the starting app
   must remain below the Overlay. Add `--start-app com.webos.app.livetv` for the tuner case. Record first
   failures even if later presses succeed. Verify focus and Back independently.
3. For #1232 use `python -B scripts/c3-helper-qa.py` on a clean checkout before and
   after the ordinary Stop, restart and panel Start sequence. It samples installer
   state on both sides of the service request and records only marker presence.
   Compare with the contemporaneous Home broker panel diagnostics and verify saved
   process identity separately. An unknown service value does not establish Stop.
4. On the visible Report tab, install the optional maintainer dependency
   `zxing-cpp==3.2.3` in the same environment. Supply the actual firmware, SDK,
   language and expected theme. The report checker decodes a temporary GRAPHIC
   frame in memory and compares the complete draft to the checkout versions. It
   prints field names only. It never follows the link or submits the report.

```sh
python scripts/tv-qa.py home --expect-card click.cytv.home
python scripts/tv-qa.py home --expect-overlay click.cytv.overlay
python scripts/tv-qa.py home --expect-card click.cytv.root.home
python scripts/tv-qa.py home --expect-overlay click.cytv.root.overlay
python scripts/c3-report-qa.py root --firmware 43.21.71 --sdk 11.2.0 --language ru --theme 'Classic (built-in)'
```

Record machine observations in the existing case rows. A network press, QR
decode or silent graphics capture cannot establish physical key timing, a phone
scan or audible playback. To run those cases unattended, provision an independent
test fixture with a controlled remote actuator, a phone or camera aimed at the
test screen and an authorized audio monitor. A cold boot needs independent mains
control and confirmation that OLED cleaning and all installation operations have
finished. No device here automatically cuts power, records audio or activates a
camera. Keep cases blocked when the required equipment is missing.

### Rehearse Desktop Root and packaged report links without a TV

Use a trusted checkout matching the candidate product code. Install the normal
build dependencies, including PyInstaller, Playwright Chromium, Pillow and
zxing-cpp. Supply independently verified SHA-256 values for the unpacked CLI
executables. Keep input artifacts outside the temporary test directory.

```sh
.venv-cytv/bin/python tests/system_updates/desktop_rehearsal.py \
  --prior "$OLD_CLI" "$OLD_SHA256" "$OLD_TAG" \
  --candidate "$NEW_CLI" "$NEW_SHA256" "$NEW_TAG"
PYTHONPATH=. .venv-cytv/bin/python tests/c3-report-browser.py "$REVIEWED_PAYLOAD"
```

The first command reads both CLI archives as data. It assembles the Desktop
Root components for both resolutions, signs a local offer using an ephemeral
test key and checks the product journal, files, companions and profile after
offline rollback. Engine slot selection is fixed. Device services, launch and
health are simulated. No production key, release signing or device mutation.

The second command requires the extracted payload directory from the reviewed
candidate CLI. It executes the packaged settings and QR scripts in offline
Chromium with simulated C3 replies. It checks the browser launch target against
the decoded canvas and expected fields, including missing Helper metadata.
No draft is submitted. Retain the separate device result for service visibility,
phone optics and GitHub sign-in. Neither command authorizes publication.
