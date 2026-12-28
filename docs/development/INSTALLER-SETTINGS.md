# Installer personalization

The desktop wizard places **Set up your Clean Your TV** after verified core
installation. The interactive console and Android bridge use
the same mode validation in `cytv/install_settings.py`. Non-interactive installs
and console `--yes` keep existing/default preferences. Unresolved recovery never
opens customization or repeats optional service writes.

| Choice | Root | No-root Developer Mode | No-root through root SSH |
| --- | --- | --- | --- |
| Home screen name (existing primary launch point) | Available | — | — |
| Classic, Liquid Glass, Ribbon | Yes | Yes | Yes |
| Home weather | Yes | Yes | Yes |
| Developer Mode auto-renewal | No | Yes | No |
| LG firmware update blocking | Yes | No | No |

Ribbon disables weather. Liquid Glass retains its existing compact renderer.
Weather opt-in uses the existing automatic location mode when no city has been
saved; it creates no new endpoint. A saved city and other weather preferences
remain intact. An edition fallback determines the final mode before customization.

## Full-screen Home

During version review for a No-root Developer Mode install, the desktop
wizard offers **Full-screen Home**. Use `cytv install --edition no-root
--home-window fullscreen` or `--home-window popup` in the CLI. This is a
package choice before storage review. A tile-only repair does not rebuild Home.

A fresh install defaults to the transparent popup. On an in-place upgrade the
installer preselects full screen only when the installed Home manifest matches
the catalog version and carries the explicit `cytvHomeWindow` marker on an
opaque card. Older cards or unreadable metadata default to popup. Clear the
checkbox on a supported update to restore overlays. The same-version Home and
Ribbon reinstall restriction on SDK 4.10.0 / firmware 05.40.97 still applies.

The installer personalizes the verified Home payload before computing receipt
hashes. It preserves the app ID, profile origin, inventory format, renewal
service, companion and resolution. Full screen disables passive popup startup.
It covers video even with Ribbon selected. Back can close the card during startup. Root SSH,
Homebrew and signed updater packages have no new window selector. Do not assume
that a separate install or rollback with a stock package preserves the choice.

## Debloat

The optional Debloat step comes before customization. The desktop wizard starts
with the advertising, recommendation, tracking and notification settings selected.
Both log upload controls start unchecked. Continue applies the current selection.
Maintenance starts with all groups unchecked.
With root SSH, both editions read and write through the LG Settings Service.
No-root in Developer Mode writes through a separate SSAP pairing requesting
the regular `WRITE_SETTINGS` permission. It reads preferences through Developer
Mode SSH and can also read Live Plus and the two log upload settings through
SSAP. The file reader returns only the requested switch value. Firmware may
expose a setting without making its value readable to the installer.

The installer skips values that already match. Before a selected write with a
readable original, it saves the original and requested value in the private
per-profile `debloat.json` record. It retains the first recorded original on
subsequent installations. The record captures pre-write values for future
restoration support. Its presence alone does not prove that a write changed
the setting.
Selected settings with unreadable originals can be sent without adding a
restore entry, except for promotional streams and the two log upload settings.
Interactive removal offers to restore saved settings, with Skip as the default.
Before confirmation it shows each planned change from the current value to the
saved original. It uses the existing Root SSH or Developer Mode settings
connection and rechecks each displayed value before writing. Settings already
at the original value and settings whose current value cannot be read are skipped. Verified
restorations and values already back at their original setting are retired from
the record. Failed or unreadable entries stay saved, and removal continues.
Non-interactive removal skips restoration. Interactive Debloat maintenance offers
individual restoration from the same profile. Only the selected key is read,
restored and retired from the journal. Unreadable or unverified entries remain
available for retry. Selecting the adjustment action opens the regular groups.

