# Install cytv without a terminal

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

> **Release 1.9.0:** see [versions, tested scope and recovery limits](RELEASE-1.9.0.md). C1 Beta is fresh-install only, selected automatically in the common installer; normal OTA is unavailable and physical C1 acceptance is pending. Historical results below retain their original artifact scope.

> Release 1.7.1 rebuilds cytv 0.8.1 to correct macOS bundled-package validation. Use the published release link below for available downloads. [Patch scope and checks](RELEASE-1.7.1.md).

> See [1.6.0 versions, installer changes and limits](RELEASE-1.6.0.md) and the [dated acceptance scope](history/2026-11-02-release-1.6.0-final-acceptance.md). Obtain available packages from [GitHub Releases](https://github.com/Razdva122/clean-your-tv-lg-webos/releases).

Download the desktop package from the
[published release](https://github.com/Razdva122/clean-your-tv-lg-webos/releases/latest).
The wizard includes its runtime and TV packages. No developer tools are needed.
Root setup may download a separate verified TV Python runtime when eligible.

Prepare the TV using [the installation guide](INSTALL.md), then follow your
computer's steps below. For Android, use the [Android guide](../android/README.md).

In 1.6.0, a [visible TV checklist](CLI.md#visible-tv-checks-unreleased) shows individual prerequisite results and keeps them on the error screen. Unrun checks remain unverified; `doctor` does not prepare Python or request control pairing.

## macOS

1. Download `cytv-macos-arm64.zip` for an Apple Silicon Mac (M1 or later), or
   `cytv-macos-x64.zip` for an Intel Mac.
2. Double-click the ZIP to extract `cytv.app`.
3. Drag `cytv.app` into **Applications**, then double-click it.
4. Allow **Local Network** access if macOS asks. Click **Set up my TV**.

### If macOS says “cytv was not opened”

Our current Mac builds are not Apple-notarized. macOS may say that Apple cannot
verify whether cytv contains malware. If you downloaded the app from this
project's GitHub release and want to open it:

1. Click **Done** to dismiss the warning; keep the app in **Applications**.
2. Open **Apple menu → System Settings → Privacy & Security**.
3. Scroll to **Security**, find the blocked cytv message and click **Open Anyway**.
4. Confirm with your Mac password or Touch ID if requested, then click **Open**.

After this approval, launch cytv normally by double-clicking it. If the button is
missing, try opening cytv once more, then return to these settings. A managed
work Mac may require your administrator's help.

These steps apply to the unverified-developer/notarization warning. If macOS
reports actual malware or a damaged app, stop and report the exact message.
Do not disable Gatekeeper or remove quarantine with terminal commands.
See [Apple's first-launch guidance](https://support.apple.com/en-mo/102445).

### If setup reports missing or invalid embedded graphics packages

If the desktop installer asks for a complete installer build, download the
desktop installer for your computer again and extract or install the full
package before opening it. On Windows, keep the `_internal` folder next to the
executable.

Affected macOS bundles can reject their normal package-folder alias even when the
IPKs and manifest hashes are valid. Release 1.7.1 (cytv 0.8.1) corrects that validation; both rebuilt macOS bundles
passed their package-selection checks. If this message persists with the complete
published installer, save its diagnostic report for investigation. This error occurs
before package installation. Keep its diagnostic report; do not edit the app bundle,
substitute IPKs or bypass checks. This fix does not require a TV firmware update.

### If the app opens but cannot connect to the TV

**Published v1.12.1:** Connection failures distinguish denied network
access, refused SSH ports and timeouts when the operating system provides that
cause. The failure screen shows guidance and **Check connection again** as the
primary action. This runs Doctor, not installation. **Change connection** checks
an edited address, edition and port without starting setup. On macOS, **Open
System Settings** opens Settings; follow the displayed Privacy & Security →
Local Network path. macOS may list an older duplicate app name. The app cannot
infer the permission switch state from an unreachable/timeout error. Connection
editing/recheck shortcuts are withheld while an operation needs recovery;
follow the existing recovery flow. Saving diagnostics and reporting an issue
remain optional secondary actions.


1. Turn on the TV and connect it and your Mac to the same home network.
2. Open **System Settings → Privacy & Security → Local Network** and enable **cytv**
   if it is listed. Allow access when the app asks.
3. After changing permission, fully quit cytv and reopen it. Use **Check TV status**
   before retrying an interrupted installation.
4. If the connection still fails, save the diagnostic report and open an issue
   with the error, macOS version and TV model. Do not delete recovery files.

Desktop dependencies require macOS 13 or newer; native CI builds run on macOS 15.
Older-system acceptance has not been established.

## Windows x64

Download [cytv-windows-x64-desktop.zip](https://github.com/Razdva122/clean-your-tv-lg-webos/releases/latest/download/cytv-windows-x64-desktop.zip):

1. Download the ZIP, right-click it in File Explorer and choose **Extract All**.
2. Open the extracted `cytv-desktop` folder and double-click `cytv-desktop.exe`.
3. Click **Set up my TV**. No terminal or separate Python installation is needed.

Keep the whole folder together, including `_internal`; do not run the executable
inside the ZIP or copy the executable out by itself. The app opens its own window
without a console. `cytv-windows-x64.exe` is the separate console wizard.
Windows publisher signing is not configured.

## Ubuntu, Debian and Linux Mint

Use an **x64** computer with Ubuntu 22.04 or newer, Debian 12 or newer, or Linux
Mint 21 or newer. ARM Linux packages are not included.

1. Download `cytv-linux-x64.deb`.
2. Double-click the file. In your graphical package installer, click **Install**
   and enter your computer's administrator password if requested.
3. Open **Clean Your TV** from the applications menu.
4. Click **Set up my TV**.

The `.deb` contains the graphical app. The standalone `cytv-linux-x64` executable
is the separate CLI and opens a terminal wizard.

The package installer may download desktop libraries, so keep the computer online.
If double-clicking opens an archive viewer, use **Open With** and select your
software/package installer. Minimal Linux installations without a graphical
package installer need one supplied by their distribution; the `.deb` itself
cannot provide that first installation UI.

After installation, cytv runs as your normal user. It does not ask for your Linux
administrator password when connecting to the TV. Uninstall cytv using your
software manager; this does not uninstall TV apps or delete saved recovery data.

## Language selection

The installer chooses the computer’s language automatically.
Use the language selector to save another language, or choose **Auto** to follow
system settings. On the TV, use **Settings → Language**; this is a separate preference.
See the [localized installation, use and recovery guides](LANGUAGES.md).

## In the wizard

- Turn on the TV and connect it to the same home network as your computer.
- Select a discovered TV, or use the address field and **Help finding my TV**.
- If your TV is missing, choose **Extended search**, select your home network
  and click **Search this network**. Use this only on a network you have
  permission to search. This contacts devices in the displayed address range
  on webOS ports 3001 and 3000 without requesting pairing or sending credentials.
  Check the address against the IP shown on your TV before connecting.
  If your TV is outside the range or doesn't respond, enter its IP manually.
- Choose **No-root** for LG Developer Mode, or **Root** for an already rooted TV.
  Connection detection sets the current choice to match the detected connection; you can select either edition. Root privileges are verified after sign-in.
- Review the TV and edition, then click **Continue**. No-root requests control
  pairing on the TV; Root reads the catalog through its authenticated SSH connection.
  If the TV rejects pairing, choose **Continue** at **Try pairing again?** to
  send a new request to the same TV. Approve it with the remote when it appears.
  If the TV remote-control connection is refused, leave the TV on and check
  that the computer can reach TCP port 3001 on the TV. Then choose **Try again**
  to continue setup with the same saved connection.
  If a first No-root setup warns that it could not read HDMI inputs, you can
  continue with the applications it found.
- Root checks Python 3.9+, TV Node.js 8+ or exactly 0.12.2, root/Homebrew services and input support.
  Eligible ARMv7 TVs without suitable Python can receive a separate pinned runtime
  over SSH. On Node.js 0.12.2, read the warning and choose **Continue Root
  installation** only if you accept the limitations. This runtime and experimental
  compositor Home offer recovery without signed TV or computer product updates.
  Root normally activates Home control and opens Clean Your TV Home immediately.
  If you select Home Chooser, Change Home stays off.

For a TV you have already set up, open **Maintenance**. Choose **Check TV status**
to see what is installed, **Return to LG Home** to restore the stock Home screen,
or **Uninstall Clean Your TV** to review removal. Open **Advanced** for other
maintenance actions. During setup, changing optional LG settings can be skipped.

After **Check connection and create a diagnostic report** succeeds, the main
action is **Continue setup**. It reuses the checked TV, edition and SSH connection;
it does not repeat discovery or start installation automatically. The result
explains any previous installation, including disabled Home control. Technical
JSON remains collapsed under **Details**, and saving a report is optional. Setup
checks installed versions and retains its normal confirmations and recovery
gates. An unfinished operation offers **Review recovery options** first.
A saved restart request is historical until the current cleanup requests a
restart again. Before connection, during review or after cancellation, the
wizard asks to check the TV state instead of repeating an old power-cycle
instruction. Recovery receipts and device-side cleanup guards remain intact.

During a check, the wizard names the running step and groups the totals by
status. Read the results for packages, startup and the Home button separately.
If an error includes a code, you can select it and read the suggested next step.
When **Details** is available, press **Ctrl+F** (**⌘F** on Mac) and type a
word or code. Search ignores case. Enter and Shift+Enter cycle through matches,
and Esc clears the search. Collapsing **Details** clears it too. Searching
does not filter the saved report. Search is unavailable during secret entry.

If Root setup offers **Replace the current Home integration?**, confirm to
restore LG Home and continue. The installer rechecks LG Home before installing.
Declining keeps the current Home in use. If a supported handoff cannot be
verified, use the current integration’s own procedure to restore LG Home.

If cleanup requests a full restart, disconnect the TV from power, reconnect it
and turn it on. After startup choose **I restarted the TV — check and continue**.
The installer checks cleanup again before offering to install.

If you closed the wizard during a confirmed Root reinstallation, open the same desktop installer
and choose **Continue Root reinstallation**. It reconnects to the same TV and
continues any unfinished cleanup. After removal is verified, choose
**Continue Root installation**.

Passwords are masked. SSH identity changes still block the connection. While TV
changes are in progress, the window waits for the step to finish instead of
terminating the installer halfway through an operation.

When No-root offers **Retry storage check**, select it to repeat the failed
read-only check on the same TV. After a successful check, confirm
**Install these versions?** to continue setup. If an unfinished operation
appears, follow **Review recovery options**.

The completion screen shows package verification, startup readback and your
physical Home-button result separately. For the Home check, start with an app
or TV input on screen. Briefly press Home once on the physical remote and
select what appeared. If you used a phone or network remote, choose **Skip**.

When setup succeeds and all three results are confirmed, the installer
shows **Installation complete**. Open **Details** to review your Home
answer. If you skipped the check or Home opened somewhere else, follow
the guidance beside that result.

After package and startup checks pass, the optional star link opens the
project on GitHub. You can skip the Home check and still use the link.
To give the project a star, select **Star** on GitHub.

If Root setup shows **Could not verify** for **Startup readback**, the
installer may say that the input monitor was still waiting or that it
processed a signal after the deadline. Either way, startup remains
unconfirmed. Choose **Save diagnostic report** for this attempt and
keep the saved TV connection for recovery.

If Clean Your TV Home appears, you can continue using it. If LG Home appears,
check whether Home control is active. If the screen stays the same, keep the
current setup and save the diagnostic report.

In No-root, choose **Home button diagnostics** on the results screen to review
what you already reported and save the existing report. If a recording of a
physical press is still needed, open **Home button diagnostics** from the
**Maintenance → Advanced** menu. In Root, choose **Check TV status** to read current
Home routing on the same TV connection.

<a id="guided-no-root-recovery-and-reinstallation-in-130"></a>

### Review interrupted setup or removal

- **Setup is unfinished.** Choose **Review recovery options** on the result
  screen, then **Continue** at **Check recovery options?**. The wizard reuses the
  saved connection for the interrupted operation, including when it was for
  another edition. If a No-root package result is unknown and the wizard offers
  **Check TV status**, use it first. Confirm any offered change separately.
  See [the No-root and Root setup choices](RECOVERY.md#finish-an-interrupted-installation).
- **TV asleep during No-root setup.** Turn the TV on with the remote and
  wait for its Home screen. Choose **Review recovery options** with the same
  saved connection and confirm **Finish No-root configuration?** if offered.
  The installer uses the verified packages already on the TV.
- **LG Home is restored.** If you chose **Return to LG Home**
  during **Uninstall Clean Your TV**, choose **Continue removal** when it appears.
  If you returned to LG Home from **Maintenance**, the apps stay
  installed. Use **Uninstall Clean Your TV** in that menu to remove them.
- **Clean Your TV removal is verified.** Choose **Close** to finish or
  **Set up my TV** to start a new setup on the same TV, using the same connection
  and edition. If you are already in a confirmed Root reinstallation, use
  **Continue Root installation**.

Follow a [restart or cleanup instruction](RECOVERY.md#next-candidate-original-operation-recovery-and-full-removal)
only when the current removal result asks for it. Keep the saved connection
and recovery data if the TV's state remains uncertain.

To keep the result locally, choose **Save diagnostic report…** when offered. If
you want help, choose **Open an issue** on the results screen to review the
editable draft. Choose **Copy draft**, then **Open issue form** when ready.
If the browser cannot open, open the displayed link manually and choose
**Copy draft** again. Copying the link replaces the draft on the clipboard.
On GitHub, describe your goal in **What were you trying to do?** and paste
the draft text into **What is visible now?** Attach the saved JSON file
under **Saved diagnostic report**. If you have no report, include the visible
error and leave the attachment field blank. You submit the issue yourself.

## Remove the project from a rooted TV

Choose **Uninstall Clean Your TV** with the saved **Root** connection. The wizard
restores LG Home and removes Root, Root Updater, its service and boot hook, plus
any installed No-root Home, Helper and Home Updater packages. It also removes
owned updater bus permissions and the System Updater supervisor when present.
Other TV applications stay installed.

If Root setup shows recovery for an earlier No-root removal and Developer Mode
SSH is unavailable, choose **Uninstall Clean Your TV** with the saved **Root**
connection when offered and confirm full removal. After removal is verified,
start Root setup separately.

This also works if an older cytv already removed Root but left Root Updater behind.
The wizard checks that the updater is idle before stopping it and verifies that
project apps, service registrations and startup hooks are gone. If a removal was
interrupted, run the same action again; an ambiguous package removal is never
submitted twice automatically.

Root recovery records, archived updater state and referenced managed Python
runtime slots remain for diagnostics and recovery.
The published v1.11.0 cleanup additionally removes
owned private setup/runtime data when its cleanup proof permits; minimal removal
records and ownership backups may remain. A blocked cleanup is reported explicitly.
They have no active service or startup registration. The Mac application and its
local reports remain installed on your computer.

## Adjust LG settings with Debloat

Choose **Maintenance → Advanced → Adjust LG settings (Debloat)** and use your saved TV
connection. Select the settings you want to change and choose **Apply selected
settings**. Approve the TV's pairing request if it appears. Review each result,
then choose **Continue** to reach **Save diagnostic report…**. This action only
changes the selected LG settings. If the installer reports an unresolved
operation, use **Review recovery options** with the original saved connection
first.

If LG rejects a setting, open the privacy guide from the result to find the matching step for your TV. You can also [look up the remote-control menus by generation](PRIVACY.md).

When this connection has saved original values, select a setting to restore it individually. The installer previews the change and verifies the result. Select **Adjust LG settings (Debloat)** to apply new changes instead.

## Finish a Root rollback

Use the saved Root connection and choose **Recover Root Updater rollback** or
**Recover Root System Updater rollback** under **Maintenance → Advanced**, matching the
updater that reported a rollback readiness failure. Confirm the action when
prompted. For Root System Updater only, select **Start a new audited attempt
after the previous deadline** if the previous recovery attempt expired and the
[recovery checks](RECOVERY.md#root-system-rollback-readiness-candidate) permit
another attempt.

## Clear WAM caches on a rooted TV

Choose **Maintenance → Advanced → Clear WAM caches (root required)**. Review the estimated
size, available space and slower-next-launch warning before confirming; the
default is No. This requests only native WAM `cache` and `codecache` cleanup.
It does not clear Session Storage or other app data, reboot or resume setup.
If the TV rejects `codecache` with error 3002 and a second prompt appears,
choose **Continue** to clear only `cache`. The default is No.
See [WAM cleanup and manual Session Storage risks](WAM-CLEANUP.md).

<a id="unreleased-optional-wam-cache-cleanup"></a>
<a id="interrupted-no-root-installation-in-the-unpublished-140-candidate"></a>

These actions are included in published 1.4.0. Unfinished installation recovery
can reset Home preferences when apps are removed; review the removal confirmation.

## Build and validation

Developer commands and offline screenshots: [desktop build reference](development/DESKTOP-BUILD.md).

<!-- Anchors retained for links to earlier guide headings. -->
<a id="offline-interface-previews"></a>

## Desktop installation storage estimate

The No-root desktop installer in v1.34.0 checks TV storage before submitting
packages. Each `Storage estimate` line names a location such as `/media/developer`
and shows **required**, **available** and **shortfall** in MiB for that filesystem.
A positive shortfall stops installation before package submission. Free space
on another filesystem cannot cover the gap.

CYTV adds requirements that share a filesystem. The estimate includes unpacked
IPK entries rounded to 4 KiB blocks, staging and recovery copies, and a 16 MiB
reserve per filesystem. It assumes existing files stay in place. The TV installer
may need extra temporary space or larger backups.

If CYTV says available space and shortfall could not be determined, the check
stopped because it could not read the capacity. This does not establish a
shortfall. If an operation is pending, keep the saved connection and follow
[interrupted setup or removal](RECOVERY.md#interrupted-setup-or-removal).

## Storage estimates in candidate builds

For a saved No-root Developer Mode connection, open **Maintenance → Check storage only**.
Select the paired TV and choose **Check storage only** again.
**Cancel** leaves the selection screen without connecting. If the TV is missing,
the saved keys no longer work or an operation is pending, stop here. The preview
requires existing credentials and cannot pair again or resume an operation.

The preview reads the TV inventory and free space. It calculates personalized
package sizes in memory on the computer. It leaves TV settings unchanged
and sends no packages. Even when everything fits, the result screen offers
only **Back to start**. Available space, downloaded icons and installer
overhead can change the result during actual setup.

For a fresh No-root installation through Developer Mode, CYTV checks the
full package first. After a measured shortfall, interactive setup can show
a second estimate for 1080p videos and still images without bundled 4K videos.
Screen resolution and the recovery reserve stay the same. The smaller package
requires explicit confirmation. Enter cancels the offer. With `--yes` or in
non-interactive mode, setup stops at the original shortfall. Existing installs,
Root and root SSH keep their usual packages.

A successful inventory can still leave the 1080p option unavailable. The TV
app lists, input list and Developer Mode checks have separate requirements.
If a check cannot confirm eligibility, the estimate is for the full package.
This does not prove an earlier installation exists. If the smaller package
also exceeds available space, the error identifies the 1080p estimate.

An interruption can prevent completion. Keep the saved connection and follow
[recovery](RECOVERY.md#interrupted-setup-or-removal). For the smaller package,
recovery can finish configuration only after verifying every original package.
If delivery stopped earlier, a separate cancellation may be needed. See
[the limits on removal](RECOVERY.md#interrupted-setup-or-removal) before deciding.

Personal wallpapers show separate estimates for computer temporary storage, TV
video cache and TV app storage. CYTV keeps these figures visible after transfer;
**Received** still means that you must preview and Apply on the TV. Browser quota
information is available only in Home, so CYTV marks that capacity unknown; Home
checks it before saving. A prepared video cache includes a 1 MiB reserve. App
storage estimates allow temporary copies plus a 1 MiB reserve. A positive estimate
is not a reservation: concurrent writes may still exhaust space. On old firmware
without a quota API the required size is shown, with available/shortfall unknown;
normal storage errors remain failures and preserve the current wallpaper.

Downloaded themes also have an independent **64 MiB / 8 themes** cache limit.
A space rejection shows the new theme requirement, remaining cache allowance and
shortfall; the count limit asks you to remove a downloaded theme. Removing apps
may free a different partition or leave the Home app quota unchanged. Free the
specified storage yourself; CYTV does not delete apps, themes or session data
for you. Pending installations still require the normal status/recovery check.

These changes require rebuilt candidate Home/services and desktop CYTV packages.
They do not change published downloads. Host/browser tests are not physical-TV
acceptance; model/firmware-specific storage and installer behavior remain untested.

For an eligible existing Node.js 0.12.2 compositor installation, run `cytv migrate-root-startup --edition root` with the
saved Root SSH connection and **Change Home** off. Confirm the migration once.
If an earlier removal stopped before package removal, the installer checks the
TV's saved records and restores the Root service as needed. It verifies
that the service responds and keeps the existing app and preferences.

If the connection drops during migration, run the same command with the same
installer build. The installer uses the saved progress. For a migration that
started with a working recovery service, `--rollback-root-startup` restores
the prior private runtime with **Change Home** off. Recovery records remain
on the TV.

If a submitted LG Home selection cannot be verified, keep the diagnostic and
migration records. The installer checks the result before continuing. A
previously absent LG Home override may become explicit during migration.
