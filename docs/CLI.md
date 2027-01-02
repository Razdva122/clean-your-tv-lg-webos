# cytv standalone installer

<a id="name-the-home-screen-root-edition-unreleased"></a>

## Name the Home screen (Root Edition)

The final customization step offers **Home screen name**. Leave the field blank
to keep the current name. Enter `Home` explicitly to reset it. For scripted
installation, use `cytv install --edition root --tv-name "Living Room"`.
Names can contain up to 48 Unicode characters.

After installation, the installer requests the name in Clean Your TV and
attempts to update the existing primary launch point in LG Home. It reports the
launch-point readback separately. A full Root reinstall may reset the prior
name before customization. Display and persistence on consumer webOS
remain to be verified on a Root TV.

<a id="installer-update-check-unreleased"></a>

## Installer update check

Before a new installation, the computer installer checks GitHub's latest stable
release and compares its installer version from `BUILD-INFO.json` with the running
installer. If newer, choose **Open GitHub and download the latest version** to open
the release page and stop this installation, or **No, install this version** to
explicitly continue with the embedded packages. It never replaces itself or
silently switches packages. The terminal also prints the download link.

Network, rate-limit, TLS or invalid-metadata errors show an unavailable-check
notice and allow installation to continue. Requests use HTTPS with a three-second
timeout per request; no TV data or credentials are sent. Pending operations and
maintenance/recovery commands skip this check. Non-interactive installation stops
when a newer installer is found unless `--use-bundled-version` is explicitly given;
`--yes` alone does not authorize using an older installer.

[Documentation](README.md) · [Graphical installation](INSTALL.md) · [Help and feedback](FEEDBACK.md)

This is an advanced reference. Use the graphical installer for the normal setup path.
No-root and Root are equal options for different TV setups. Choose No-root for LG Developer Mode or Root for existing root SSH access. Compatibility and test coverage remain specific to each edition.

For double-click setup without a terminal, use the [desktop application](DESKTOP_INSTALL.md).

`cytv` is one terminal wizard for **No-root Edition** and **Root**. Native
builds embed the TV packages, the computer Python runtime and SSH/control libraries.
The optional TV ARMv7 Python archive is downloaded separately on demand. End users
do not need Git, Node.js, Python, Bash, Zig or a separate SSH client.

