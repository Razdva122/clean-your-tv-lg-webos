# Install Clean Your TV from Android

> **v1.12.0:** Android 0.12.0 / versionCode 26. Exact original-signer code25-to-code26 upgrade, synthetic retained data and native fixtures passed on an API35 ARM64 emulator. Physical phones and live phone-to-TV operations remain untested. See [scoped acceptance and limits](../docs/history/2026-11-07-release-1.12.0-scoped-qa.md).

Use your phone to install either **No-root** (Developer Mode) or **Root**
(existing root SSH) on an LG webOS TV. No PC, Termux, phone Python installation
or cloud service is needed. The APK includes the offline interface and TV packages;
optional TV Python is a separate verified download.

Choose **Root** for either TV runtime. The installer selects a compatible
package automatically. On Node.js 0.12.2, review the limitations and confirm
before proceeding. Keep the saved connection for maintenance and recovery.
On Node.js 0.12.2 or experimental compositor Home, **Software updates → Recovery**
provides status and recovery only. Signed product updates are unavailable both
on the TV and from a computer.

Published v1.13.0 uses Android 0.13.0 / versionCode 28. Its exact original-signer code27→28 upgrade passed scoped emulator acceptance; physical-phone and minimum-WebView acceptance remain untested. See the [artifact-bound result and limits](../docs/history/2026-11-08-release-1.13.0-artifacts.md). Update in place and keep app data, keys and recovery receipts.
[Download the signed APK](https://github.com/Razdva122/clean-your-tv-lg-webos/releases/latest) ·
[Full installation guide](../docs/INSTALL.md) · [Recovery](#recovery-and-private-data) ·
[Report a problem](../docs/FEEDBACK.md)

Requires a **64-bit ARM phone, Android 7.0+ and WebView/Chrome 108+**.
Historical 1.6.0 artifact-bound emulator checks used Android 15 / API 35 ARM64 with WebView 124.
Original-signer upgrade and native Store checks passed in the recorded scope;
native instrumentation required supported adb-root on a userdebug emulator.
The production APK was not re-signed or made debuggable. Exact tested bytes and
any replacement-build verification are recorded in the linked acceptance record.
Physical phone-to-TV installation/recovery and the minimum Android/WebView
configuration remain unverified. See [acceptance and limits](STABLE-READINESS.md).
Update over your existing APK without uninstalling or clearing data; the
application ID and signing certificate are retained.

The source interface supports thirteen languages, including Czech, and follows
the phone language on first launch, with English fallback. Published v1.12.1 includes Czech. Tap the top-right language control to choose and
save another language. Root and No-root are equal options for different TV access.

<a id="release-140"></a>
See the [1.7.1 release scope](../docs/RELEASE-1.7.1.md) and
[Android acceptance boundaries](STABLE-READINESS.md).

The [visible TV checklist](../docs/CLI.md#visible-tv-checks-unreleased) shows individual prerequisite results and keeps them on the error screen. Unrun checks remain unverified; `doctor` does not prepare Python or request control pairing.

## Install and connect

1. Copy the signed APK to a **64-bit ARM phone running Android 7.0 or later with Android System WebView/Chrome 108+**. Allow the browser/file manager to install this APK when Android requests it.
2. Keep the phone and LG webOS TV on the same local network. Turn the TV on; disconnect VPNs or guest-network isolation if the connection fails.
3. Tap **Find TVs on this network** and choose your TV, or enter its IPv4 address and tap **Set up TV**. After CYTV checks the connection, choose **No-root** for Developer Mode, or **Root** for a TV with existing root SSH access. Exactly one responding access mode is highlighted; with both or neither, choose manually. Default SSH ports are 9922 and 22 respectively; Root ports are editable.
4. For No-root, the guide walks you through installing Developer Mode, signing in with an LG Developer account, enabling **Dev Mode Status**, reopening the app after the TV restarts and enabling **Key Server**. If you have completed these steps, choose **TV is already prepared**. Enter the six-character **Passphrase** from the TV, preserving letter case; this is separate from the LG account password. The steps and code prompt include offline LG reference screenshots; use the code on your own TV. See the [full setup guide](../docs/INSTALL.md#set-up-developer-mode-no-root). Root: use the existing SSH password or select a private key with Android's file picker. Encrypted keys prompt for their passphrase.
5. Review the SSH fingerprint before trusting the TV. Review the actual installed/package versions before confirming installation. Accept the remote-control pairing prompt on the TV if shown.
6. Keep the TV on. The foreground service continues while the Activity is in the background; keep Android's CYTV notification available. Do not force-stop the app or change networks during installation.
7. Check Home, arrows/OK, Back, volume and standby/wake on the TV. Root requires existing compatible root, Python 3.9+, Node.js 8+ or exactly 0.12.2, Homebrew services
   and supported ARM32 remote input on the TV. Eligible missing Python can be supplied
   as a pinned private ARMv7 runtime downloaded on the phone and transferred via SSH;
   a compatible TV loader/libc is still required. Working system Python skips this download.
   See [runtime limits](../docs/OPTIONAL-PYTHON.md). CYTV does not root or flash the TV.

After a successful installation with verified packages and startup, tap the
optional star link on the results screen to open the project on GitHub.
You can skip the Home check and still use the link.

After a Root installation, choose **Set up your Clean Your TV** to enter a
**Home screen name**. Tap **Continue** with the field empty to keep the current
name. Enter up to 48 characters for a custom name, or enter `Home` to reset it.
See [Home screen naming](../docs/CLI.md#name-the-home-screen-root-edition).

Older 32-bit phones and x86 devices are not included in this APK. The UI includes install, status and restore; explicit removal is available in Maintenance. The full TV app inventory is imported automatically. Compatible whole-edition TV updates require separate computer-assisted System
Updater bootstrap with root/Homebrew services. Unrooted TVs use the installer.
The APK does not expose that bootstrap action; see [updates](../root-edition/UPDATES.md).

The start screen also has **Wallpapers**, which explains the TV-hosted QR upload flow. Open Home settings → Wallpapers → Upload personal wallpaper → Upload from phone on a matching compatible Home/service build, then scan its QR with the phone camera. Phone uploads are images up to 1920×1080; native 4K video requires desktop CYTV. The Android app does not scan QR codes or encode 4K video itself.

<a id="interrupted-root-installation-inspection-unreleased"></a>

## Interrupted Root installation inspection (1.8.2)

Published v1.11.0 introduced **Uninstall Clean Your TV** in Maintenance. See
[the removal instructions](#recovery-and-private-data) for the current controls.

Published 1.8.2 (Android 0.8.2 / versionCode 22) includes a bounded inspection
path for an original Root `install / coordinator-submitted` operation. It reads
evidence without resuming the failed installation. Update the existing app in
place without uninstalling it or clearing its data. Do not copy a desktop profile
onto the phone. Candidate testing requires its exact identified signed APK;
published-version evidence does not accept new bytes.

From **Status and recovery**, choose **Review recovery options** with the original
TV, Root edition and SSH port. After the app explains that the inspection only
reads the original Root state, confirm **Check recovery options?** (No by default).
It uses the original saved identity, regardless of the current password/key form,
and requires the original saved SSH host pin. Existing encrypted-key/password
entry may be requested locally; nothing is saved or replaced. Missing or changed
records, a missing/changed pin or ambiguous operation stop without creating a
replacement connection. Cancelling a prompt does not retry authentication.

The inspection runs the existing bounded Node reader, not retained Python or a
new coordinator. It changes no TV files, packages, Home settings or recovery
records. Save the resulting diagnostic report and review it before sharing.
A blocked result is expected: reading evidence never resumes the worker, clears
pending, completes recovery or establishes compatibility. Do not repeat
installation, enable, Restore or removal to obtain another error. Other supported
recovery states retain their existing separately confirmed flows.

See [the #240 investigation and exact-source limits](../docs/history/2026-11-04-android-root240-inspection.md).

## Recovery and private data

Open **Maintenance** from the start screen. After an interruption,
check status before reinstalling. The app retains operation receipts and does
not automatically repeat installation after process death. Keep the same TV,
edition and SSH port; pending or unknown outcomes need inspection.

To remove Clean Your TV, choose **Uninstall Clean Your TV** on the saved TV and
confirm removal. CYTV skips missing project apps and files. Other TV apps stay
installed. If the removal screen calls for a restart, disconnect and reconnect
TV power, wait for the network, then choose **Try again**. Standby and Quick
Start leave the TV running. If the app shows **Review recovery options** after
returning from the background or rotating, check the TV from there before
deciding whether it needs another restart. Confirm the remaining cleanup when
prompted. Follow any connection, Root access or wait instructions on the removal
screen. Keep app data, keys and original reports.

If No-root setup offers **Retry storage check**, the app repeats the read on
the same connection and asks you to confirm installation separately. If the
result of a submitted package request is unknown, choose **Installation
status** and keep the recovery data.

If an operation fails and a report is available, tap the issue draft title on
the result screen to review the failed step. Choose **Save report** to export
the existing JSON through Android's file picker and attach it to your issue
when you are ready.

Published Android exposes install, status, inspection, restore and explicit removal
in Maintenance; use its retained connection and evidence. An interrupted No-root removal needs its
verified continuation and separate confirmation; an unknown removal outcome stays
blocked. Status and restore do not download Python. Keep runtime slots needed
for recovery.

Three short Home presses within two seconds request the existing TV emergency exit. Older No-root Helper versions through 0.6.13 instead use holding Home for two seconds. Root cold-power behavior and model compatibility retain the limitations documented by the TV project.

Profiles, imported keys and pairing data live in the app-private directory. Android backup is disabled. Passwords are requested on demand and are not written to the UI log or preferences. Imported keys persist for later use; uninstalling Android CYTV removes them and the local recovery receipts. Raw logs remain local and can contain TV addresses; no automatic sharing/export is implemented. The Android package needs Internet/network access for local TV sockets, foreground-service/notification permissions and a bounded wake lock. Cleartext is enabled for the TV's Developer Mode Key Server; the WebView itself blocks all network navigation and serves only bundled files.

## Build and verification

See [Android development](DEVELOPMENT.md) for prerequisites, signing, test commands
and the limits of emulator/browser evidence.

<a id="build"></a>
See [build instructions](DEVELOPMENT.md#build).
<a id="checks-and-screenshots"></a>
See [checks and screenshots](DEVELOPMENT.md#checks-and-screenshots).
<a id="maintenance-connection-continuity-in-130-issue-12"></a>
See [connection continuity](DEVELOPMENT.md#maintenance-connection-continuity-in-130-issue-12).

<!-- Anchors retained for links to earlier guide headings. -->
<a id="cytv-for-android--040-versioncode-13"></a>
