# Manage apps on Home

Hold OK on an app for 0.6 seconds to pick it up. Use the arrows to move it,
press OK to place it, or Back to cancel. With a pointer, hold the tile,
release, point at its new position and click to place it.

With short presses, open **Home settings → Tiles and grid → Edit tiles**. Press
OK to pick up the focused tile. Move it with the arrows and press OK to
place it, or select **Hide from Home** and press OK. Back cancels the current
move. Press Back in tile selection to exit editing.

The **+ / Add app** tile stays last when shown. It lists installed apps which
are not on Home, including apps previously hidden here. Selecting one adds
it at the end, before + when shown. This does not install software.

From a list row, press Left to reach **All**, **Hidden** and **HDMI inputs**.
Move left or right to filter, then down to return to the list. The counter
shows the focused row's position in this filter. A hidden input can appear
under both **Hidden** and **HDMI inputs**.

To add several tiles, press Right on a row and choose **Select multiple**.
Mark or unmark items with OK. Your selection stays active across filters.
Press Right and confirm **Add (N)** to save the tiles together in selection
order. Back cancels the entire selection. If an item disappears while you
choose, review the remaining selections before confirming. With a pointer,
click the filters, rows and action buttons directly.

To pin a launchable HDMI input, select it in **+ / Add app**. Press OK on
its tile to switch inputs. Hold OK to move or hide it like an app. Move it
to the first position to give it first focus on Home startup. The tile uses
the TV’s input label and shows a dot when the TV reports it connected.

To hide an app, pick it up and move down beyond the last row of apps to
**Hide from Home**, then press OK. The pointer can select this button directly.
The app remains installed on the TV. **Undo** receives focus immediately;
press OK to restore the original layout, or Back/an arrow to dismiss Undo.
You can also restore the app later through +. Hiding every app leaves + available when shown. If + is hidden, the top controls
and Settings remain accessible.

<a id="hide-the--tile-unreleased-candidate"></a>

## Hide the + tile (Home 1.6.0)

In both editions, open **Home settings → Tiles and grid** and turn off
**Show Add app tile**. The default is on. This only hides +; it keeps your
app selection, ordering and editing controls. Use **Add app** in the same
settings section to add apps or restore hidden ones without showing + again.
The choice survives restart and is included in the layout saved for system
update/rollback recovery. A failed save leaves the previous choice active.

## Live TV discovery (published in v1.12.1)

**+ / Add app** can offer the broadcast tuner under the TV's own localized name
(for example, Live TV) when Application Manager reports it installed. Some
firmware omits the tuner from launch points and marks its app invisible; the
published service includes this discovered tuner without exposing other hidden system
apps. It does not invent an app on models where the tuner is not discovered.

No-root needs the updated Home Helper for picker refresh and the updated installer
for initial inventory. Root needs the updated Home package. An unsupported or
failed supplementary query preserves the normal app list. These changes are in published v1.12.1. Discovery is verified separately from launching
channels; tuner launch and firmware-specific compatibility still need TV acceptance.

## Inventory and persistence

<a id="confirmed-removals-and-live-no-root-icons-unreleased"></a>

### Confirmed removals and live No-root icons

Home updates the grid and the picker after Application Manager
confirms that an app is no longer installed. It removes the app from the saved
catalog, order and hidden IDs, and saves the change immediately. Newly discovered
apps remain in the picker until selected. Closing the picker rebuilds Home so a
removed tile cannot remain visible behind it. While the app grid is visible and
idle, Home checks for changes once a minute and keeps the selected tile when it
is still installed.

A successful launch-point read alone is not removal evidence. No-root makes a
bounded supplementary installed-app query; Root supplies IDs from its complete
installed-app response before display limits and hidden-app filtering. Missing,
denied, malformed, oversized, contradictory or legacy confirmation preserves
saved apps. A valid empty installed catalog can clear an empty fresh catalog.

When discoveries and saved apps would exceed the 200-app catalog limit,
Home keeps visible tiles first, then hidden apps, then other discoveries
that fit. This limit can leave new apps out of the picker. Confirmed removals
still free their slots. A failed layout write keeps the previous Home view.

No-root resolves image variants during live discovery, including apps installed
after CYTV setup. It embeds supported images fetched only from the selected TV,
without redirects or credentials. Image failures retain an older usable icon
where available. Fixed time/size budgets can still leave an icon unavailable;
this does not guarantee every picker icon or resolve every firmware resource issue.
The optional confirmation query leaves time for image loading when it is silent.

