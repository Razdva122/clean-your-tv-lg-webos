# CYTV Root Setup and CYTV No-root Setup

## Install with Homebrew Channel

Use these catalogs for clean installation only. For an existing computer installation, use the computer installer for recovery. Do not install standalone components over a managed installation.

The two catalogs activate after the release downloads pass verification. If the addresses are unavailable, use the [computer or Android installer](../README.md#download-and-install).

**CYTV No-root Setup requires webOS 4.0 or later.** On older versions, use the [computer installer](../README.md#download-and-install) even if Homebrew shows the card.

1. Open **Homebrew Channel → Settings → Add repository** on your LG TV. Enter the installer catalog URL and confirm. If you already see the Setup cards, skip this step.

   <https://cytv.click/get/apps.json>

2. Install **one** Setup app and open it.

   | Your TV | Choose | Next steps |
   | --- | --- | --- |
   | Active LG Developer Mode, no root | **CYTV No-root Setup** (NO ROOT) | Confirm adding the component catalog. Install the apps listed by Setup in order, reopening Setup after each installation. When Setup offers to open **CYTV Helper**, choose LG pairing and approve the TV prompt. Keep Developer Mode active. |
   | Already rooted | **CYTV Root Setup** (ROOT) | Let Setup check the TV. Confirm installation. If Home Chooser is installed, choose **Open Home Chooser** after installation and select **Clean Your TV Home**. Wait for the check mark and **Done** before leaving. Otherwise CYTV handles Home directly. If Setup offers its built-in No-root option, continue in the same installer. No separate components or LG pairing are needed for that option. |

   For a fresh No-root installation, match the list in Setup to the cards in Homebrew Channel.

   | Setup list | Installation order | Complete |
   | --- | --- | --- |
   | Three components | **1. CYTV Home** → **2. CYTV Overlay** → **3. CYTV Helper** | **3/3** |
   | Two components | **1. CYTV Home** → **2. CYTV Helper** | **2/2** |

   Overlay displays Ribbon over a running app. Install all three components when listed, even if you plan to use another theme. If the catalog and Setup disagree, stop and check the catalog below.

3. Open an app and press **Home** on the remote. Check that CYTV opens and **Back** returns to the app.

## Troubleshooting

**Helper storage unavailable?** Press **Back**. A full count confirms component presence only. Helper needs secure storage before it can request LG pairing. [Check how to switch installers](#standalone-pairing).

**Missing a component card?** Press Back from the Setup card to see the list. If the cards are missing, select **Add catalog again** in No-root Setup or add the following URL in Homebrew Channel.

<https://cytv.click/ipk/apps.json>

**Missing Overlay?** If Setup recognizes the other two components of a three-component installation and offers **CYTV Overlay**, install only that card from the matching catalog. Reopen Setup and check for **3/3**. For a computer installation, use the original installer and proceed only if it offers to repair Overlay alone. If Setup reports incompatible components or cannot read the installation, leave it intact and use the original installer.

## Existing two-component installations

Keep Home and Helper installed. Adding Overlay manually does not migrate an existing pair. If Setup offers a migration check and you want to proceed, use the desktop installer with the TV’s saved No-root Developer Mode connection.

1. Keep Developer Mode active, turn off automatic renewal and press **Home** three times within two seconds to stop Helper. Check that LG Home opens. Remove only No-root Setup when prompted.
2. On the computer, choose **Install** for the saved TV. If offered, download the original Homebrew packages through the installer or select the folder with the matching originals. The installer needs them for verification and recovery.
3. Proceed only if the installer verifies the pair and offers migration. If the originals are unavailable, choose **Keep the current installation**. If a migration is interrupted, keep Helper stopped and use **Recovery** on the same computer. Do not remove Home or Helper.

## Standalone pairing

CYTV No-root Setup and its components require webOS 4.0 or later. On older TVs, start with the [computer installer](../docs/INSTALL.md).
The wizard can show **3/3** or **2/2** even when Helper cannot store a pairing key.

If Helper says storage is unavailable, press **Back**. If you have never paired
this standalone installation, remove Helper, Overlay if installed, Home and No-root Setup through Homebrew Channel
before switching to the computer installer. If Helper was paired before, press **Home**
three times within two seconds to stop it. Before removing the tiles, check
that LG Home opens and the CYTV input disappears. If you
cannot confirm this, [ask for help](../docs/FEEDBACK.md) before switching.

## CYTV Root Setup

Testing covered the rooted LG C3 with Home Chooser and working Python.
The previous multi-tile edition can deny the TV Setup recovery request.
See the [hardware limitations](../docs/RELEASE-1.38.1.md).

[Desktop setup](../docs/INSTALL.md) · [Android setup](../android/README.md) ·
[Localized guides](../docs/LANGUAGES.md)

The installer requires a rooted compatible LG webOS TV, Homebrew Channel's exec
service with actual root execution, Node.js 8+, and a usable Python 3.9+ or the
bundled pinned ARMv7 Python 3.13 runtime. Runtime preparation requires 320 MiB free
after Installer is installed. Allow additional space for the selected IPK and
package-manager staging. See the acceptance record for measured package bytes.

Root Setup automatically uses Home Chooser when it is installed. Otherwise
Clean Your TV handles Home directly.

If another launcher is active before installation, choose **Open Home Chooser**,
select LG Home and return. Setup checks automatically. Choose **Install** and
confirm. After setup, choose **Open Home Chooser** and select **Clean Your TV
Home**. Wait for the check mark and Done before leaving. If LG Home still opens, confirm your choice again. Change Home stays off.

For a fresh Root setup without Home Chooser, choose **Install and activate** and confirm once.
This includes preparing the bundled Python runtime when needed. The Installer checks the payload and
the TV again before submitting the packages. It requests activation after
verifying installation. Restore LG Home cancels outstanding setup approval. After an
interruption, choose **Check status** to read the original request. This
one-confirmation workflow awaits physical acceptance on the selected IPK.
[Candidate setup](../docs/INSTALL.md#candidate-on-tv-root-installation) ·
[Acceptance record](../docs/development/HOMEBREW-INSTALL-ACCEPTANCE.md)

After installation, Root Home opens **Set up your TV**. Choose a built-in theme
under **Themes**. To change LG ads or recommendations, open **Adjust LG settings**,
select the options you want, and choose **Apply selected settings**. Check the
result beside each option. Choose **Restore selected settings** to return selected
options to their saved original values. Choose **Open Home** to continue. To return
later, use **Settings → Advanced → Set up your TV**.

After verified setup, opening the tile opens your Home. A stopped Home
controller stays stopped. If Home fails to open, choose **Recovery** to inspect
an available product rollback or use the computer installer. **Restore LG Home**
restores LG button routing. It does not change the installed product version.

For an existing older edition, continue on the computer when prompted.
If Recovery reports a permission error after opening an installation made
with the desktop installer, use the original installer on the computer to
check its status. Leave the TV's service permissions unchanged. Returning
from the single-tile generation to the older edition requires complete removal
and a fresh installation of that edition. The tile cannot restore that earlier
generation. Desktop and Android distributions can install an edition-specific
tile without the Homebrew payload. Its normal launch uses the TV's application
manager and works without an Internet connection or a Homebrew status check.

The single-tile desktop and Android candidates let you keep an older installation
or choose a clean switch. A clean switch removes saved layout, themes, personal
wallpapers and preferences. No-root also needs fresh pairing. Removal and new
setup each have their own confirmation. For Root, install the full Homebrew
tile first so the host can open it when setup is ready.

On a Developer Mode TV already using the single tile, the desktop or Android
installer can repair a missing tile and update a compatible screensaver.
It keeps the installed Home and Helper, including the current preferences,
pairing and stopped state. Replacing Home requires a verified backup of its
browser data. LG documents that updating a packaged app clears its local
storage. [Web Storage on webOS TV](https://github.com/webOS-TV-app-samples/WebStorage#local-storage)

On a TV with on-device updates, open Home settings and choose
**Update Clean Your TV**. A later update in this generation can be rolled
back from **Recovery**.

On a fresh supported TV, the installer selects Root by default. If the
Root checks confirm that standard Root cannot control Home and the bundled
No-root components pass their own checks, the installer selects No-root.
Confirm installation once. Home Helper reads the app list, inputs, active
window and power state through local TV services without a remote-control
pairing prompt. Standalone No-root still needs pairing. Reopen the installer
to check or continue the same request.
Verified No-root setup keeps the same Clean Your TV tile.

If a supported Root backend requires the desktop installer, continue on a
computer. If Homebrew cannot run the TV installer or cannot verify the
No-root prerequisites, use the desktop or Android installer. An inconclusive
Home check offers **Check status**. This package requires an already-rooted
TV even when it installs the No-root edition.

On webOS 11, stock Homebrew Channel **0.7.3** can reject Installer's `exec`
request with `Denied method call` even when the same entry works from root SSH.
Homebrew's [upstream correction #233](https://github.com/webosbrew/webos-homebrew-channel/pull/233)
grants its elevated service to the `lunabus.query` group used by newer apps.
That correction is not in the published 0.7.3 release. Checking root execution
from SSH alone does not validate the application's access. An appinfo-only
`requiredPermissions` declaration did not grant the group on the tested TV.
Do not silently patch Homebrew's ACLs or count a temporary prerequisite patch
as an unmodified public installation. See the
[current submission record](catalog/SUBMISSION.md).

For candidate testing on webOS 11 or later, use
[Homebrew Channel 0.8.0](https://github.com/webosbrew/webos-homebrew-channel/releases/tag/v0.8.0)
or later. Version 0.8.0 is the first published release that includes #233.
Verify access by opening the Installer app on the TV and checking its status.
If Homebrew denies access during removal, update Homebrew and choose
**Check status**. This reads the saved removal request without submitting it again.
If access remains denied, use the published computer or Android installer.

The list of checks shows what passed, the current installation stage and any
failure the Installer could confirm. Choose **Check status** to inspect the
existing operation. The error screen describes the cause and the next step.

After an interruption, reopen Root Setup, including for its local No-root
option. Choose **Check status** and use **Continue original operation** only
when offered. A missing reply does not establish that installation failed.
If Setup cannot save the request before starting, it submits nothing.

When you choose **Save diagnostic report**, Root Setup asks webOS for the
installed Homebrew Channel version. If confirmed, it appears in
`homebrew.versions.homebrew`. If webOS hides the version or does not reply,
the report still records the original error. Saving does not retry installation.

Scan the QR with your phone. The
project's support page offers a JSON file in the same diagnostic format as
the computer installer. **Open draft on GitHub** includes that report in the
issue text. Add a short description and optionally attach the saved JSON
before submitting. **Open saved report** shows the last report on the TV.

A self-registration step inside the Installer bootstrap cannot solve a denial
that prevents that bootstrap from starting. The Root Home firmware helper's
package-owned permission registration concerns only configuration methods and
requires an existing trusted root execution path; it is not an Installer `exec`
permission solution. No Homebrew/shared ACL, appinfo permission experiment,
root-check relaxation or automatic service restart is added here.

The short catalogs use `click.cytv.installer` for Root Setup and
`click.cytv.setup` for No-root Setup. Standalone Home and Helper use
`click.cytv.home` and `click.cytv.helper`. Older `io.github.razdva122`
installations have separate storage. Restore LG Home and remove the old
edition using its own controls before switching. Settings do not transfer.
Homebrew updates the tile and its setup client. Product updates use the signed
release for the installed edition.

To remove the product from the TV, open **Settings → Advanced → Clean Your TV
recovery** in Root Home, choose **Remove complete product**, and confirm. If a
full restart is requested, restart the TV, reopen Clean Your TV and choose
**Continue after restarting**. After the installer verifies removal and restores
LG Home, **Remove Installer** also removes the tile. Deleting Root Setup alone
keeps Root Home and its updater active. Keep Setup for on-TV recovery and
complete removal. If you already deleted it, use the computer installer
with your saved Root connection.

External component removal, emergency release, standby and separate cold boot still require physical acceptance.

## Development and publication gates

Build and CI artifacts are development candidates. They do not authorize a public
release or catalog submission. The [approval](release.json) covers the exact Root Setup package for the limited
[C3 scope](../docs/RELEASE-1.38.1.md). The catalogs require separate verification.

Required evidence includes clean setup, storage/staging measurement, both client
handoffs, upgrade/rollback, System Updater setup, setup with and without
compatible Home settings, component/direct Installer removal, triple-Home,
standby and separate cold boot. Public URLs and TV screenshots also need
verification. See [acceptance](../docs/development/HOMEBREW-INSTALL-ACCEPTANCE.md).

For build APIs, metadata generation, protected release carry-forward and catalog
submission requirements, use the [development and promotion contract](DEVELOPMENT.md).

<a id="reproducible-candidate-preparation"></a>
See [candidate preparation](DEVELOPMENT.md#reproducible-candidate-preparation).
<a id="acceptance-and-existing-release-gate"></a>
See [release gate](DEVELOPMENT.md#acceptance-and-existing-release-gate).
<a id="catalog-review"></a>
See [catalog review](DEVELOPMENT.md#catalog-review).

<!-- Anchors retained for links to earlier guide headings. -->
<a id="cytv-installer-candidate-and-homebrew-metadata"></a>

## Private catalog for desktop No-root packages

Build a matching Home CARD, Overlay and Helper from the same private inventory.
Choose the TV graphics resolution. Serve the resulting directory at the supplied
base URL and add its `apps.json` to Homebrew Channel.

```sh
.venv-cytv/bin/python -m homebrew.split_no_root --inventory /path/to/inventory.json --resolution 1920x1080 --base-url https://example.org/private-components --output build/private-components
```

## Private two-package No-root trial

<a id="standalone-no-root-setup"></a>

Use a clean Developer Mode profile or an existing standalone test pair. Never install over an active Root, desktop-managed or Installer-managed setup. Do not mix the pair with the four-card catalog. This experimental feed has no managed rollback or OTA channel.

From the checkout root after dependency setup, build a fresh feed and test its packaged web runtime with Chrome. Substitute the URL of the private server reachable from the TV. No server starts during the build.

```sh
.venv-cytv/bin/python -m homebrew.two_package --resolution 1920x1080 --base-url http://example.org:18792 --output build/private-pair
.venv-cytv/bin/python -m homebrew.tests.setup_feed build/private-pair
.venv-cytv/bin/python -m homebrew.tests.two_package build/private-pair
```

Serve the output directory at the chosen URL. Add its `apps.json` in Homebrew Channel. The only initial card is **CYTV No-root Setup**. This optional web wizard requests application query and launch access. It does not own pairing, updates or startup.

1. Install and open Setup. Follow the highlighted step into Homebrew and accept the component catalog if asked. The catalog at `components/apps.json` contains only **1. CYTV Home** and **2. CYTV Helper**.
2. If Homebrew returns to the Setup detail card, press Back to reach the list. Select the indicated card and confirm installation in Homebrew. Reopen Setup after each installation. It rechecks presence on return and skips installed apps. Use **Check again** if needed. Homebrew does not report whether you accepted the catalog. Setup remembers the request and opens Homebrew normally on return. If the card is missing, select **Add catalog again**.
3. At 2/2 use **Versions in Homebrew** to compare or update both components, especially on an existing installation. The checklist reports presence and catalog versions only. It cannot certify installed versions or pairing. After updating Helper, fully restart webOS before testing. Standby can leave the old controller running.
4. Open **CYTV Helper**. If prompted, choose **Pair with LG** and confirm on the TV. A stopped Helper requires explicit confirmation to resume. Check the physical Home button before removing only Setup.

Setup refuses to guide installation if a managed runtime or either old companion is present, or a required query fails. The separate Installer tile can remain after a complete removal. Its presence alone does not establish that the managed runtime is active.

If Setup finds a previous Helper, stop that Helper by pressing Home three times within two seconds. Select **Check again** in Setup. If Setup still cannot confirm the previous Helper has stopped, check its status in the original installer before proceeding.

The standalone pair uses `io.github.razdva122.cytvhome` and `io.github.razdva122.cytvhelper`. Stop any previous Helper before enabling the new one. Desktop and managed IDs are unchanged.

### Power-on and removal for the private pair

With Home control enabled and **Stay on input at power-on** off, a ready Helper asks webOS to register Home as an input using the public interface. The firmware chooses what to restore. The pair does not force the last input, change the LG power setting or request additional privileges. On refusal the existing wake logic remains available. Network Home and Magic Remote have distinct routing.

Before uninstalling, stop the running Helper with three short Home presses within two seconds. Wait for LG Home and confirm the CYTV input disappears before removing Helper and Home. Removing only Setup does not stop the pair. Disabling Home control or choosing **Stay on input at power-on** also requests withdrawal. If the input remains, keep the pair installed and check the Helper log before removing anything. Direct deletion of the running Helper cannot guarantee cleanup.

Helper records an entry only after a successful add and matching readback. A pre-existing entry stays with its original installer. Interrupted requests keep their pending state and must be checked before recovery. The private pair is still awaiting acceptance on a TV without root installed.

Home keeps the existing web launcher, Ribbon theme and screensaver assets. Helper owns the physical remote and TV pairing. On Home, idle and preview use the inline renderer. Outside Home, only a supported webOS idle offer can start the shared popup for built-in content. Personal media stays on Home. LG retains control if the renderer misses the visibility and focus deadline. Closing a screensaver session must never close Home by application ID.

Before promotion verify both installation orders, fresh pairing, a populated app list, repeated physical Home over video, Ribbon and Back, idle on Home and in a supported external app, owner loss, emergency Stop, resume, software restart and standby. Record network Home separately from Magic Remote. Browser tests cannot establish the first visible frame on a TV.
