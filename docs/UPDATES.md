# Update Clean Your TV

> **Published v1.13.0:** fresh System Updater 1.2.7 / protocol 1. Changed shared Luna support reaches newly built coherent packages; ordinary component OTA does not replace a retained System supervisor. Explicit replacement still admits only installed 1.1.0/1.1.1, not 1.1.2/1.2.x. Signed Root update/rollback/forward passed on the maintainer C3 with retained System 1.2.5. This does not verify replacement of every supervisor, No-root OTA or ordinary public-feed early-launch behavior. [Tested scope and limits](history/2026-11-08-release-1.13.0-artifacts.md).

**Existing Root installations:** published 1.4.0 is incompatible with the original
1.3.0 System Updater destination inventory. Do not force that update or edit
private pins. An aborted pre-replacement attempt installed nothing; retain its
journal. The [supported replacement preparation](development/ROOT-OTA-13-COMPATIBILITY.md)
was delivered in 1.5.0. Use its verified recovery/replacement boundary; do not
force an old retained supervisor to accept incompatible destinations. New
candidate artifacts still need their own affected update/rollback acceptance.

## Choose your update method

For the CARD and Overlay layout, keep existing Home and Helper packages
together. Use the installer’s guided migration only when it verifies the
original packages. Never add Overlay manually to an existing pair.
Native Desktop Root and C1 require verified removal before replacement.
For supported Home Chooser updates, select LG Home before updating and
leave it selected through health checks and recovery.


Opening a newer installer on your computer leaves the TV unchanged. For Root,
check what the installer showed during setup. **Software updates** can appear
in Home settings even when the TV cannot update Root.

