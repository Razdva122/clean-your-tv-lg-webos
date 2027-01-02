# Clean Your TV — user guide

Clean Your TV gives your LG webOS TV a personal Home screen: your apps in your order, without sponsored rows in this menu. Install from a computer or Android phone; the computer can be switched off afterward.

## 1. Download the installer

Click the picture for your device. The buttons download the latest published release. For a Mac, choose Apple Silicon (M1 or newer) or Intel; check Apple menu → About This Mac.

[![Download — Windows x64](../../assets/brand/downloads/windows.svg)](https://github.com/Razdva122/clean-your-tv-lg-webos/releases/latest/download/cytv-windows-x64-desktop.zip)
[![Download — macOS Apple Silicon](../../assets/brand/downloads/macos-arm64.svg)](https://github.com/Razdva122/clean-your-tv-lg-webos/releases/latest/download/cytv-macos-arm64.zip)
[![Download — macOS Intel](../../assets/brand/downloads/macos-x64.svg)](https://github.com/Razdva122/clean-your-tv-lg-webos/releases/latest/download/cytv-macos-x64.zip)
[![Download — Linux x64](../../assets/brand/downloads/linux.svg)](https://github.com/Razdva122/clean-your-tv-lg-webos/releases/latest/download/cytv-linux-x64.deb)
[![Download — Android ARM64](../../assets/brand/downloads/android.svg)](https://github.com/Razdva122/clean-your-tv-lg-webos/releases/latest/download/cytv-android-arm64.apk)

CYTV No-root Setup requires webOS 4.0 or later. On older versions, use the computer installer.

If [Homebrew Channel](../../README.md#install-with-homebrew-channel) lists both installers, choose **CYTV Root Setup** only on a rooted TV. With Developer Mode and no root, open **CYTV No-root Setup**. Confirm the catalog. For a fresh install, follow Setup’s list. Install CYTV Home, then CYTV Overlay if listed, then CYTV Helper. Reopen Setup after each installation. At 3/3 (2/2 without Overlay), open Helper and approve LG pairing.

If only Overlay is missing from a three-component installation, install it from the same catalog when Setup offers it. For an existing two-component installation, keep Home and Helper. Do not add Overlay manually. If Setup offers migration, follow its instructions to check eligibility on your computer.

If Setup cannot check the previous Helper, make sure it is stopped and select **Check again**.

If **CYTV Root Setup** shows **Homebrew access denied** on the initial check, package installation hasn’t started. On webOS 11 or later, update Homebrew Channel to 0.8.0 or later if needed. Select **Check status** in Root Setup. If access is still denied, use the computer or Android installer.

If installation stops in **CYTV Root Setup**, reopen it and select **Check status**. If **Continue original operation** appears, select it instead of starting over.

<a id="choose-an-edition"></a>

<a id="before-installation"></a>

## 2. Choose an edition

Turn on the TV and connect it and your computer or phone to the same home network. Allow CYTV Local Network access when asked.

- **No-root** — if you do not have root access. Set up Developer Mode below.
- **Root** — if you already have root SSH access. The installer does not root the TV. Do not enable Developer Mode on that TV; keep SSH access and recovery data.

Choose Root once. The installer selects the compatible package automatically. If it warns that automatic updates are unavailable, review the limits before confirming.

If the installer offers **No-root**, you can continue with your existing root SSH connection. Developer Mode is unnecessary for this option.

[Detailed installation guide](../INSTALL.md) · [Compatibility](../COMPATIBILITY.md)

### Developer Mode setup (No-root)

Developer Mode lets CYTV install apps on a TV without root.

1. On the TV, open LG Apps, search for Developer Mode and install it.
2. Open Developer Mode and sign in with your LG Developer account. Create an account at [LG Developer](https://webostv.developer.lge.com) if needed.
3. Turn on Dev Mode Status. The TV restarts. Open Developer Mode again.
4. Turn on Key Server and leave Developer Mode open. Its IP Address is the TV address to enter in CYTV.
5. Enter Passphrase: the six characters shown in Developer Mode on the TV. Match uppercase and lowercase letters.

Use the code from the TV, not your LG account password. If no code is visible, turn on Key Server.

Pairing is a separate step: when the TV asks, approve CYTV with your remote. If the TV rejects the request, confirm the retry in CYTV. It uses the same TV connection.

If the TV remote-control connection is refused, leave the TV on and check access to TCP port 3001 from your computer. Then choose **Try again** in the desktop installer.

If a first No-root setup warns that it could not read HDMI inputs, you can continue with the applications it found.

Keep Developer Mode active: open it before the timer runs out and press EXTEND while the TV is online. If it expires, LG can remove these apps.

<a id="install-and-select-a-language"></a>

## 3. Open the installer

- **Windows x64:** Download `cytv-windows-x64-desktop.zip`, choose **Extract All** in File Explorer, then open `cytv-desktop/cytv-desktop.exe`. Keep the `_internal` folder beside it.
- **macOS 13+:** extract `cytv-macos-arm64.zip` (Apple Silicon) or `cytv-macos-x64.zip` (Intel), move `cytv.app` into Applications and open it. Allow Local Network access. If blocked, use Privacy & Security → Open Anyway only for a trusted project download; do not disable Gatekeeper.
- **Linux x64:** on Ubuntu 22.04+, Debian 12+ or Mint 21+, open `cytv-linux-x64.deb` in the graphical package installer, install, then open Clean Your TV from the applications menu. Desktop libraries may require Internet access. Linux ARM is not included.

**Android ARM64:** use a 64-bit ARM phone with Android 7+ and WebView/Chrome 108+. Open the downloaded APK and allow installation from that source if Android asks. Open CYTV; choose the language at the top right. Update without uninstalling or clearing data.

The desktop wizard selects your system language automatically; its language selector saves an explicit choice. On the TV, open **Settings → Language** and select a language, or the system/automatic option to follow the TV language. Installer and TV preferences are separate. The supported codes are listed in the [language index](../LANGUAGES.md).

## 4. Install on your TV

1. On a computer, choose **Set up my TV** and select your TV from the list. If it’s missing, enter its IP address or choose **Extended search**, select your home network and click **Search this network**. This contacts other devices on the selected network. On Android, search your network and select your TV, or enter its IP address manually.
2. Choose **No-root** or **Root** and check the selected TV before continuing. For No-root, follow the Developer Mode guide one step at a time, or skip it if the TV is ready.
3. For No-root, enter the code from Developer Mode and approve the TV prompt. For Root, use your existing SSH credentials; approve a new SSH identity only for your own TV on a trusted network. If a saved key has changed, stop and investigate.
4. Follow the wizard. Keep the TV on, stay on the same network and leave CYTV open until it finishes. Do not force-stop the Android app.

The star link on the results screen opens the project on GitHub. You can close the installer without following it.

**Maintenance → Check storage only**. Choose a paired No-root TV (Developer Mode). Estimates only. No packages will be sent.

Home and Helper share one storage estimate. Only installers with a separate screensaver package offer a 1080p option.

For a first No-root installation in Developer Mode, CYTV may show two storage estimates if the full package does not fit. Confirm only if you want 1080p videos and still images without bundled 4K videos. Enter cancels. If interrupted, keep the saved connection and recovery data. Recovery can finish setup only if every package is verified. An interruption may require a separate uninstall. Only verified packages from this setup can be removed.

If 1080p is unavailable, check the reason below the storage estimate. If the check cannot confirm a fresh installation, keep the files on the TV and share the diagnostic report.

If icon downloads are slow on desktop, skip the remaining icons to continue setup.

On desktop, after a successful connection check, choose **Continue setup** to keep the same TV connection and edition. The wizard explains any previous installation; technical results are under **Details**. If an earlier operation needs recovery, use the offered recovery action first. Setup checks installed versions and asks for confirmation before changes. The wizard rechecks saved restart requests; a restart is requested only when the current cleanup confirms it is needed.

If Root setup offers to replace the current Home integration, confirm only if you want to restore LG Home and continue. Declining keeps the current Home in use.

For Root setup, the installer automatically uses verified internal temporary storage when needed; no USB drive is required, and if the storage check fails, keep the recovery data and save a diagnostic report.

<a id="unreleased-candidate-root-setup-through-homebrew"></a>

### If CYTV Installer is already open on your TV

Choose **Install and activate** and confirm once. The Installer sets up Root Home, Root Updater and System Updater together. Root Home will open with the Home button unless emergency-off is active. If the Installer directs you to a computer for Root, continue there. If it offers No-root, use the computer or Android installer.

With Ribbon selected in No-root or standard Root Home, Home starts with your wallpaper and cards. While using a full-screen app or HDMI, press Home to show the cards over the picture. Back hides them and returns to the same screen. To move a card in the ribbon, hold OK on the card until the arrows appear. Release OK, then press Left or Right to move the card. Press OK to save or Back to cancel.

After installation, **Set up your TV** opens in Root Home. Choose a built-in theme under **Themes**, or open **Adjust LG settings** to select the ad and recommendation settings you want to change. Check each result after choosing **Apply selected settings**. To undo changes with a saved original value, select the settings and choose **Restore selected settings**. To continue to the launcher, choose **Open Home**. To return later, open **Settings → Advanced → Set up your TV**.

If the installer reports a problem, follow the step shown on the screen. Choose **Save diagnostic report** to keep a copy on this TV. Use **Open saved report** in the installer or tile recovery to read it again or scan its QR code with a phone. The checklist shows completed checks, the active stage and any failure. After scanning the QR code, download the JSON report or open the prefilled GitHub issue. Add a short description before submitting.

Deleting CYTV Root Setup alone leaves Root Home running. Keep Setup to access recovery and full removal on the TV.

To uninstall from the TV, open **Settings → Advanced → Clean Your TV recovery** in Root Home, then choose **Remove complete product** and confirm. If asked for a full restart, restart the TV, reopen Clean Your TV and continue the same removal. After removal is verified, you can remove the Installer tile from the result screen.

### Home Chooser (optional, Root)

If the TV installer requires Home Chooser, install it and open it once before installing Home. If Clean Your TV already controls the Home button, restore LG Home in Clean Your TV first. Then select your launcher in Home Chooser.

When Home Chooser is installed, **CYTV Root Setup** uses it to manage the Home button. If another launcher is active before installation, choose **Open Home Chooser**, select LG Home and return to Setup. After installation, choose **Open Home Chooser** and select **Clean Your TV Home**. Without Home Chooser, **Clean Your TV** handles Home directly.

**Computer or Android**

If [Home Chooser](https://github.com/webosbrew/home-chooser) is installed from Homebrew Channel, Root setup shows an extra step, **How should the Home button work?** Without Home Chooser this step is not shown.

For a standard Root installation from your computer, both options install Overlay for Ribbon. If Clean Your TV controls Home, select Ribbon in settings. You do not need Home Chooser.

- **CYTV Home Replace** (default): Clean Your TV controls the Home button with **Change Home**.
- **Home Chooser Home Replace**: Home Chooser manages the Home button and **Change Home** stays off.

After installing Home Chooser, open it once. **LG Home** must be selected in Home Chooser before installation; otherwise setup stops until you select it. After installation, open Home Chooser and select **Clean Your TV Home**.

The desktop installer checks your selection automatically. Choose **Later** to finish without testing the Home button. In this mode, Settings hides the switch for opening Clean Your TV with Home.

**Before removing Clean Your TV, select LG Home in Home Chooser.**

## 5. Check your remote

1. Open another TV app and briefly press **Home**. Clean Your TV should open. Tell the wizard what you saw; leave the check skipped if you did not test it.
2. Check arrows, OK, Back, volume and sound.

<a id="everyday-use-and-recovery"></a>

## 6. Everyday use and recovery

If No-root recovery says updates and rollback still need setup, run `cytv enable-system-updates` on your computer. Select the same saved root SSH connection and confirm. Do not reinstall Home.

Confirming removal of a personal wallpaper also removes the matching file from the TV’s wallpaper library.

During recovery, read the Home destination, package evidence and unfinished step separately. If a check is missing, keep the saved connection and follow the next step shown. The diagnostic report includes the same details.

In the Home grid, roll the Magic Remote wheel to move by row. After scrolling stops, point at a visible tile to start the next wheel gesture from its row; pointing alone does not scroll. In Ribbon, the wheel moves along the strip.

If setup stops because the TV cannot identify which Root request finished, exit setup. For an earlier unfinished installation, open the recovery options for the saved TV connection.

Run `cytv status --read-only` with the saved connection. Enter the SSH password if prompted. This check keeps the profile and recovery records unchanged. If recovery offers to finish with LG Home, choose it to leave Home control off. Otherwise keep the records and do not retry installation.

To migrate the existing Root startup runtime, turn **Change Home** off and run `cytv migrate-root-startup --edition root` with the saved Root SSH connection. The application and preferences are kept. Migration stops if an earlier removal has already changed the installation. After completion, turn Change Home on and choose the startup sources in Home settings.

To open the TV's notification center from Clean Your TV, choose **Home settings → Advanced → LG Notifications**.

To pin an HDMI input, select it in **+ / Add app**. Press OK to switch to it. Hold OK to move or hide its tile.

In **+ / Add app**, press ← from a row to reach the filters. Use ← or → to choose **All**, **Hidden** or **HDMI inputs**, then ↓ to return to the list. To add several tiles, press → on a row, choose **Select multiple** and mark items with OK. You can switch filters without losing your selection. Press → and confirm **Add (N)**, or press Back to cancel.

In Root, a connected source without a picture can show **No signal** when the TV reports it. Press OK to switch to the input anyway.

Arrows select tiles; OK opens them; hold OK to reorder. Short Back retains the app's navigation and exit confirmation. Short Home opens Clean Your TV while Home control is active.

To edit with short presses, open **Home settings → Tiles and grid → Edit tiles**. Press OK to pick up a tile, move it with the arrows, then press OK to place it. Back cancels the move or exits tile editing.

If the remote temporarily disconnects, leave Home control on. It reconnects when the TV can read the remote again.

**Press Home three times within two seconds**, releasing between presses, to return to LG Home and stop Home control. This preserves preferences.

No-root: To restart Home control, open Home Helper, choose Start Helper and confirm. Your saved Home screen choice is kept. Root: turn **Change Home** on in Home settings to resume. **Open LG Home once** opens LG Home once without changing routing. To restore LG Home as the persistent destination, turn **Change Home** off. Do not run both controllers together. If a failure repeats, leave LG Home active. On TVs that show **Restore LG Home**, this action makes LG Home the default.

If Home Helper is stopped, you can also choose **Start Helper** in the Home screen or Screensaver settings. The panel checks whether Helper is running. It can show that Helper is running while Home control status is still unavailable.

On TVs where LG Home opens as a panel, turning Root **Change Home** on or off may briefly restart the TV interface. After a restart or failure, open Clean Your TV and turn **Change Home** on again to resume. LG Home remains available.

To free space after rolling back Home, open **Settings → Themes**, choose **Remove** next to the unavailable downloaded theme, and confirm.

## Need help?

To search the desktop installer’s operation details, press **Ctrl+F** (**⌘F** on Mac) and type a word or error code. Enter moves to the next match, Shift+Enter to the previous one. Esc clears the search.

If the first Developer Mode sign-in was interrupted during No-root removal, review recovery options on the same computer for the same saved TV. If prompted, enable Key Server and enter the current TV passphrase. For `ssh-key-file`, check access to the original local key and keep the profile.

If No-root setup stops with a Ribbon warning, keep your current setup or use an installer with a newer version of Home. To reinstall the same version, first complete a separate CYTV uninstall. This erases your CYTV preferences and pairing.

If you see `ssh-identity-changed`, stop and verify the TV’s SSH key. [Recovery after an SSH key change](../RECOVERY.md#ssh-identity-changed)

For your own No-root TV after a factory reset, choose **Reconnect after factory reset** when the installer reports a changed key. Follow the prompts on your trusted home network. The installer keeps the previous profile and removal record.

If setup is unfinished on desktop, choose **Review recovery options** on the result screen and **Continue** at **Check recovery options?**. The wizard uses the same saved TV connection. For No-root, use **Check TV status** first if the package result is unknown and that button is offered. Confirm the offered change separately. If setup stays blocked, keep the saved connection and recovery data.

If the No-root installer says the TV is asleep, turn it on with the remote and wait for the Home screen. Choose **Review recovery options** and confirm **Finish No-root configuration?** if offered. This reuses the installed packages.

In the CLI, starting without a subcommand means installation. If it redirects an unfinished installation to Recovery, it shows a separate `cytv uninstall` command. To remove CYTV, exit recovery and run that command using the same executable, saved TV connection and any custom `--data-dir` option. Confirm removal separately; it also removes installed No-root Home/Helper and saved preferences.

If No-root offers **Retry storage check**, choose it to repeat the read-only check on the same TV. Confirm installation separately after the check passes. If the installer finds an unfinished operation, use **Review recovery options**.

In No-root Home button diagnostics on desktop or Android, choose the usual Home press or the symptom you want to record: Home from Live TV, Back when exiting an app, the first Home after standby, or audio under full-screen Home. Set up the starting screen, wait for the prompt, then use the remote as directed. Choose what you saw and heard and save the report.

If the desktop installer verifies the packages but Home doesn't open Clean Your TV, choose **Home button diagnostics** for No-root or **Check TV status** for Root on the results screen. No-root shows your recorded result. Use **Save diagnostic report** to keep a copy.

To keep a copy on desktop, select **Save diagnostic report…** on the result screen. For help, choose **Open an issue** to review the draft, then **Copy draft** and **Open issue form**. Paste the draft text into **What is visible now?** and attach the saved JSON file under **Saved diagnostic report** if available.

When asking for help, include the operation and phase shown on the result screen and the last check that passed. If you ran Doctor after setup stopped, its result describes that check. The draft lists the earlier setup failure separately.

If the TV rejects `codecache` during [WAM cleanup](../WAM-CLEANUP.md) in Root, you may be offered a separate request to clear only `cache`. The default is **No**. Check free space in `/var/lib` before trying setup again.

**No-root · Source restoration unconfirmed**

The TV still lists the removed Clean Your TV app as a source. Use the TV remote to select a connected HDMI input or Live TV, then retry Return to LG Home.

[Report a problem](../FEEDBACK.md) · [Detailed recovery](../RECOVERY.md) · [Update or remove](../MAINTENANCE.md) · [Other languages](../LANGUAGES.md)

### Straightforward removal

If Root Beta stopped during installation, keep the saved Root connection and choose No-root over Root SSH on the same TV. The installer selects recovery automatically when it recognizes the interrupted setup. Back up preferences before confirming removal. After a requested restart, choose the same connection again. Leave IPK files in place for automatic cleanup.

Choose **Uninstall Clean Your TV** in Maintenance with the same saved TV connection. Confirm once. Removal deletes known project apps and files that are present and skips absent items, including after a partial installation.

If Root setup shows recovery for an earlier No-root removal and Developer Mode SSH is unavailable, choose **Uninstall Clean Your TV** with the saved Root connection and confirm full removal. Start Root setup separately after removal is verified.

When asked, disconnect the TV from power, reconnect it, wait for the network. Standby or Quick Start is not a full restart; CYTV does not restart the TV automatically. If cleanup requires Root access, use your existing Root connection to the same TV. Without existing Root access, cleanup remains incomplete. If the TV is busy, wait and retry. Success appears only after final cleanup is verified. Keep your keys and original reports. The emergency controls and sharing consent above still apply.

If the desktop installer waits for the TV, choose **Continue removal** when it appears. Choose **Cancel** to stop waiting or **Try again** to check manually.

If **Return to LG Home** appears on the removal screen, choose it. Once the installer verifies the restoration, select **Continue removal**. Choosing **Return to LG Home** directly from Maintenance keeps the apps installed.

If the No-root desktop installer offers to pair again during this step, choose Continue and approve the CYTV request on the TV with your remote.

If the installer cannot verify removal, final cleanup, TV controls or the package result, or reports changed project paths, choose **Review recovery options** with the original saved connection. Confirm continuation separately if the installer offers it. If No-root installation recovery offers **Check TV status**, choose it and keep the recovery data.

If the installer cannot verify the requested full restart, save and attach its diagnostic report. Keep the saved connection and recovery data. Do not keep repeating power cycles or clear the unfinished operation manually.

When the desktop result shows **Clean Your TV removal is verified.**, choose **Close** to finish or **Set up my TV** to start a new setup on the same TV with the same edition and connection.

If Root setup stops after removal, choose **Review recovery options** on the same saved connection. If offered, confirm full removal of both editions only to start over. Wait for verification before starting a new setup.

**Reinstall Root:** Choose **Set up my TV → Root** with the saved connection and confirm **Reinstall Root?**. The installer restores LG Home and fully removes Clean Your TV, including its updaters, Home Helper and saved preferences. After verified removal, it installs and activates the packages and Root runtime bundled with that installer. Other TV apps and existing root/SSH access are preserved.

If SSH disconnects during removal, leave the desktop installer open. It will try to reconnect to the same TV and check what remains. Once it verifies complete removal, the reinstallation continues automatically.

If the installer still can’t confirm removal, stop. Keep the saved connection and recovery data. Use **Review recovery options** to check the next step before confirming any further removal. In the same installer, **Continue Root reinstallation** can resume removal immediately. After it verifies removal, choose **Continue Root installation**. **Uninstall Clean Your TV** alone never starts another installation. A reinstallation preselects the Home button choice you use now.

If setup asks you to restore LG Home first, choose **Maintenance → Return to LG Home** with the same Root connection. Wait for confirmation and start setup again.

If the wizard requests a full restart during cleanup, disconnect the TV from power, reconnect it and turn it on. Once it has started, choose **I restarted the TV — check and continue**.

### Adjust LG settings and finish a Root rollback

In the desktop installer, open **Maintenance → Advanced → Adjust LG settings (Debloat)** with your saved TV connection. Select the settings you want to change, choose **Apply selected settings**, then review the results. If an earlier operation is unresolved, choose **Review recovery options** with its original saved connection first.

- [Continue interrupted Root setup on LG C3](../RECOVERY.md#continue-interrupted-root-setup-on-lg-c3) Use the desktop installer that started setup.
- [Interrupted Root update](../RECOVERY.md#interrupted-standalone-root-update)
- [Interrupted rollback after computer recovery](../RECOVERY.md#interrupted-rollback-after-computer-recovery)
- [Root Updater](../RECOVERY.md#standalone-root-updater-rollback-readiness)
- [Root System Updater](../RECOVERY.md#root-system-rollback-readiness-candidate)

<!-- Legacy anchors retained for existing links. Detailed references: -->
<a id="optional-python-for-root-in-v110"></a>
<a id="lg-firmware-blocking-in-120"></a>
<a id="new-in-130-guided-desktop-recovery"></a>
<a id="new-in-130--12"></a>
<a id="unreleased-candidate-hdmi-sound-recovery-root"></a>
<a id="themes-154"></a>
<a id="settings-categories-unpublished-candidate"></a>
<a id="automatic-graphics-resolution-candidate"></a>
<a id="updates-and-removal"></a>
<a id="help-and-further-reading"></a>
<a id="themes"></a>
<a id="settings-categories-154"></a>
<a id="automatic-graphics-resolution-160"></a>
<a id="storage-space"></a>

[Requirements](../COMPATIBILITY.md) · [Remote controls](../CONTROLS.md) · [Themes](../THEMES.md) · [Updates](../UPDATES.md).

<a id="unreleased-candidate-older-tv-nodejs"></a>
<a id="older-tv-nodejs-published-v1120"></a>
<a id="straightforward-removal-v1110"></a>

## Settings

Open **Home settings → Screensaver** to see where and when it starts automatically. Pick **Clock only** for time and date on a dark background, or choose another background and use **Show clock and date**. In **Ambient glow**, the clock changes style every 15 minutes. The glow and clock dim from 23:00 to 06:00 TV time. Select **Preview screensaver** to see it full screen. Press **Back** on the remote to return to the preview button. The screensaver is on by default when there is no saved preference.

Under **Settings → Tiles and grid**, turn on **Sort by most used** to bring apps you launch often to the top of the grid. The dock keeps its order. Hold OK to edit in manual order, including moving a tile to Hide. Turn the switch off to return to your manual order. You can also choose this at the end of the cytv installer’s Settings step.

Use ↑ ↓ to choose a category and → or OK to enter it. ← returns to categories; Back returns there first, then closes settings. Within a section, returning from categories restores the last available control. In Columns, arrows follow the three-column grid. In Language, entry focuses the selected language.

In **Themes**, press Right to enter the installed theme cards. Press OK on a card to apply it. Choose **Add theme** to receive a theme from your computer or enter its ID.

In **Theme showcase**, an arrow between versions marks an update. Before removing a copy of Minimal, check its version and source. **Original** is from @invrnt and **Fork** is from @razdva122.

In **Settings → Home button → Clock format**, choose **Automatic (TV locale)**, **12-hour**, or **24-hour**.

**Settings → Report a bug → Open form on GitHub**

Scan the QR code to open the form on your phone. Both options fill in the available TV, firmware, webOS SDK, edition, Home, Helper, theme and language details. Review the draft, describe the problem and add steps to reproduce it before submitting.

In No-root, open **Settings → Home button → Stay on HDMI or Live TV when the TV wakes**.

If your TV wakes from standby already showing a game console, Live TV, or another input, that screen stays open. The Home button works as usual. The setting is off by default.

If No-root cannot read Home status, choose Try again. The unavailable control does not mean Home routing is off. Under Wallpapers, upload a personal image from a phone or CYTV; quality and dimming appear when a wallpaper is available. Removing a personal wallpaper asks for confirmation; Cancel keeps it.

## Weather

Open Settings → Weather, below Wallpapers. If you have no saved city, Home estimates it from your internet connection when weather is on. To choose it yourself, open City → Manual, search, and select the correct region and country. A VPN may change the automatic result; if the city is missing or wrong, use manual search. The detected or selected city is shown in settings. Choose °C / m/s or °F / mph and an available format: Compact, Now, In detail or 4 days. The preview follows your theme; Example means sample data. Liquid Glass supports Compact only. Ribbon and Atmosphere do not show weather. Turning weather off stops requests and hides city, units and format controls; source selection remains available. During an outage recent data can remain temporarily; after a longer outage weather disappears until it can refresh.

Choose the forecast provider: Auto, MET Norway or Open-Meteo. Auto starts with MET Norway, tries Open-Meteo once on failure, then reuses the last successful source and cached data. Manual selection never switches sources automatically. New settings use Auto; previously saved settings without a provider keep Open-Meteo. The actual source appears in settings. Availability depends on your network. MET refreshes no more often than every three hours; cached data expires after six hours. Missing fields are hidden: MET does not provide feels-like temperature or precipitation probability. Daily ranges summarize forecast points, not measured extremes.

Forecast coordinates go to api.met.no or api.open-meteo.com; city searches go to geocoding-api.open-meteo.com. Optional automatic city lookup sends your public IP to get.geojs.io. Connections use HTTPS; no API key is needed. Location, source and cache stay on the TV. Data sources includes provider terms and credits, including the Norwegian Meteorological Institute (MET Norway, CC BY 4.0).

The Data sources button in the Weather heading opens provider and license information.

## iPhone wallpaper upload

Open Settings → Wallpapers → Upload personal wallpaper → Upload from phone and scan the code. Choose a JPG, PNG or HEIC/HEIF photo, crop it, acknowledge the quality limit and send it. Choose Apply on the TV. Safari uses native HEIC support; Chrome, Firefox and other modern browsers use the bundled local decoder when needed. Conversion runs on your phone, without a conversion website. Cancel or choosing another file stops conversion. Input limit: 32 MiB and 50 million pixels; output: at most 1080p and 2 MiB. If conversion fails, try another photo or JPG/PNG. This support is for the phone page, not the Mac file picker.

## Set up your Clean Your TV

Before choosing a theme, use **Debloat** to select which LG ads, recommendations, privacy settings and notifications to change. The desktop installer preselects the advertising, recommendation, tracking and notification settings. The log upload settings start unchecked. Clear any options you want to keep as they are before clicking **Continue**. Check each result before continuing. If the installer could not read the original value, it cannot save it for an automatic undo. Choose **Skip Debloat** to keep your current settings.

If the TV rejects a setting, follow the [privacy steps for your LG generation](../PRIVACY.md). You can also [filter DNS without root](../PRIVACY-DNS.md) or [check which services CYTV contacts](../CYTV-NETWORK.md).

Both editions can turn off LG promotional streams when the TV exposes the setting.

In the Privacy group, you can select debug log uploads and fault log uploads to LG separately. Each is skipped if its original value cannot be read. No-root firmware may reject a change. Some TVs enable debug uploads again at startup, so check the setting after restarting.

To undo one change while keeping CYTV installed, open Debloat in Maintenance with the same saved TV connection. Select a saved setting, review its original value and confirm. To stop LG Channels starting automatically on supported TVs, open All Settings → General → Channels → Auto Start LG Channels and choose Off.

In the Root edition, open Maintenance → Debloat → Ad and tracking domain blocking. Choose On to block selected advertising and tracking hostnames on this TV, or Off to restore the original hosts file. Other apps may still show ads. Check this setting again after a Root update.

During removal, you can choose to restore the saved original Debloat settings. If you skip restoration, removal continues with those settings as they are.

After successful installation, choose Classic, Liquid Glass or Ribbon and turn Home weather on or off. Ribbon does not support weather; Liquid Glass uses the compact format. Weather can find an approximate city through your internet connection; change it later in Home settings.

No-root with Developer Mode offers optional auto-renewal; keep monitoring the official timer. New No-root installations through existing root SSH hide the Developer Mode tab. Root offers LG firmware update blocking through Homebrew Channel, including security updates; a real restart through Homebrew Channel is required. This is separate from CYTV updates.

Choose Keep current settings to skip customization. The mode switch shows its current On/Off state. Unchanged mode settings are kept. Root reinstallation still removes saved CYTV preferences as described above. Check the chosen appearance on the TV; an optional setting reported as unconfirmed needs checking in Home settings before retrying.

## Updates on a rooted TV

If Root shows only **Software updates → Recovery**, open it to check the status and available recovery options. Updates from the TV are unavailable in this setup.

If a self-updating System Updater has been set up, use **Software updates → Open update center → Update all** for Root or No-root on a rooted TV. Keep the TV powered on until it finishes. To repair only the updater, open Home and choose **Software updates → Open update center → Recovery → Reinstall System Updater**; Home and your settings stay unchanged. No-root without root still uses the computer installation method. For a No-root update that includes Ribbon, use this complete update or the computer installer. An older standalone Home Updater may report that the signed update is unavailable.

- If the installer showed **Root (experimental)**, skip TV updates and System Updater setup. Changing versions requires a fresh installation. On your computer, confirm **Reinstall Root?** only if you accept losing your CYTV settings.
- For standard Root, use **Update all** only when the button is enabled and the update includes **Home control runtime**.
- The older standalone **Root Updater** updates only Home. For a full update of standard Root, [prepare System Updater](../UPDATES.md#update-an-older-root-installation-from-a-computer) before choosing **Update Root from this computer**.
- Use your saved Root connection in the current installer. To keep your settings, choose the update instead of reinstalling. If you requested removal but it has not started, confirm cancellation only if you want to keep Home.

Stop if you’re unsure which installation you have, the update is unavailable or recovery is pending. On your computer, choose **Maintenance → Check TV status** with the saved connection.