A local `catalogConfirmed` flag inside `tvhome.layout` prevents the original
packaged inventory from reintroducing removed apps on ordinary restart. Old
layouts still migrate. Root system snapshots omit that cache flag to remain
readable by older rollback packages; they retain the pruned catalog and order, including the snapshot inventory.
Root snapshots use the packaged Home icon for inventory entries with no image,
so an unavailable icon cannot block the update. After restoring a snapshot, a
fresh confirmation re-establishes the flag.
No-root profile backups preserve the layout. Storage failures keep the previous
in-memory model and report that changes could not be saved. If the stored layout
cannot be read, Home displays its fallback layout and preserves the stored data
for recovery. Normal catalog refresh and layout edits cannot overwrite it.

See the [catalog verification notes](history/2026-11-11-issue505-inventory.md)
for the tested scenarios and device limitations.

### Root store apps and picker utilities (published in v1.12.1)

The published Root service uses Application Manager's general `listApps` query
instead of `dev/listApps`, so its fresh catalog can include Content Store apps
alongside sideloaded apps. Hidden system apps remain filtered, with the existing
exception for the discovered broadcast tuner. No-root keeps its existing paired
SSAP transport.

In both editions, **+ / Add app** excludes Ares Hosted App
(`com.sdk.ares.hostedapp`) and Root Updater (`com.cleanyourtv.root.updater`),
including entries in a saved catalog. Existing Home tiles for these utilities
are preserved. This picker filter does not uninstall or disable either utility.
Published v1.12.1 includes these Home/Root packages.
The shared Home catalog applies the same visibility and duplicate-ID rules to
raw inventory, service replies and saved catalogs. Only an actually discovered
Live TV app bypasses the platform's hidden/invisible flags; a missing tuner is
never synthesized. User-hidden Home apps remain restorable through the picker.

The launcher asks its edition's service for a fresh inventory whenever the app picker opens.
No-root uses the helper's existing SSAP pairing key and the TV's local network
addresses. Root uses a fixed, read-only Application Manager query. Both requests
are bounded. A missing pairing key, denied request or timeout falls back to the
saved inventory with an explicit message. No pairing dialog is intentionally
started, and no uninstall endpoint is called.

Published v1.12.1 also tries Home's own service when the No-root cross-package
inventory request fails or times out. This fallback needs matching updated Home
and Home Helper packages and an already running Helper with its existing pairing
key. It does not start Helper or change TV permissions. A stopped/older Helper
or unavailable pairing still leaves the saved inventory usable. Physical-device
confirmation is pending; this does not establish resolution of #207.

Published v1.12.1 replaces older remote icon URLs with fresh remote URLs. Packaged
and embedded icons remain preferred over remote metadata, and an omitted icon
keeps the previous one. This corrects stale URL retention; it does not resolve
certificate rejection or guarantee that the TV's resource URLs stay valid.

In v1.13.0 / Root 0.13.2, #416 gives apps already shown on Home first access
to its bounded icon cache. Adding an app whose icon was omitted requests it
again with that app first. The catalog order and 512 KiB total / 32 KiB per-file
limits stay unchanged, so a large catalog can still contain missing icons in
the picker. This needs a rebuilt Root Home package and service; older services
keep their original allocation order. The change is published; confirmation on the reporter's TV remains pending. Controls and saved layout formats are unchanged.

The new UI requires the corresponding updated service package for fresh discovery.
With an older service it can still manage the saved inventory. A live television
check is required before claiming compatibility with a specific firmware.

`tvhome.layout` stores order, hidden IDs, the optional boolean `showAddApp` (default true)
and the known app catalog in localStorage.
Existing `tvhome.order` and configured hidden apps migrate on first use. Discovery
never automatically adds tiles. The no-root profile backup includes the new key,
so the updater can restore it along with the existing settings. Root retains the
layout in its application storage across in-place updates.

### No-root icon candidates from both catalogs

Installer personalization and live refresh can try icon metadata from
`listLaunchPoints` and `listApps` for the same installed app. This preserves
the tuner launch point's artwork when its supplemental metadata only contains
a package-relative filename. TV resource paths with a resource ID are resolved
on the selected TV. Missing or failed images still use the existing fallback.
The secondary catalog supplies icon candidates without exposing additional
hidden applications.

During personalization, the installer can scale oversized PNG, JPEG and WebP
icons to fit the existing packaged icon limit. Home can replace an older
placeholder for the same app while preserving confirmed app removals. Live
refresh continues to use its smaller download limit.

## Local verification

Run `bash scripts/test.sh` in a Python environment containing the project dependencies.
The model, service transport and profile tests are in `tests/apps/`.
Run the browser scenarios separately:

```sh
PLAYWRIGHT_MODULE=/absolute/path/to/playwright node tests/apps/ui.cjs
node tests/themes/add-tile-ui.cjs
```

The browser test uses simulated TV replies and an isolated Chrome profile; it
checks remote/pointer hold, movement/cancellation, hide/undo, multirow navigation,
empty screen, addition, offline fallback and restart persistence.