| Installation | Method |
| --- | --- |
| **Root (experimental)** in the installer | Skip TV updates, System Updater setup and **Update Root from this computer**. [Replacing this installation](#experimental-root) deletes your CYTV preferences. |
| No-root on an unrooted TV | Use cytv on your computer; keep Developer Mode active |
| Root, or No-root on a rooted TV, with compatible System Updater | Choose **Software updates → Open update center → Update all** |
| Root on Node.js 0.12.2 or experimental compositor Home | Use **Software updates → Recovery** for status and recovery. Signed product updates are unavailable. |
| Older System Profile Root installation on Node.js 8+ with a standalone Root Updater | Use **Update Root from this computer** in cytv |
| Other older installations without System Updater | Check existing state, then follow the preparation below |

For **standard Root**, check what the TV offers before confirming.

- **System Updater** lists **Root Home**, **Root Updater** and **Home control runtime**. Choose **Update all** only if it is enabled and the versions match the update you want.
- The older **standalone Root Updater** has an **Update** button for Home alone. It can show an older compatible Home or say you are up to date. For a complete update, [prepare System Updater](#one-time-computer-preparation) before choosing **Update Root from this computer**.

If the installation type is unclear, an expected updater is unavailable or an
operation is unfinished, stop before changing packages. Choose **Maintenance → Check TV status**
on your computer with the saved connection. Keep your recovery data and follow
any [recovery instructions](RECOVERY.md). Do not reinstall or install an
individual IPK just because an update is missing.

### Homebrew Root with Home Chooser

If you installed Root 0.34.3 with Homebrew Setup 1.0.7 and have never
updated it, the original reader cannot process the new signed offer.
Updating Setup in Homebrew Channel leaves that reader unchanged. Keep your
installed packages and recovery data. The [one-time reader upgrade](development/SYSTEM-SELF-UPDATE.md#homebrew-root-reader-transition)
is for maintainer testing until upgrade and rollback are verified. It does
not apply to Desktop Root, C1 or No-root.

### Experimental Root

The installer sets up Home and its recovery tools without either updater.
To keep your Clean Your TV preferences, leave this installation as it is.
To resume Home control without reinstalling, see [Change Home in Home settings](RECOVERY.md#return-to-lg-home).

To change the Root version, open the desktop installer for the release you want, choose
**Set up my TV → Root** with the same saved connection and review the versions.
Confirm **Reinstall Root?** only if you accept losing your CYTV preferences.
[Reinstallation](MAINTENANCE.md#root-reinstallation-through-the-installer-unreleased-355)
restores LG Home and removes Clean Your TV. The installer must verify removal
before installing the bundled Root version. If it cannot, follow the recovery
prompt and keep the saved connection.

## Keep an older managed No-root installation

If Home, Helper and the original updater were installed together with Root SSH,
select the saved **No-root** connection with **Root SSH**. When System Updater
is missing, choose **Maintenance → Advanced → Enable updates for all TV
components (root required)**. After preparation, open **Software updates →
Open update center → Update all** on the TV. Keep the existing apps installed.
This route requires a compatible signed offer. It is unavailable with Developer
Mode alone, an incomplete set or an earlier standalone Homebrew pair.

## Update an older Root installation from a computer

This procedure requires System Profile and Node.js 8+ on the TV.

For older desktop Root packages, the current installer can use the original
signed System channel once a matching release is available. The TV keeps its
Home identity and local storage. The updater captures the launcher profile,
including language, layout and tile order, before it applies the release.
No older computer installer or manual IPK installation is required.

If you requested removal but it never started, the installer may offer to
cancel that request. Confirm only to keep the installation. A started removal
or another unfinished operation needs recovery first. Do not delete the
saved operation or choose reinstallation to get an update.

In cytv, open **Maintenance → Advanced → Update Root from this computer** and
select your saved Root connection **only after System Updater is ready**.
The computer asks that updater on the TV to install a signed release.
If you have only the standalone Root Updater, use [one-time preparation](#one-time-computer-preparation)
with **Enable updates for all TV components (root required)** first.

On the command line, use `cytv update-root --edition root` after preparation.
Confirm only the signed release you want. If preparation fails or no verified
update is available, stop and keep your recovery data.

Keep the TV powered on. If the connection drops, run the same action with the
same saved connection to check the original update. Follow the recovery status
before attempting another installation.

## One-time computer preparation

This procedure requires a compatible installation. Skip it for
[experimental Root](#experimental-root).

1. Turn on the TV and select its saved connection in cytv.
2. Run **Check TV status**, then diagnostics. For a saved Root connection:

```sh
./cytv --language en status
./cytv --language en doctor --report
```

3. Resolve failed requirements and active or uncertain transactions using the
   installed Updater's matching **Recovery** flow. An unfinished Root update
   can block preparation. Keep journals and do not bypass the block
   with `--yes`, a standalone IPK or an old updater.
4. Ensure the matching Home interface and edition recovery Updater are installed.
   Use a compatible complete release and review the [Root update requirements](../root-edition/UPDATES.md).
5. For a saved Root connection, open **Maintenance → Advanced**, choose
   **Enable updates for all TV components (root required)**, or run:

```sh
cytv enable-system-updates --edition root --host TV_ADDRESS
```

This separate action prepares the supervisor and captures verified rollback
packages from the installed components. It does not reinstall Home or change its
routing. It needs existing root/Homebrew services, TV Node.js 8+, suitable Python
3.9+ and compatible Home metadata (`systemUpdateProtocol = 1`). Eligible TVs can
receive [optional verified Python](OPTIONAL-PYTHON.md) during setup.
SSH access alone does not establish readiness. Partial or retained supervisor
setup needs inspection; do not delete state and rerun after an uncertain result.

For **No-root on a rooted TV**, use the [computer installer](CLI.md#enable-whole-edition-updates-110)
with the existing Root SSH connection to prepare updates. On a matching
multi-tile installation it adds the missing Home Updater before capturing
the rollback baseline. The standalone command below requires all three
packages to be present already. Use an OpenSSH alias that logs in as root and run
from the directory containing the generated `system-updater/` bundle:

```sh
python3 system-updater/setup-system-updater.py --bundle system-updater \
  --edition no-root --ssh TV_ROOT_ALIAS --apply
```

After a verified Root-to-No-root transition, setup accepts the completed
No-root installation and archives the earlier Root removal fences. If the
transition still has a pending or unverified operation, complete recovery
before enabling updates.

Without `--apply`, the script prints the permission plan. Use the packaged setup,
not repository source `system-updater/setup.py`.

If Clean Your TV Home shows `Denied methods call status` immediately after preparation,
close and reopen **Clean Your TV Home** once. If it persists, save diagnostics and check
status; retain supervisor and recovery state.

## Updating every component from the TV

For installations provisioned with the self-updating System Updater, **Update all**
also prepares the updater needed by the selected release. Root and No-root on a
rooted TV keep their installed edition. Companion resources travel with the signed
edition package. Older retained supervisors do not gain this capability merely by
installing a new Home package. [Architecture and acceptance scope](development/SYSTEM-SELF-UPDATE.md).

In **Recovery**, **Reinstall System Updater** repairs the updater without
reinstalling Home or replacing its settings. Open Home to use this action, since
the standalone recovery app cannot capture the full launcher profile. Before
product installation starts, **Cancel updater operation** cancels updater work;
ordinary product rollback continues to restore its saved settings snapshot.

**Update all** uses a signed release set for the installed edition:

- No-root: Home, Home Helper and Home Updater.
- Root: Root Home, Root Updater and the Home routing/recovery runtime.

Keep the TV on until verification completes. Packages and the previous release
are verified and cached before replacement. The worker can continue after Home
or the Updater closes. Root temporarily returns Home routing to LG. Explicit and
emergency stops are preserved; an update never clears them to resume Home control.
After supervisor setup, conflicting legacy Home-only installation is disabled to
protect the captured rollback baseline.

### Installation and recovery

Open the edition's Updater and choose **Recovery** to inspect a failed update or
restore the verified previous component set and saved profile. **Rollback loses
settings changed after the update.** Keep the transaction journal and cached
packages. An ambiguous installer result blocks both rollback and reinstallation;
reading a version does not prove the installer has finished. Do not clear a lock
or repeatedly submit an uncertain operation.

Local tests do not establish physical power-loss or complete system
update/rollback acceptance. Read [compatibility](COMPATIBILITY.md) and the
[Root update guide](../root-edition/UPDATES.md) for the exact tested scope.

## Candidate: Installer updates and product updates

**Unpublished Homebrew Installer:** Homebrew upgrades only CYTV Root Setup itself.
It does not upgrade installed Root Home or product updaters. Optional System
Updater preparation is explicit; product updates retain their signed complete-set
and recovery requirements. Deleting Root Setup alone leaves the product installed.
[Candidate setup and recovery](INSTALL.md#candidate-on-tv-root-installation).

<a id="unreleased-availability-correction-108--109"></a>

### Published availability correction (#108 / #109)

Published 1.4.1 checks the installed edition's supervisor and suppresses
same-component-version offers. Network, permission and state failures preserve
the last confirmed badge; they do not select another feed. Physical current,
newer, checking, failed and supervisor-absent cases remain unverified. See the
[delivered 1.4.1 scope](RELEASE-1.4.1.md) and its
[recorded acceptance and limits](RELEASE-1.4.1-ACCEPTANCE.md).

## Legacy Home-only updates (through v1.0.3)

For an older installation without System Updater, retain the matching recovery
path. Historical behavior, permission commands, signing and lab evidence are in
[the legacy updater reference](development/LEGACY-HOME-UPDATES.md). Do not apply
those permissions as a shortcut to current setup.

<a id="legacy-what-users-get"></a>
<a id="legacy-preserved-data"></a>
<a id="legacy-recovery"></a>
<a id="legacy-scoped-permission-setup-maintainer-procedure"></a>
<a id="legacy-build-signing-and-release-checklist"></a>
<a id="legacy-validation-and-limits"></a>
<a id="renewal-pause-permissions"></a>
<a id="published-package-c3-validation-2026-10-23"></a>
<a id="current-feed-and-publication-guard"></a>

Older links to legacy sections now lead here; use the corresponding section in
the reference above. Current release publication instructions are in the
[release process](RELEASE-PROCESS.md).

<!-- Anchors retained for links to earlier guide headings. -->
<a id="updates-and-recovery--110"></a>

<a id="candidate-141-root-supervisor-prerequisite"></a>

<a id="candidate-150-root-supervisor-prerequisite"></a>

## Root supervisor prerequisite (1.5.0+)

Release 1.5.0 provides System Updater 1.1.2 for the updated
Root receiver/runtime flow. Existing 1.1.0 and 1.1.1 installations can use the
explicit [supervisor-only replacement](RECOVERY.md#replace-the-root-system-updater-candidate)
with a complete matching published installer before on-TV updating. That command
verifies the retained owner/code, archives the old supervisor state and preserves
Root and Home preferences. Do not modify retained state to force admission.
Each supported transition still needs matching artifact/device acceptance.
Published 1.4.1 used System Updater 1.1.1; its historical acceptance does not certify
later artifacts. The fixed readiness service retains its bounded ownership-lock
wait without extending the launcher's health deadline.

<a id="automatic-graphics-selection-candidate"></a>

## Automatic graphics selection

In 1.6.0, installer builds contain both HD/FHD packages. New or explicitly migrated updater clients choose the signed 720p channel for a verified non-UHD TV and the existing 1080p channel for a verified UHD TV. Unknown capability stops before installation. Fresh eligible 1.6.0 setup can provision System 1.2.0; exact-package host fixtures cover fresh provisioning, while physical provisioning remains untested. The explicit replacement path admits only verified 1.1.0/1.1.1; installed 1.1.2 remains pinned with its previous channel behavior and has no general migration in 1.6.0. Ordinary component OTA does not replace it. Do not delete state or reinstall to force migration. Retained rollback packages and version/signature rules remain unchanged. The first legacy Home HD channel waits for an actual compatible published HD rollback baseline. [Selection, signed feeds and migration limits](development/HOME-GRAPHICS-RESOLUTION.md#automatic-selection-and-ota).

<a id="candidate-system-support"></a>

## System support

### Update Root from v1.22.0

If your Root installation uses System Updater 1.2.10, use **Return to LG Home**
in the computer installer and [replace the supervisor](RECOVERY.md#replace-the-root-system-updater-candidate)
with the installer containing System Updater 1.2.11. Open Clean Your TV from the
TV app list and select **Home settings → Software updates → Update all**.
The supervisor replacement preserves the installed Root packages and launcher
profile. Use **Rollback** on the same screen to return to the previous Root release
after an update.

For No-root on a rooted TV, fresh computer preparation with the compatible
bundle enables the self-updating path. A retained No-root System Updater 1.2.10
cannot migrate in place through this Root replacement command. Use the
computer installer for No-root product updates when the retained updater
cannot accept the new format.

### Update Root from v1.21.0

If System Updater 1.2.9 is installed, use **Return to LG Home** in the
installer to restore the stock Home route. Then run the
[supervisor replacement](RECOVERY.md#replace-the-root-system-updater-candidate)
with the installer containing System Updater 1.2.10. Open Clean Your TV from
the TV app list, then go to **Home Settings → Software updates** and choose
**Update all**. Use **Rollback** on the same screen to return to the previous
Root release after an update. Supervisor replacement preserves the installed
Root packages and launcher profile.

v1.15.0 packages fresh System Updater 1.2.8 / protocol 1 because its embedded shared Luna support changes. Existing supervisors stay pinned; ordinary component OTA does not replace them. Explicit supported replacement still admits only installed 1.1.0/1.1.1 and verifies the exact new bundle and readback. Installed 1.1.2/1.2.x are not newly admitted. See [packaging and acceptance](RELEASE-1.15.0.md).