This is a new installer, not an expansion of the hardware compatibility claim.
Hardware evidence remains scoped to the documented models. See the [1.6.0 acceptance scope](history/2026-11-02-release-1.6.0-final-acceptance.md) and available packages on [GitHub Releases](https://github.com/Razdva122/clean-your-tv-lg-webos/releases). Source/automated checks cannot replace real TV acceptance.

<a id="visible-tv-checks-unreleased"></a>

## Visible TV checks

Console, desktop and Android installers show the existing prerequisites one by
one: SSH sign-in, edition-specific runtimes, webOS tools/directories, routing
conflicts and Helper readiness where applicable, followed by control pairing and
inventory during installation. Each row has a text status as well as a visual
marker. Results remain visible after failure; subsequent steps stay **Not checked**.
An interrupted probe is **Could not verify**, not evidence of a missing runtime.

In published v1.12.1, Root setup continues with a warning if TV inputs cannot be read but the application list is valid. Inputs may be missing from Home; a failed or empty application list still stops setup. Save the diagnostic report if the warning persists. The combined inventory check remains **Could not verify**, rather than claiming that the input read passed.

Python and Node.js checks concern the **TV**, not the computer running cytv.
Root setup can prepare private Python only when its other prerequisites pass;
`doctor` does not prepare a runtime or request control pairing. A failed runtime
check does not justify deleting profiles, resetting pairing or re-rooting. Save
the diagnostic report and identify the failed requirement first. These rows reuse
the existing probes; they do not add TV changes or establish hardware acceptance.

In 1.6.0, Root setup also reads the required Home Settings and Home Profiles
interfaces before private Python/package preparation. Negative, malformed or
unconfirmed replies stop setup; failed prerequisites remain first in view.
An absent Settings Home override is allowed with readable effective profiles.
Passing these reads does not establish firmware compatibility or physical Home
operation. Root Doctor adds these reads only without pending state; normal
maintenance/recovery admission remains unchanged.

Console, desktop and Android show localized advice for known connection failures,
distinguishing SSH access, Root credentials, Developer Mode Key Server and pairing.
Pending operations and trust failures retain their safety boundaries. Advice does
not retry, reset trust, delete profiles or authorize recovery. Unknown failures
retain the original report path. Save the report before any separately verified
recovery; see the [preflight and guidance contract](development/INSTALLER-PREFLIGHT-HELP.md).

<a id="package-startup-and-physical-home-checks-unreleased"></a>

## Package, startup and physical Home checks

After new setup or separately confirmed Root setup completion, three result rows
remain separate: **Installed packages**, **Startup readback**, and **Home button —
your observation**. Package verification is not a launch result. A submitted
launch with an unknown response is distinct from an accepted request.

No-root makes one optional, read-only, five-second existing Helper process probe
after successful setup. A process observation does not certify controller/relay
health or physical Home interception. Missing processes or probe failure remain
unverified and cannot undo installed packages. Root reuses its existing guardian
and Home-route readback without an additional activation or status operation.

Open another TV app and briefly press Home once, then report the observed result:
CYTV Home opened, LG Home/no expected response, or **Not tested / skip** (default).
`--yes` cannot supply this observation; noninteractive setup leaves it untested.
EOF/Ctrl+C here skips this optional check after installation, without recovery or
reinstallation. The response is local and explicitly owner-reported, not an
automated physical test or permission to publish. Failed/skipped Home results
preserve installed packages and prioritize report export. Other controls, audio,
standby, cold boot, OTA and rollback remain separate untested scenarios.

After a successful install with verified packages and startup, the interactive
console prints an optional GitHub star invitation and the project URL. The
Home answer is independent. No reply is required. `--non-interactive` and
`--result-json` omit the invitation.

Reports revalidate only fixed `tv.setup_outcome` fields and check statuses.
Follow-up Status/Doctor do not inherit an earlier owner's Home observation or
use it as recovery/installation authority. [Evidence contract](development/INSTALLER-OUTCOMES.md).

## Run

Download the console executable matching your computer from the
[latest release](https://github.com/Razdva122/clean-your-tv-lg-webos/releases/latest).
Development artifacts are also available from the **cytv standalone builds** workflow. Supported build targets are Windows x64, Linux x64, macOS ARM64 and macOS
x64. Linux builds use Ubuntu 22.04; macOS builds use macOS 15. Older desktop OS
compatibility is not established.

For a graphical window, Linux uses `cytv-linux-x64.deb`; the standalone
`cytv-linux-x64` is this CLI. Windows provides
`cytv-windows-x64-desktop.zip`, extracted with **Extract All** and launched via
`cytv-desktop/cytv-desktop.exe` with its `_internal` folder intact.
See [desktop setup](DESKTOP_INSTALL.md).

Windows CLI: download `cytv-windows-x64.exe` and open it, or run it from PowerShell.
If you rename it to `cytv.exe`, use that name in the command examples. The console stays open after
the wizard when launched without arguments. macOS/Linux: open a terminal in the
download directory, restore executable permission if your ZIP extractor removed
it, then run:

```sh
chmod +x cytv
./cytv
```

The macOS build is ad-hoc signed by the freezer, not Developer ID signed or
notarized. Windows publisher signing is not configured. Downloaded executables
may require the operating system's normal approval for an unidentified developer.
Do not disable system-wide security settings.

## Root updates included

Root with System Profile includes Root Updater. During setup the installer adds
Root Home, prepares its exact package as the rollback baseline, registers the
independent updater and boot recovery worker, and verifies the service before
enabling Root Home. No separate updater command is needed for recovery.
With Node.js 8+ and System Profile, compatible edition updates become available
in Settings → Software updates after the separate System Updater setup below.
Root on Node.js 0.12.2 and experimental compositor Home are recovery-only.
Compositor Home uses its own recovery support and omits Root Updater.

**Root (experimental)** is an exception. Setup omits both updaters. If the
version summary shows that label, skip `enable-system-updates` and `update-root`.
Read the [experimental Root instructions](UPDATES.md#experimental-root) before
choosing a reinstallation.

If updater setup or verification fails, activation stops with LG Home selected
and the operation receipt retained. Run `cytv status` and inspect the retained
setup state before retrying; an interrupted setup is not automatically replayed.
Use [the update method for your installation](UPDATES.md#choose-your-update-method)
or recovery if the updater is broken. A confirmed Root reinstallation removes
the previous installation and saved preferences.
Infrastructure migrations can still require a computer. This combined flow needs
real-TV acceptance; automated tests do not establish hardware compatibility.

## Installation wizard

In 1.6.0, `cytv recover` reviews an interrupted setup/removal for
the same saved TV. Desktop and Android expose **Review recovery options**. A
pending `install` enters this journey and then returns; no new installation
starts automatically, even after successful cleanup.

The check itself and each offered change require separate default-No confirmation,
including with `--yes`; noninteractive recovery stops. Root checks may run verified
support code. Only verified Root/updater state permits separately confirmed Home
activation. In 1.6.0, No-root removal requires the package-service idle guard
before the offer and again at mutation; unknown removal outcomes or conflicts
stop before cleanup. The installer can omit that global check only for
an original No-root `uninstall / pending` journal proving no package request was
submitted, without prior operations or unexpected fields. See the
[pre-submission recovery boundary](RECOVERY.md#no-root-removal-stopped-before-package-submission-unreleased). Removing packages may reset Home preferences.

Unknown/denied/busy/incomplete state retains all recovery records and offers the
current attempt's report (`action`/`phase`: `recover`). It never recommends blindly
repeating Remove, deletes a receipt, infers transaction completion from app lists
or starts a new setup. Inspect reports before sharing. Report export remains
optional and cannot invalidate successful TV work. No new endpoint, permission
or persistent recovery-authority state is introduced. #201's missing package
terminal evidence and #216's original device failure remain unresolved.

Developer Mode key failures include a safe `connection` object in diagnostic
JSON: `protocol: developer-key` and an allowlisted `reason_code`:
`key-server-unavailable`, `response-redirect`, `response-size`, `response-format`
or `key-unlock`. Reports never contain the response, private key, passphrase or
remote exception text. `key-unlock` does not prove an incorrect passphrase: a
damaged or unsupported key can fail in the same parser. Enter the current
six-character Developer Mode passphrase exactly, including letter case; if the
failure persists, compare key retrieval with LG's official CLI. Do not attach
private keys or passphrases to an issue.

After connecting, cytv shows the installed and bundled versions for Home and
Home Helper (No-root), Root and Root Updater (standard Root), or just
**Root (experimental)**. Review the versions before installation. Even when
the version row says **Update**, a **Reinstall Root?** prompt means full
replacement. It requires separate confirmation even with `--yes`.

The wizard separates steps with headings, whitespace and numbered options.
On an interactive terminal each major step starts a fresh screen; scrollback is
retained. Questions begin with `>`. Bold uses the terminal's own foreground color,
so it works on light and dark themes. Redirected output and `TERM=dumb` remain
plain text; `NO_COLOR` disables emphasis. Paragraphs wrap to the terminal width.

The opening screen searches for LG webOS TVs on the local network for a few seconds.
Choose a TV by number. If there is exactly one result, Enter selects it.
Use `r` to search again or `0` for manual entry. The list includes the TV's name/model when available and its address.
The search uses LG's SSDP service on active local IPv4 interfaces, including when
a VPN changes the default multicast route. Discovery never pairs, installs or
changes the TV; SSH identity verification still happens later.

Keep the TV on and connect both devices to the same home network. Allow Local
Network access for cytv or the terminal if the OS asks. Some VPNs, firewalls, guest
Wi-Fi and router isolation still block discovery. If nothing is found, the wizard
offers retry or manual entry immediately. `--no-discovery` skips the search;
`--host`, saved profile reuse and `--non-interactive` do not broadcast.

Manual entry shows a short explanation of where to find the TV's IP address:
Settings → All Settings → General → Network, then Advanced Wi-Fi Settings or Wired
Connection (Ethernet). Older TVs may place Network under Connection. Read the
address without editing network settings. See [LG's network menu guide](https://www.lg.com/us/support/help-library/lg-tv-how-to-manually-change-the-dns-server-settings--20150576570174)
for model/version differences.

Type `r` at the address question to retry discovery (unless disabled), or `?` to
show help and the guide link. A blank/invalid address or menu choice can be corrected
in place; it does not generate a bug report.
`q` or Ctrl+C cancels a normal question. Password questions use Ctrl+C to cancel;
typing is hidden, with an explanation of which password/passphrase is needed.
Existing profiles appear in a selection menu during installation, including an
option to add another TV. Private key paths accept quoted/dragged files and explain
what to do if the file is not found. Final confirmation shows the TV and edition;
installation uses `[Y/n]` (Enter continues). Removal and restore still require an explicit yes.

1. Select a discovered TV (or enter its address manually). The wizard checks SSH
   banners on port 22 (or the supplied custom Root port) and Developer Mode port
   9922, without signing in or sending commands. Root SSH suggests **Root**; if it
   is not detected, the default is **No-root**. A closed port does **not** prove
   the TV is unrooted; SSH may be disabled or use another port. Choose manually
   when needed. Explicit `--edition` and saved profile reuse skip this check.
2. Read the requirements and accept the installation summary.
3. For a previously known TV, cytv verifies its remembered key automatically.
   It also reuses exact host/port records from `~/.ssh/known_hosts`, including
   hashed hostnames; an existing cytv pin takes precedence. On first connection,
   confirm **Connect and remember this TV?** only for your own TV on a trusted
   home network. Enter confirms (`[Y/n]`); `n` or `q` cancels. There is no required SHA256 copying; `?` shows the
   fingerprint for optional comparison with an independently trusted connection.
   This first-use approval establishes trust; it cannot independently certify an
   unknown TV. A changed saved key or a matching revoked trust record is blocked
   before sign-in, without a confirmation override. For `ssh-identity-changed`,
   stop and follow [changed SSH identity recovery](RECOVERY.md#ssh-identity-changed);
   no supported automatic re-trust command is supplied.
4. **No-root:** enable Developer Mode and Key Server on the TV, enter its passphrase
   when requested, then accept the separate remote-control pairing request on TV.
   **Root:** after host-key verification, cytv first tries automatic sign-in:
   a saved/explicit identity, or passwordless login followed by up to three keys
   from the running SSH agent. Only if these attempts fail does the wizard offer
   a root password or private key file. A successful file choice is remembered
   for this TV; rejected keys are not saved. Encrypted keys still need their
   unlock passphrase. No passwords are guessed and no directories are scanned
   for keys. `--identity` explicitly selects a key and bypasses other methods.
   If an agent cannot sign, the wizard closes that session and offers a manual
   sign-in choice, then makes one fresh connection with automatic methods disabled.
   Connection loss/timeouts stop authentication; they do not trigger more key or
   password attempts. Host-key verification also applies to the new connection.
   The wizard never obtains root or installs Developer Mode onto a rooted setup.
   Root privileges and the required webOS environment are verified after login.
5. Fresh applications, icons and inputs are read from the TV; packages are
   personalized locally. No personal inventory is included in distributed builds.
   If a first No-root setup warns that it could not read HDMI inputs, it can
   continue with the applications it found.
   Keep the TV on with its Home screen visible. Some TVs keep SSH active in
   standby but reject the remote-control connection with `1008 / EWS`. The wizard
   then asks you to turn on the TV with its remote and press Enter to check again;
   `q` cancels. This retry covers only pairing/inventory, before package installation.
   Noninteractive mode stops with a clear error instead. No automatic wake command
   or retry of package changes is sent. Saved pairing tokens avoid repeated TV
   approval when still valid.
6. The wizard installs and verifies the edition. No-root requests Home Helper
   launch. Root installs recovery before changing system Home.
7. Root installation verifies recovery, stops the old No-root Home Helper,
   enables persistent Home control and opens Clean Your TV Home automatically.
   The installer verifies routing, the recovery guardian and persistent intent
   before reporting **Root is ready**. Turn **Change Home** off, use three short
   Home presses within two seconds, or `cytv restore` to revert.

The old Helper is disabled at startup and stopped through its existing control
command; its files and stop latch remain available. If it cannot stop automatically,
the interactive wizard asks you to press Home three times within two seconds and release all
buttons, then retries the stop step before continuing. Noninteractive runs stop
with instructions. Root activation never bypasses the Helper idle check.

If activation or opening Home cannot be confirmed, cytv keeps an activation receipt
and recovery data. Use `cytv status` to inspect the outcome or `cytv restore` to
return to LG Home. A verified active state resolves the receipt. If the launch acknowledgement was
lost, status reports the screen launch as unconfirmed and asks you to press Home.
An uncertain enable or launch is never automatically retried.
Manual installation with `deploy.py install` still installs recovery only; see
[manual installation](MANUAL_INSTALL.md) for the separate activation step.

If Root is already installed, the wizard checks its deployment and recovery before
reading a fresh inventory. A separate **Reinstall Root? [y/N]** question describes
the replacement; `--yes` never accepts it, and noninteractive installation stops.
Enter leaves the existing deployment unchanged without generating an issue report.
An incomplete deployment must be recovered first, rather than overwritten.

After explicit approval, cytv prepares and validates the replacement bundle locally,
restores LG Home, removes the previous Root through its existing recovery driver,
then verifies removal before archiving its recovery directory on the TV. Root
preferences may be reset; other TV apps stay installed. Recovery archives have names
like `/var/lib/clean-your-tv-root.archive-<random ID>` and are never deleted by this
flow. Retained state from a previously completed removal can be archived without
submitting removal again. If old Root processes remain, restart the TV using its
remote, wait for LG Home, then rerun cytv. The archive guard checks processes,
package/routing/registration absence and completed recovery; it never kills processes
or bypasses a conflict. Interrupted archive submission is reconciled by `cytv status`
using the recorded destination and state identity before installation can continue.
Reinstallation uses a fresh inventory; `--migrate-home` is refused for that flow
so an invalid migration source cannot be discovered only after removing old Root.

If Root setup verifies a supported handoff from another Home integration, confirm
**Replace the current Home integration?** to restore and recheck LG Home before
installation. Declining keeps the current Home. This choice requires interactive
confirmation even with `--yes`. If the installer cannot verify a safe handoff, use
the existing integration’s own procedure to restore LG Home.

No-root replacement tries to stop a running Helper and verifies that it exited.
If Helper is still running, press Home three times within two seconds (older Helper:
hold Home for two seconds) and recheck. An unknown process state blocks replacement.
A Stop stays in effect after installation; use **Start Helper** on the TV to resume.
Installing Root keeps the ordinary Home files but stops and disables its Helper before
activation. `--migrate-home` explicitly imports an existing Home
profile/packaged inventory instead of reading a fresh SSAP inventory:

```sh
./cytv install --host 192.168.1.50 --edition root --identity ~/.ssh/tv_key --migrate-home
```

`--home-manager home-chooser` installs Root for
[Home Chooser](INSTALL.md#home-chooser) (**Home Chooser Home Replace**): Change
Home is never turned on, and installation stops until LG Home is selected in
Home Chooser. Install Home Chooser from Homebrew Channel and open it once first;
without it the option is an unmet prerequisite and installation does not start.
The option also applies to Root reinstallation. With Home Chooser installed,
interactive setup offers the choice before removal and preselects the mode
recorded on the TV. With `--yes`, setup keeps a valid choice, uses CYTV Home
Replace if the record is absent and asks if the record cannot be read.
You still need to confirm reinstallation.

Only the desktop wizard saves the choice across interrupted removal. When
continuing in that wizard, use the same choice. If you start a new CLI setup
after verified removal, select Home Chooser again or pass
`--home-manager home-chooser`. With single-tile setup, choose on the TV review screen.

Before daily use check arrows/OK, short Home, in-app Back and exit confirmation,
volume/pointer, standby/wake and cold boot. Both editions use three short Home presses within two seconds for emergency exit.

<a id="candidate-shared-root-operations"></a>

## Shared Root operations

Root installation and complete removal in the published installer use the shared
on-TV coordinator. The separate CYTV Installer client for Homebrew remains
[unreleased](../homebrew/README.md); its source uses the same coordinator. The normal cytv platform/edition choices,
SSH trust and No-root flow remain. A current verified product can be inspected,
restored and removed across either client without reinstalling or resetting its
profile. Older or uncertain infrastructure is not silently migrated.

Run `cytv status` first after interruption, then use restore/diagnostics as needed.
The offered **Finish Root setup** action verifies completed package/recovery
setup and then performs explicit activation; it does **not** restart an incomplete
worker. The on-TV UI's Continue action is limited to proven final readback. For
other recognized interrupted stages, the source setup CLI provides
[`--operation` plus `--resume`](MANUAL_INSTALL.md#candidate-shared-product-continuation)
using the original stored snapshot and lease. No generic clear-lock, reset or
blind retry is supported. Keep journals and private recovery material.

Homebrew upgrades the separate Installer, not the installed product. System
Updater preparation remains an explicit optional action; complete signed product
updates keep their existing updater. Installer-only deletion leaves the product
installed; use complete-product removal to restore LG routing and clean owned
packages/private startup wrappers while retaining recovery evidence and referenced runtime
slots. See [candidate requirements](INSTALL.md#candidate-on-tv-root-installation).

## Maintenance

```sh
./cytv status
./cytv doctor
./cytv debloat
./cytv restore
./cytv uninstall
./cytv enable-system-updates --edition root
```

Saved profiles keep subsequent commands short. Multiple profiles show a numbered
selection; `--host`, `--edition`, `--port` and `--identity` select explicitly.
Options work before or after the command. `restore` restores LG Home behavior
without removing applications. `uninstall` restores before requesting removal and
checks application, service and package absence. The published Root installer
retains recovery evidence and referenced runtime data; do not delete it to force
reinstallation. See [Root rollout](../root-edition/ROLLOUT.md).

`cytv debloat` opens an interactive selection of LG settings on the saved TV
connection. Choose the settings and confirm the selection. No-root may need
settings pairing on the TV. Results and a diagnostic report are shown after the
attempt. If an earlier operation is unresolved, run `cytv recover` with the
original saved connection first.

In published v1.11.0 and later, explicit `cytv uninstall` confirms one cleanup
goal on the saved connection, removes known present project items and skips missing
ones, including after failed or partial setup. Old pending or unknown install
success does not require completing that installation first. When asked, disconnect
and reconnect TV power, wait for the network, then run `cytv uninstall` again
(**Try again** in desktop/Android) for the final sweep. Standby/Quick Start does
not satisfy the checked boot change. Connection loss offers the same retry; actual
busy work or access denial keeps its specific wait/access guidance. Final success
requires both removed and verified-clean proof; see
[removal](RECOVERY.md#next-candidate-original-operation-recovery-and-full-removal).

`--yes` accepts the install/restore/removal summary only; it never accepts SSH trust. `--non-interactive` rejects local input prompts and requires
previously established host trust and usable credentials (saved/explicit key,
SSH agent or TV passwordless login). It never opens the fallback credential menu.
An encrypted key still needs interactive unlocking. Interactive
TV pairing may still be required for installation; use the wizard for first setup.
`--check-payload` verifies embedded assets without connecting to a TV.

## Enable whole-edition updates (1.1.0)

For standard Root with an existing trusted root SSH connection, use
`cytv enable-system-updates --edition root`. For No-root on a rooted TV,
use `cytv enable-system-updates --edition no-root --connection root-ssh`
with an existing trusted root SSH connection. For a matching multi-tile
Home and Helper pair, this command installs the bundled Home Updater if
missing, verifies it, then captures all three packages for rollback. It leaves
Home, Helper and their pairing in place. If setup is interrupted, check status
with the same installer before continuing. A Developer Mode connection as `prisoner` cannot provision the supervisor.
This explicit computer-assisted action provisions the independent System Updater
supervisor and captures the installed rollback baseline. It needs root, Homebrew
services, TV Node.js 8+ and suitable Python 3.9+. Eligible TVs can receive
Python during setup. Root also requires System Profile. On Node.js 0.12.2 or
experimental compositor Home, keep the saved connection for recovery.
An unrooted TV continues using computer updates.
It refuses conflicting legacy transactions, unknown outcomes and existing
supervisor state. An app-only legacy OTA does not install this infrastructure.
See [Root system updates](../root-edition/UPDATES.md) and [No-root updates](UPDATES.md).

To prepare only the pinned runtime download without contacting a TV, run:

```sh
cytv --prepare-python-runtime --data-dir /path/to/private-cache
```

Use the same private data directory for setup. This optional ARMv7 runtime needs
a compatible TV loader/libc and additional staging space; it does not replace
Node.js, root services or input compatibility. [Runtime details](OPTIONAL-PYTHON.md).
Status, doctor, restore and uninstall never download a new interpreter.

<a id="candidate-root-system-updater-replacement"></a>

## Homebrew Root OTA reader

The console command `cytv upgrade-root-reader` is for maintainer testing
on original Homebrew Root installations with Home Chooser. See the
[reader transition procedure](development/SYSTEM-SELF-UPDATE.md#homebrew-root-reader-transition)
for the two required Setup archives, installation checks and recovery steps.
Use `cytv upgrade-root-reader --packages DIRECTORY --verify-packages` to
validate both files without contacting a TV. The command never installs
Home or starts an OTA update. Live migration and rollback still need
verification on an eligible TV.

## Root System Updater replacement

The current installer can replace System Updater 1.2.12 with 1.2.13 on an
ordinary Root installation that still uses its bundled engine. Finish any
pending recovery, choose **Return to LG Home** and use the existing trusted
Root connection.

```sh
cytv replace-system-updater --edition root
```

Confirmation defaults to No (`--yes` accepts the summary). The installer
checks the installed package, registration, engine and recovery records,
then archives the old supervisor state. Root packages, launcher storage and
the saved profile stay in place. A legacy Root Updater transaction or backup
blocks replacement even if complete. Keep it for review.

For an earlier transition or interrupted replacement, see
[replacement and recovery](RECOVERY.md#replace-the-root-system-updater-candidate).
Resume with the exact installer that started the operation.

### Root compatibility and startup maintenance

Choose `--edition root`. The installer selects the runtime. On Node.js 0.12.2
review the limitations interactively, even when using `--yes`. Keep the saved
connection for status, repair and removal. Older profiles and the aliases
`--root-variant node012-beta`, `migrate-root-beta` and `--rollback-beta-startup`
remain valid. A saved profile or a command-line option cannot grant consent.

For an eligible retained Node.js 0.12.2 compositor installation, turn **Change
Home** off and run `cytv migrate-root-startup --edition root`. Use the same
command with `--rollback-root-startup` to restore the prior startup runtime
when an inverse is available. This operation keeps the installed app version
and settings. Signed product updates via `update-root` require a compatible
supervisor and remain unavailable on this runtime.

## Interrupted operations

Starting the CLI without a subcommand means `install`. When an unfinished
installation redirects it to Recovery, the interactive console also shows a
separate removal command for the saved edition and connection, for example:

```sh
cytv uninstall --edition root
```

To request removal, exit recovery and run the displayed command using the same
executable and saved TV connection. Retain any custom `--data-dir` option.
Removal requires separate confirmation and removes installed CYTV components,
including No-root Home/Helper and saved preferences. The hint itself does not
start removal or discard recovery records.

If connection stops at `ssh-connect` with `ssh-identity-changed` /
`BadHostKeyException`, recovery has not inspected the TV. Preserve the saved
profile and pending receipts; follow [independent identity verification and
trust-recovery limits](RECOVERY.md#ssh-identity-changed) before further recovery.

A private local receipt is synchronized before installation/removal, and
recovery attempts have separate receipts. A failed command never means a package
was not installed. **Do not delete journals or rerun installation blindly.**

In 1.6.0, choose `cytv recover` to review allowed actions
with separate confirmation. `cytv status` remains a state check. No-root status
keeps an interrupted install/removal receipt unchanged. Matching versions,
installed files/hashes or absent apps do not prove that the original installer
transaction terminated or that service registration completed. There is no
supported file-only reconciliation for a denied/unknown installer outcome.
Root reconciliation still requires its terminal deployment stage and verified
recovery integrity. See [No-root authority limits](development/NO-ROOT-PACKAGE-AUTHORITY.md).

Recovery continuation requires its original installer-idle proof and does not
repeat an uncertain removal. Published v1.11.0 explicit `uninstall` checks current project presence, uses the actual
restart checkpoint and verifies final absence as described above. It does not
infer the outcome of an old vendor request or bypass a currently active worker,
real OS busy condition, access denial or foreign ownership. Setup continuation
and recovery retain their own admission checks. `restore` remains available;
retain original reports and follow the edition's [recovery instructions](RECOVERY.md).

Optional early input restoration is tracked separately. A rejected registration
uses the guarded fallback. Rejection alone does not establish that an older
registration is absent: an EIM input-list readback establishes absence when
available. An unknown EIM result still requires confirmed cleanup before uninstall.

## Interrupted standalone Root update

```sh
cytv recover-root-update --edition root
```

Use the saved Root SSH connection. The command checks the original evidence and
runs a separately observed installation of the retained update. Wait for the
launcher readiness result in the CLI. Follow the
[interrupted Root update instructions](RECOVERY.md#interrupted-standalone-root-update)
for prerequisites and what to do if recovery stops.

## Standalone Root Updater rollback readiness

```sh
cytv recover-root-rollback --edition root
```

This command uses an existing trusted Root SSH connection to recover the
standalone Updater's `restored profile readiness unconfirmed` timeout after a
verified rollback. See [Standalone Root Updater rollback readiness](RECOVERY.md#standalone-root-updater-rollback-readiness).

<a id="candidate-root-system-rollback-readiness"></a>

## Root System rollback readiness

With a matching published installer, after a verified Root System rollback reaches a
launcher-readiness timeout with all package installers completed, use the same
saved/trusted Root connection:

```sh
cytv recover-system-rollback --edition root
```

Normal connection options such as `--host`, `--port`, `--identity`, `--data-dir`
and `--non-interactive` remain available. This is a Root-only maintenance command,
not an installation retry. It verifies retained evidence, requires the restored
launcher's genuine authenticated readiness within a fresh 120-second window, and
keeps a durable audit. Unknown installer results or changed/conflicting state stop
recovery. Packages, pinned supervisor code/keys and an explicit Home-off choice
are preserved. Ordinary retries resume the same unexpired attempt without
extending its deadline. After diagnosis, `--new-recovery-attempt` explicitly opens
a new audited attempt only after the old 120-second deadline expires, with no
accepted health receipt and no unknown installer outcome. It archives the entire
old audit under its UUID and hash before creating a fresh UUID/window; it never
automatically chains attempts. Completed recovery is idempotent and does not roll
over. The normal confirmation defaults to No; state checks still apply. See
[the recovery procedure and limits](RECOVERY.md#root-system-rollback-readiness-candidate).

## Report a problem

Every failed connection/install/recovery step prints the error, an
[issue link](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/new) and a
private `reports/diagnostic-<id>.json` file to attach. It contains the cytv version,
desktop OS/architecture, edition, action, failed phase, pending action/stage and
stack **file/function/line locations**. It excludes exception text, source lines,
locals, addresses, identity paths, credentials, app lists, environment and raw TV
logs. No report is submitted automatically.

In v1.13.0 (#311), the existing No-root inventory read adds aggregate
`tv.icon_inventory` counters for embedded/fallback icons, missing/rejected icon
URIs, failed downloads and unsupported image signatures. No addresses or app
identities are included; no extra TV reads are performed. These fields describe
the captured installer read, not live Home rendering or a physical Home-button
result. [Field definitions and limits](development/INSTALLER-DIAGNOSTICS.md#no-root-icon-inventory-next-candidate-311).

In 1.6.0 (#200), host private-Python acquisition failures add only an allowlisted
`python_cache.reason`. See [cache failure categories](OPTIONAL-PYTHON.md#unreleased-host-cache-failure-categories-200).

Since 1.2.0 (#51): a definite Luna rejection adds a `luna` object with a fixed
operation category (`package-install`, `package-remove`, `package-status` or
`luna-call`), signed 32-bit numeric `error_code`, `details_error_code` and
`status_value` fields, a boolean `return_value`, and an allowlisted package
`state`. Missing/invalid numbers and results are `null`; unrecognized states are
`unknown`. Decimal numeric strings are normalized to numbers. Raw TV error text,
URIs, package IDs, paths and reply bodies are never exported. The existing
phase (for example `install-helper`) identifies which step failed. This improves
diagnosis without retrying a failed operation or claiming that issue #51's
installation failure is fixed.

Root diagnostics report individual requirement results as `pass`, `fail` or
`unknown` in `tv.root_requirements`. SSH command failures can include a safe
numeric `ssh_command.exit_status`; neither credentials nor raw remote output are
included. A Python failure does not establish that the other Root requirements
passed. Report the actual failed checks, TV model and firmware.

SSAP connection reports can also include a numeric WebSocket close code and an
allowlisted reason such as `tv-not-ready`. Raw close reasons remain excluded.
Pairing and inventory failures explicitly state that installation has not started.

An empty or OS-blocked discovery search is handled by retry/manual entry without
generating an issue report. Unexpected discovery failures use the usual report path.

You can also generate a report explicitly:

```sh
./cytv doctor --report
```

Review the report before posting. Add the TV model and firmware, the steps you
followed, the expected result and actual behavior. The **cytv installer problem**
issue form asks for these details. If reporting from a terminal, remove addresses
and key paths from the command you paste. Keep the full private state and TV
journals locally for recovery; attach only the diagnostic report.

## Private data

Default local profile locations:

| Desktop | Directory |
| --- | --- |
| Windows | `%LOCALAPPDATA%\CleanYourTV` |
| macOS | `~/Library/Application Support/CleanYourTV` |
| Linux | `$XDG_DATA_HOME/cleanyourtv`, default `~/.local/share/cleanyourtv` |

Profiles are isolated by TV address, SSH port and edition. Keys and pairing tokens
are saved as private files; POSIX files use mode 0600 and directories 0700. On
Windows the default location inherits the user's profile ACL. If using `--data-dir`,
choose a directory accessible only to your account. Do not publish profile folders,
pairing keys or device inventories. No credential is placed in a subprocess command
argument. Error output never includes an unfiltered remote exception/traceback.

The SSH transport pins host keys. The SSAP and icon connections use the TV's local
self-signed HTTPS endpoint, as the existing installer does; use a trusted LAN.
Icon retrieval is limited to the selected TV host, has size/time limits, refuses
redirects and falls back to an embedded icon on failure.

## Interrupted Root removal with original package IDs

For maintainer review of a pending compositor removal such as
[#143](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/143),
match the package generation before staging support. A fresh installer can
check certain **completed** receipts from before the rename. Its removal
targets use the new IDs. An unfinished removal of `com.cleanyourtv.root.preview`
still needs the original IDs and the current recovery code.

Use the [build prerequisites](#build-from-source) in a reviewed checkout.
Build the host and payload together with the default builder, omitting
`--clean-install`. For the Node 8 compositor path use the ordinary `root-c1`
bundle. The Node 0.12.2 variant below is a separate case.

```sh
python scripts/build-cytv.py --payload-only
python -m cytv --check-payload
python -m cytv --check-runtime
python -m cytv.gui --smoke-test
```

Check that `build/cytv/payload/root-c1/release.json` identifies
`com.cleanyourtv.root.preview` and that the packaged
`root-updater/clean_removal.py` matches `root-edition/clean_removal.py`.
The corresponding `root-c1/runtime/c1_keyfilter.py` must match
`root-edition/runtime/compositor_home.py`. A valid inventory alone does
not distinguish package generations.

These checks do not authorize a TV operation. Preserve the saved account,
Root connection, removal intent and original lease. If the installer cannot
verify the stock Home route and visible surface, retain the pending removal.
Do not edit receipts, substitute packages or begin a new installation.

## Legacy Root Beta recovery build

The next standard installer includes a removal-only bundle for an
[interrupted Root Beta submission](RECOVERY.md#check-an-unverified-root-package-request-on-nodejs-0122).
Check the packaged installer offline with
`cytv --check-payload --root-variant node012-beta`. This checks the inventory.
It cannot establish the state of a TV.

The clean builder compiles the original compositor and removal coordinator
before binding the new package IDs. The outer inventory covers both bundles.
The installer uses the embedded coordinator only for recovery. The normal
install selector cannot offer a new Root Beta installation. Keep the original
Root connection and data directory. No separate installer is required.

## Build from source

Developers need Git, Python 3.11+ and the build requirements. Zig is used locally
to compile the existing ARM32 helper. Node.js 20.19+ and npm build the compatible
TV web assets; run `npm ci` before the commands below. See [TV web build](TV-WEB-BUILD.md).

```sh
python -m venv .venv-cytv
# macOS/Linux:
.venv-cytv/bin/python -m pip install -r cytv/build-requirements.txt
.venv-cytv/bin/python scripts/build-cytv.py
# Windows:
.venv-cytv\Scripts\python -m pip install -r cytv\build-requirements.txt
.venv-cytv\Scripts\python scripts\build-cytv.py
```

Output is `dist/cytv` or `dist/cytv.exe`. Build each target natively; PyInstaller
does not turn a macOS executable into a Windows/Linux executable. The workflow
does this in four separate jobs. Use a fresh virtual environment: build requirements
select binary `cryptography` wheels with their own static OpenSSL rather than a
source build that can conflict with Python's bundled `libssl` on Intel macOS.
An already installed source build is not replaced by pip's binary-only option;
recreate the environment if the runtime check fails.

Both console and GUI builders run `--check-payload` and the internal offline
`--check-runtime` probe on the frozen executable before packaging succeeds. The
runtime probe loads Python TLS and SSH dependencies, signs/verifies RSA and
Ed25519 data, encrypts/decrypts AES-GCM data and derives a bcrypt key. Dependency
load errors fail the build with their original exception; these checks do not
connect to a TV, read connection profiles or publish a release. GUI startup smoke
remains a separate check. A focused Intel macOS PR workflow freezes both actual
entrypoints without a TV payload and runs the same probe before integration.
This fix for issue #93 shipped in 1.4.0; the original device result remains unconfirmed.

For source development, `python scripts/build-cytv.py --payload-only` prepares the
embedded assets, then `python -m cytv` runs the same wizard. Public payload sources
are limited to tracked application/service files and the existing Root builder's
explicit source inventory; ignored developer state is excluded. Checksums detect
payload corruption, not publisher identity. Updating `cytv` currently means
downloading a newer executable; this CLI has no automatic update channel.

References: [LG CLI protocol and commands](https://webostv.developer.lge.com/develop/tools/cli-dev-guide),
[LG Connect SDK webOS discovery target](https://github.com/ConnectSDK/Connect-SDK-Android-Core/blob/master/src/com/connectsdk/service/WebOSTVService.java),
[PyInstaller standalone operation](https://pyinstaller.org/en/stable/operating-mode.html).

For older No-root Helper releases (through 0.6.13), use the previous emergency gesture: hold Home for about two seconds. The updated Helper uses three short Home presses within two seconds.

## Release version checks

The production builder reads `release-versions.json` and rejects mismatched Home,
Helper, Root or cytv versions, including packaged service metadata. Build from the
release commit with `python scripts/build-cytv.py`; no separate local source tree
is required. The wizard has no trial or Keep step.

## Home button diagnostics

The console executable can collect the existing opt-in Home Helper recording
using its own saved No-root TV connection:

    ./cytv home-diagnostics --edition no-root

Use the platform-specific console executable name on Windows. With multiple
saved No-root connections, select the affected TV. With no saved connection,
follow normal address, trust and Developer Mode prompts; do not copy private
Android profile/key files to a computer. The Helper must already be running.
The default records one physical Home press. To reproduce a specific symptom,
add `--home-scenario live-tv`, `back-exit`, `after-standby` or `background-audio`
(for example, `./cytv home-diagnostics --edition no-root --home-scenario back-exit`).
The desktop and Android installers offer the same choices in Home button diagnostics.
Prepare the requested starting screen, confirm recording and wait for the instruction
before using the remote. For app exit, open the app from its tile in Clean Your TV
Home, then use short Back presses and confirm exit if needed. For the first Home
after standby, start after the usual wake, keep the initial screen and save the
first physical Home press for the prompt. Leave the remote untouched afterward.
Choose what you saw and, for the audio scenario, what you heard. Save the report.

The report includes the selected scenario and the Helper's available input,
power, launch and cached foreground records. The initial or last foreground may be
unknown. Back and audible playback are described by the owner's answers. A
standby run can be incomplete if the existing connection fails to return in time.

Home settings diagnostics (published in 1.4.0): a failed status read is shown
as unknown, with Change Home hidden until a valid response. This avoids showing
an unconfirmed off switch. It does not repair a firmware denial or unavailable
request-file transport, prove that Helper stopped, or automatically start it.

<a id="unreleased-optional-wam-cache-cleanup"></a>

## Optional WAM cache cleanup

`cytv clean-wam-cache --edition root` estimates Cache/Code Cache usage and available
`/var/lib` space, offers manual guidance and requires default-No confirmation.
It requests only `cache` and `codecache` through the TV's native WAM API; it does
not delete files itself. Session Storage and other app state are excluded.
`--yes` does not authorize cleanup; noninteractive mode and pending local operations
are refused. Cache rebuilding may slow the next app launch. No reboot, automatic
retry or setup resume occurs. See [scope, manual maintenance and evidence](WAM-CLEANUP.md).
The original cleanup action is included in published v1.11.0.
If the TV rejects `codecache` with error 3002 and a second prompt appears,
enter `y` to request only `cache`. Enter alone declines the request.

## Redirected Windows output and POSIX payloads (#107)

Published v1.11.0 preserves the stream's selected encoding and writes unsupported
console characters as backslash escapes (for example, `\u041f`) instead of failing
with `UnicodeEncodeError`. UTF-8 output keeps the original localized text. This
applies to help, errors and normal CLI output; it does not change TV settings or
saved JSON data. A UTF-8 terminal/log remains preferable for readable localized text.
Check the actual package version when comparing earlier installer behavior.

Windows source checkouts use LF for text through `.gitattributes`; binary assets
remain unchanged. `--check-payload` verifies file hashes and rejects CR characters
in loose or IPK-contained `.sh` scripts. It rejects a defective build rather than
rewriting a signed or published package. Rebuild installers from a fresh checkout;
do not edit installed recovery scripts or retained transaction files.

The separate Root routing/recovery incompatibility on BX/webOS 5 remains unresolved.
See the [investigation record](development/ISSUE-107-WINDOWS.md).
