# Install Clean Your TV

In Root Edition, set the **Home screen name** on the final installer page alongside theme and weather. Leave it blank to keep the current name.

> **Shared experimental compositor backend:** the installer selects this
> backend for both Root runtimes by verified capabilities, without an
> SDK/model allowlist. It requires fresh setup, confirmed absence of System Profile,
> a supported stock ARM32 Home implementation, vendor Qt filters, compatible
> emergency input and recovery. On C1, setup turns off GlassHouse Home when detected and replaces
> third-party compositor filters with LG's filters and CYTV. Experimental OTA is
> disabled; physical compatibility remains unconfirmed. See [scope and recovery](development/C1-NATIVE-GATE.md#unpublished-capability-based-compositor-admission-364).

Use **cytv** to install No-root or Root. It includes the computer runtime and TV
packages; no source build is needed. After setup, the computer can be switched off.
Download the [published release](https://github.com/Razdva122/clean-your-tv-lg-webos/releases/latest).
See [compatibility](COMPATIBILITY.md) for tested TVs and remaining limits.

## 1. Choose your edition

| Your TV | Choose | You need |
| --- | --- | --- |
| No existing root access | **No-root** | LG Developer Mode, Key Server and an active session |
| Already rooted | **Root** | Working root SSH and supported TV services/input |

Root setup does not obtain root or flash firmware. Do not enable Developer Mode
over an existing rooted setup, or run Root routing and No-root Helper together.
[Compare everyday controls and limits](EDITIONS.md).
Normal profile-based Root also requires working Settings Service and System Profile
Home interfaces (`com.webos.service.systemprofile`). The installer's
shared [compositor backend](development/C1-NATIVE-GATE.md) supports both runtimes only when System Profile absence and all native
Home, input and recovery requirements are verified. Embedded LG Home requires
a compositor adapter and checks specific to its factory implementation. This
fresh-install experimental path still has no target-TV physical acceptance or
normal OTA support.
Root access alone does not establish compatibility.

Choose **Root** for either supported runtime. The installer detects the TV's
Node.js version and selects the corresponding package. On exactly 0.12.2,
review the warning and confirm interactively. Hardware coverage is limited.
Signed product updates on the TV and from the computer are unavailable on
that runtime and on experimental compositor Home. Keep the saved connection
for recovery.

If the TV runs another known older Node.js version, or the
installer confirms an unsupported LG Home ribbon or missing native Home, it
checks whether **No-root** can run over your existing root SSH connection.
Choose it explicitly to continue with Home and Home Helper. This option does
not require Developer Mode.

If setup reports that Root cannot control Home, repeating the same Root setup
will reach the same stop. Use **No-root** if the installer offers it. If setup
could not verify a Home requirement, use the connection diagnostics or run
`cytv doctor`. If you already have unfinished Root setup or removal, use its
saved connection to review recovery first.

If No-root was installed again after full removal, switching to Root may require cleanup first. Back up Home preferences, choose **Uninstall Clean Your TV** with the saved Root connection and wait for verified removal. This also removes No-root Home and Helper. Then install Root; keep recovery records.

## 2. Prepare your TV and computer

Turn on the TV. Connect it and your computer to the same trusted local network.
Guest-network isolation, VPNs and firewalls can block the connection. Allow
Local Network access when asked.

### Set up Developer Mode (No-root)

<a id="set-up-developer-mode-no-root"></a>

1. On the TV, install **Developer Mode** from LG Apps.
2. Open it and sign in with an LG Developer account. Create an account at
   [LG Developer](https://webostv.developer.lge.com) if needed.
3. Turn on **Dev Mode Status**, let the TV restart, then reopen Developer Mode.
4. Turn on **Key Server** and leave Developer Mode open. Enter its **IP Address** in cytv.
5. Enter the six-character **Passphrase** shown on the TV, matching letter case.

Use the TV code, not your LG password. If the code is missing, enable Key Server.
Approve the separate control-pairing request on the TV when it appears.
Before the Developer Mode timer expires, open the app and press **EXTEND** while
online. Expiry can remove sideloaded apps. [Auto-renewal](DEVELOPER-MODE-BETA.md) is optional and off by default.
Keep checking the official timer.

The installer checks Helper's TV Node.js requirement before changing packages.
See [LG's instructions](https://webostv.developer.lge.com/develop/getting-started/developer-mode-app).

### Prepare an already rooted TV

Confirm root SSH access and keep recovery backups. Root needs Python 3.9+,
Node.js 8+ or exactly 0.12.2, luna-send, Homebrew services and supported ARM32 Magic Remote input.
Investigate changed SSH host keys instead of bypassing the check.
If suitable Python is missing, cytv can transfer a separately verified ARMv7
runtime; [eligibility and space requirements](OPTIONAL-PYTHON.md) still apply.

## 3. Download and start cytv

| Device | Download and open |
| --- | --- |
| macOS 13+ Apple Silicon / Intel | `cytv-macos-arm64.zip` / `cytv-macos-x64.zip`; extract and move `cytv.app` to Applications |
| Ubuntu 22.04+, Debian 12+, Mint 21+ x64 | Install `cytv-linux-x64.deb`; open Clean Your TV from the applications menu |
| Windows x64 | Extract `cytv-windows-x64-desktop.zip`; open `cytv-desktop/cytv-desktop.exe` with `_internal` beside it |
| Android ARM64 | Install `cytv-android-arm64.apk`; follow the [Android guide](../android/README.md) |

Mac builds are not Apple-notarized; use the documented [Open Anyway steps](DESKTOP_INSTALL.md#if-macos-says-cytv-was-not-opened).
Windows publisher signing is not configured. Linux ARM desktop packages are not
included. Android physical-phone and live phone-to-TV acceptance remain unverified.

[Desktop setup and troubleshooting](DESKTOP_INSTALL.md) · [Console guide](CLI.md) ·
[Localized guides](LANGUAGES.md).

## 4. Install No-root or Root

1. Choose **Set up my TV**.
2. Select a discovered TV or enter its IP address.
3. Choose **No-root** or **Root**, then review the TV and edition.
4. No-root: enter the TV passphrase and approve control pairing on the TV.
   Root: use existing root credentials and verify the SSH identity.
5. Keep the TV on until installation and verification finish.

No-root installs Home, Overlay and Home Helper, configures pairing/startup and starts
Helper. Root with System Profile installs Home and Root Updater and prepares
the rollback baseline. Experimental compositor Home uses its own recovery
support. Root verifies setup before activating Home. If you choose Home
Chooser, Change Home stays off. There is no trial countdown or Keep
confirmation. A standalone Root IPK is not a complete installation.

If the installer shows **Root (experimental)**, it installs Home and recovery
without either updater. [Check how to update your installation](UPDATES.md#choose-your-update-method).

If interrupted, use **Check TV status** first. Use **Finish Root setup** only when
offered for a verified installation. If the state remains uncertain, save the
diagnostic report and keep recovery files. [Recovery](RECOVERY.md).

<a id="home-chooser"></a>

### Optional: let Home Chooser manage the Home button (Root)

[Home Chooser](https://github.com/webosbrew/home-chooser) is a separate Homebrew
Channel app that decides which launcher the Home button opens. When it is
installed, computer and Android Root installers show a separate step, **How should
the Home button work?**, with two choices. A reinstallation asks before
anything is removed and preselects the choice recorded on the TV. The desktop
wizard keeps the answer when you continue an interrupted reinstallation.

- **CYTV Home Replace** (default for a new installation): Clean Your TV controls
  the Home button itself with Change Home, as in the standard Root setup.
- **Home Chooser Home Replace**: Home Chooser manages the Home button and Clean
  Your TV never turns on Change Home.

Without Home Chooser this step is not shown and the standard Root setup is
unchanged. To use Home Chooser Home Replace:

1. **Install Home Chooser from Homebrew Channel and open it once before you
   install Clean Your TV.** Opening it finishes Home Chooser's own root setup.
2. Make sure **LG Home** is selected in Home Chooser. This is the default after
   installing Home Chooser. If another launcher is selected, installation stops
   and asks you to select LG Home in Home Chooser first; it never changes or
   removes Home Chooser. This check also applies to CYTV Home Replace.
3. On a computer or Android, choose **Home Chooser Home Replace**. In the
   console use `--home-manager home-chooser`. The option requires Home Chooser.
   On the TV, CYTV Root Setup uses Home Chooser whenever it is installed.
   Choose **Install** and confirm.
4. After installation, open Home Chooser and select **Clean Your TV Home**.
   The desktop installer checks the selection automatically. In the console,
   confirm when you are ready to check again. Neither changes the selection.
5. For the button test, open an app or input, press **Home** once on the physical
   remote and report what opened. To finish without testing, choose **Later** on
   the computer or answer **No** in the console. The button remains untested.

In this mode, Home Chooser handles the Home button and triple-Home. Clean Your TV
leaves its key filter and guardian off. Home settings hides **Change Home** and
the startup choices under **Open Clean Your TV first**. To switch back, choose
**Restore LG Home in Home Chooser**, then select **LG Home** in the panel.

> [!IMPORTANT]
> **Before removing Clean Your TV, select LG Home in Home Chooser.** Removal
> itself does not change Home Chooser. The installer reminds you in its removal
> confirmation; the on-TV installer reminds you while another launcher is
> still selected.

<a id="7-verify-before-daily-use"></a>

### Set up your Clean Your TV

Before choosing a theme, use **Debloat** to select which LG ads, recommendations, privacy settings and notifications to change. Check each result before continuing. If the installer could not read the original value, it cannot save it for an automatic undo. Choose **Skip Debloat** to keep your current settings.

If the TV rejects a change, follow the [LG privacy guide for your model](PRIVACY.md). For network filtering, see [DNS setup without root](PRIVACY-DNS.md) and [the services CYTV contacts](CYTV-NETWORK.md).

Both editions can turn off LG promotional streams when the TV exposes the setting.

In the Privacy group, you can select debug log uploads and fault log uploads to LG separately. Each is skipped if its original value cannot be read. No-root firmware may reject a change. Some TVs enable debug uploads again at startup, so check the setting after restarting.

After successful installation, choose Classic, Liquid Glass or Ribbon and turn Home weather on or off. Ribbon does not support weather; Liquid Glass uses the compact format. Weather can find an approximate city through your internet connection; change it later in Home settings.

No-root with Developer Mode offers optional auto-renewal; keep monitoring the official timer. No-root through existing root SSH does not use this option. Root offers LG firmware update blocking through Homebrew Channel, including security updates; a real restart through Homebrew Channel is required. This is separate from CYTV updates.

Choose Keep current settings to skip customization. The mode switch shows its current On/Off state. Unchanged mode settings are kept. Root reinstallation still removes saved CYTV preferences as described above. Check the chosen appearance on the TV; an optional setting reported as unconfirmed needs checking in Home settings before retrying.

## 5. Verify before daily use

- Check arrows and held arrows, OK, Back inside apps, volume, pointer and wheel.
- Open an app, then press short Home to return to Clean Your TV.
- Press Home **three times within two seconds**, releasing between presses.
  LG Home should open with working navigation.
- Resume No-root by opening **Home Helper**, choosing **Start Helper** and confirming.
  Resume Root by turning **Change Home** on in Home settings.
- Test standby/wake and cold boot separately, including what happens without
  pressing Home. Root cold-power acceptance remains limited; read [compatibility](COMPATIBILITY.md).

**Change Home** selects persistent Home behavior. **Open LG Home** only visits
LG Home once. Opening Home alone does not restart a stopped Helper. Helper
through 0.6.13 uses a two-second Home hold instead of triple Home.
Root 1.7.0 adds native startup source choices under
**Home settings → Open Clean Your TV first**: LG Channels / Live TV defaults on,
YouTube defaults off; there is no HDMI startup setting. With **Change Home** off these controls are visibly
disabled with an explanation and retain their values. There is no late boot/wake
launch fallback. See the linked 1.7.0 acceptance record for exact-package physical limits.

If a check fails, leave LG Home active and follow [recovery](RECOVERY.md).
Installation checks cannot verify physical buttons.

## 6. Updates, recovery and removal

Use cytv's saved connection for status, diagnostics, restore and uninstall.
Removing cytv from your computer leaves the TV installation in place.
Root removal also removes installed project updaters and No-root components;
inactive recovery evidence is retained intentionally.

[Updates](UPDATES.md) · [Recovery](RECOVERY.md) · [Maintenance and removal](MAINTENANCE.md).

## Candidate: on-TV Root installation

**Unpublished:** CYTV Root Setup for Homebrew Channel requires an
already-rooted ARM32 TV, effective root services, a verified candidate package
and passing runtime and storage checks.

Root Setup checks for Home Chooser automatically.

- **With Home Chooser**, if another launcher is active, choose **Open Home
  Chooser**, select LG Home and return. Setup checks automatically. Choose
  **Install** and confirm. After installation, choose **Open Home Chooser**
  and select **Clean Your TV Home**. Return to see the current selection.
- **Without Home Chooser**, choose **Install and activate** and confirm.
  Clean Your TV handles Home directly.

Recheck any inconclusive result before activation. Root
Setup installs Root Home, Root Updater and System Updater together. It imports
compatible settings from a previous installation and prepares the bundled
Python runtime if needed. An active emergency stop keeps Root Home disabled.
Homebrew updates Setup itself. The product updaters handle Clean Your TV updates.

If Root Setup offers No-root instead, confirm once. This option uses local TV
services without an LG pairing prompt. The separate **CYTV No-root Setup**
uses LG pairing.

If installation stops in Root Setup, reopen it and choose **Check status**.
This also applies if you chose No-root inside Root Setup. Choose **Continue
original operation** if offered. Do not start a second installation while
the outcome is unknown.

If it directs you to a computer for Root setup,
use the desktop installer. If it cannot identify the supported Home interfaces,
choose **Check status** before selecting an edition.

For candidate testing on webOS 11 or later, use
[Homebrew Channel 0.8.0](https://github.com/webosbrew/webos-homebrew-channel/releases/tag/v0.8.0)
or later. If Root Setup reports **Homebrew access denied**, update Homebrew
Channel and use **Check status**. If access remains denied, use the published
computer or Android installer.

For supervised testing, follow the [candidate acceptance and recovery contract](development/HOMEBREW-INSTALL-ACCEPTANCE.md)
and [manual continuation requirements](MANUAL_INSTALL.md#candidate-shared-product-continuation).
After interruption, inspect status and keep journals; never repeat an uncertain submission.
Deleting Root Setup alone leaves the installed product and recovery in place.

## Source installation without cytv


For either edition, use [manual installation](MANUAL_INSTALL.md): it covers
requirements, app inventory, build, pairing, activation, updater setup and recovery.
Use a new output directory for Root bundles and retain all support files.

For **No-root only**, `install.sh` automates source setup on macOS/Linux with
Node.js 20.19+ and npm, Python 3.9+ with pip/venv, and Git:

```sh
git clone https://github.com/Razdva122/clean-your-tv-lg-webos.git
cd clean-your-tv-lg-webos
./install.sh 192.168.1.50
```

Replace the IP. This prepares local dependencies, Zig 0.14.1 and webOS CLI 3.2.6,
pairs, syncs your apps, builds and installs Home and Helper. No global install or
sudo is needed. Internet access is required for tool downloads. The script creates
`clean-your-tv-<IP-with-dashes>` as its CLI profile; `DEVICE=another-name` selects
another profile without retargeting an existing TV connection.

Rerunning resyncs and rebuilds the current checkout while preserving
`launcher/config.js`; update the checkout first to obtain new source changes.
Run one installation at a time in each checkout. If another installation is
active, wait for it to finish before retrying.
A failed run does not roll back installed packages. Keep `.lgtv-key.json` and CLI
keys private and do not use `bash -x`. Native Windows is not supported by this
Bash script; WSL installation is unvalidated. The Windows cytv console wizard
is distributed separately.

### Termux / Android

Supply a working **Zig 0.14.1** executable before running `install.sh`:

```sh
export ZIG=/absolute/path/to/zig
"$ZIG" version  # must print 0.14.1
./install.sh 192.168.1.50
```

A matching `zig` on PATH is also accepted. Android has no compatible
`ziglang==0.14.1` Python distribution; an explicit compiler skips that dependency.
Without one, setup stops before pairing or changing the TV. The compiler must
run in your actual Termux/container environment; CPU architecture alone does not
prove Android compatibility. Node.js, Python and CLI requirements still apply.
End-to-end Termux and C5/webOS 26 compatibility remain unverified.

## Root GUI after supervisor setup

If Software updates shows `Denied methods call status`, close and reopen
**Clean Your TV Home** once. If it persists, save diagnostics and check status; keep
supervisor and recovery state. See [update preparation](UPDATES.md#one-time-computer-preparation).

<!-- Anchors retained for links to earlier guide headings. -->
<a id="install-clean-your-tv--no-root-and-root"></a>