LG documents **Auto Start LG Channels** under General → Channels on supported
models. This is distinct from disabling the LG Channels service or changing the
power-on input. See the [LG TV user guide](https://kr.eguide.lgappstv.com/manual/w26_tv/w26_b06/enga.html).

The SSAP setter may be unavailable or rejected on a given firmware. Debloat
reports the rejected write for each affected setting. It verifies accepted writes
with a separate read. Debloat is skipped for non-interactive installs and
console installs using `--yes`.

### Additional Debloat choices

| Choice | Developer Mode | No-root with root SSH | Root edition with root SSH |
| --- | --- | --- | --- |
| LG promotional streams | Paired SSAP write if the original is readable and the firmware accepts the request | LG Settings Service | LG Settings Service |
| Debug log uploads to LG | Paired SSAP write after reading the original | LG Settings Service | LG Settings Service |
| Fault log uploads to LG | Paired SSAP write after reading the original | LG Settings Service | LG Settings Service |

All three choices require a readable original. For uploads, both the desktop
installer and the Homebrew settings panel save and restore the native JSON
boolean. The keys are `option/dbgLogUpload` and `option/faultLogUpload`.
Glasshouse reports that some TVs can re-enable debug log uploads at startup.
CYTV verifies the current value after a change. Checking again after a restart
requires a new read. See the [Glasshouse settings definitions](https://github.com/rorygallagher2024/glasshouse/blob/main/server/lib/lgsettings.js).

[Reveal80's debloater](https://github.com/Reveal80/lg-webos-debloat) reports
the extra promotion switch on webOS 22. Its reversible app hiding also removes
access to a hidden app. CYTV keeps those apps available to open.
[Glasshouse](https://rorygallagher2024.github.io/glasshouse/IMPLEMENTATION/#apps-kept-ready-in-the-background)
observed different preload persistence across firmware and found that webOS can
rewrite the preload file. A user-facing preload control would need verified
behavior after standby and cold boot, and a way to restore the original
policy during normal use.
[CleanYourTV for LG webOS](https://lasharor.github.io/cleanyourtv-WebOS/debloat/)
also controls telemetry services and ad domains while its launcher is Home.

### Root domain blocking

After installing a compatible Root edition, open **Maintenance → Advanced → Adjust LG
settings (Debloat) → Ad and tracking domain blocking** using its saved Root SSH profile.
If offered a saved LG setting to restore, choose **Adjust LG settings (Debloat)**
to continue. The default choice keeps the current configuration. **On** applies
the list below. **Off** removes the CYTV mount and its saved preference. The
installer reads the service state again after a change. A pending or incomplete
state means the read-only table has not been verified. Restart the TV and reopen
Debloat if a mount is busy. Another tool’s hosts mount can prevent activation.
If another mount covers CYTV’s table, turn off that tool through its own controls
before choosing Off here. CYTV leaves the other tool’s mount in place.

The initial list contains the following exact names.

| Purpose | Hostnames |
| --- | --- |
| LG advertising | `ad.lgappstv.com`, `ad.lgsmartad.com`, `info.lgsmartad.net`, `lgads.tv` |
| Regional advertising | `us.ad.lgsmartad.com`, `gb.ad.lgsmartad.com`, `de.ad.lgsmartad.com`, `pt.ad.lgsmartad.com`, `fi.info.lgsmartad.com` |
| Tracking and ad usage | `tracking.lgtvsdp.com`, `aic.api.adts.lgtvcommon.com` |
| Alphonso automatic content recognition | `prov-lg.alphonso.tv`, `eulacheck.alphonso.tv`, `eu-acr34.alphonso.tv`, `eu-acr86.alphonso.tv`, `tkacr37.alphonso.tv`, `tkacr41.alphonso.tv` |

The list draws on the [Glasshouse implementation](https://github.com/rorygallagher2024/glasshouse/blob/v0.162.0/server/lib/privacy.js),
[observed US ACR traffic](https://github.com/IlgarNEU/Watching-the-Watchers),
[a Portuguese DNS capture](https://gist.github.com/nuno-f-rocha-alb/b45ab4f2471c38b3697c0e1ebea3d48a)
and the [LG domain guide](https://cleanyour.tv/not-android#lg-2025). Clock,
store, update and LG Channels service domains stay available. Cached connections,
other hostnames, hard-coded IPs and apps using an independent resolver can
still reach advertising or tracking services. No blocklist download, proxy or
router change is involved.

The existing private Root service calls the verified runtime inside the system
mount namespace. It copies the current `/etc/hosts` bytes, appends exact IPv4
and IPv6 sinkhole entries, and bind-mounts that copy read-only. The generated
file `domain-blocking.hosts` in the Root private state records opt-in. A checksum
protects against silently discarding changes to the generated file. Symlinks,
conflicting custom mappings and foreign mounts prevent takeover. Off exposes
the underlying hosts file, including any changes made to it independently.
The existing Root startup callback can rebuild the table from the current
firmware hosts file after a normal boot. If startup recovery or mount isolation
prevents this, Debloat shows the inactive state. Removing Root clears the option.
Updates that suspend Root clear it before replacing the runtime, including when
an update is later cancelled. Enable it again after the update if desired.

A generic No-root rejection of Home Promotion or Content Recommendation includes
the [LG manual path for webOS 6 and 22](https://www.lg.com/nz/support/product-support/troubleshooting/help-library/cs-CT52007864-20153529296644OLT/).

## Application and persistence

The installer sends a bounded `cytvSetup` object through the existing
`com.webos.applicationManager/launch` method to the installed edition's Home app.
The object contains a random request identity plus built-in theme, weather and
optional validated TV-name choices. TV naming writes the existing `tvhome.name`
preference and does not add an application-managed loading screen. This does not rewrite packages, inventory, private recovery data or LS2
permissions. It adds no network endpoint or elevated service API.

The shared `launcher/install-settings.js` handler reads initial launch parameters
and `webOSRelaunch` parameters after Home readiness. It validates the exact fields,
writes existing app-owned preferences with readback and reloads only Home's web
interface. Normal theme startup validates the chosen built-in theme. A saved city
and weather preferences are preserved; weather opt-in uses automatic location
when no city exists.

The localStorage marker `tvhome.installer.settings.v1` stores the last request
identity so stale launch parameters cannot override later TV-side changes or
create a reload loop. Invalid input causes no writes. Storage errors leave the
marker uncommitted and display the existing save-error toast. Root reinstallation
retains its existing full-removal semantics before this optional stage.

**Home screen name** is available during Root Edition installation. The field
is optional, and blank input keeps the current name. Enter `Home` explicitly to
reset it. The Root CLI accepts `--tv-name` for scripted installations.

The installer selects the existing Root primary launch point, requests a title
change and checks the same ID and exact title with `listLaunchPoints`. Missing
or ambiguous points, denied writes, timeouts and readback mismatches remain
unconfirmed. The installer sends the Home preference separately with the
cosmetic launch parameters. The preference is stored in Home’s local storage.
Root updater profile formats remain compatible with installed supervisors. An
update or full reinstall that clears app storage may reset the name. Blank input
skips renaming after installation.

Diagnostics report `saved` or `unconfirmed` for `launchpoint_title`, and
`requested-in-home` or `unconfirmed` for `tv_name`. Root hardware acceptance
still needs to check LG Home, the system loading screen, Home-button launch
and persistence after app and TV restart.

Optional service choices use their existing APIs after installation:

- Renewal uses its existing `enable`/`disable` API and checks enabled state and
  scheduling/storage errors. Saving an enabled preference does not prove that
  LG extended the session.
- Firmware blocking reads Homebrew configuration, changes only `blockUpdates`,
  then reads the configuration back. Missing, unsupported or non-root Homebrew
  cannot trigger a write. No TV restart is performed; the existing real-restart,
  security-update and effective-blocking limitations still apply.

The desktop presents three exclusive theme cards using bundled offline previews.
Weather and the mode feature use keyboard-accessible two-state switches. Before
showing the stage, the installer reads the current renewal/Homebrew preference
with a bounded read-only request. A known value initializes the mode switch;
failed reads leave it disabled and explicitly untested. An unchanged switch is
omitted from the write request. The console/Android **Keep current settings**
choice also omits service writes. Explicit On/Off requests remain distinct.

Home stores app sorting locally. The desktop switch starts at **Keep current
settings** and cycles through **On** and **Off**. Continuing from the middle
position omits the sorting preference from the appearance request.
There is no automatic retry after an uncertain write. Each optional failure is
reported separately from core package installation. Redacted diagnostics retain
only fixed result categories under `tv.installation_settings`; appearance remains
`requested-in-home`, rather than claiming physical acceptance. Cancelling
customization preserves installation success and records the Home check as
untested. If interrupted before optional configuration, check the settings on
the TV afterward; recovery never replays those requests.

## Verification

`tests/cytv/test_install_settings.py`, `tests/installer-settings.cjs` and
`tests/installer-settings-ui.cjs` exercise mode boundaries, post-install ordering,
launch parameters, one-time storage, storage failure, partial Homebrew writes and
readback, renewal errors, Android skip/off choices and diagnostic projections.
Desktop widget coverage exercises mode-specific controls, Ribbon weather gating
and wrapped layout at the minimum supported window size. Existing profile startup
checks cover readiness/recovery behavior. These checks do not establish physical
weather, renewal, firmware blocking, standby or cold-boot acceptance.
