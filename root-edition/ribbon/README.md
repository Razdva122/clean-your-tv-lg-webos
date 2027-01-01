# Root Ribbon development build

## Standard installers

Homebrew Setup carries the generic CARD and Overlay recipe in one installer.
Desktop uses the split build for Home Chooser, native Root and the C1
compositor filter in both supported resolutions. For supported existing
installations, see [update, optional startup and rollback](OTA.md).
The private development command below is unnecessary for normal installation.

Home checks Overlay identity, version and window type before previewing
or confirming Ribbon. A missing companion leaves the existing selection
intact. If Ribbon was already saved, Home keeps the local grid available.
Repair the installation and select Ribbon again to request the Home route.
Home sends the current layout with bounded embedded artwork and input labels.
Restoring a Ribbon profile requires a paint acknowledgement for that launch.

See [Desktop migration](../../docs/development/NO-ROOT-DESKTOP-SPLIT.md)
for Developer Mode and [No-root OTA](../../homebrew/SPLIT-OTA.md)
for supervised updates.

## CARD and Overlay development pair

Build with the normal TV web dependencies and use an unused output
directory. By default Home discovers apps on the TV. To test a private
inventory, add `--inventory /path/to/inventory.json` with at least one visible app. The optional check runs Chrome against the packaged web assets and
simulates the platform bridge.

```sh
python3 root-edition/ribbon/build_split.py --output build/split --check
node --test root-edition/ribbon/split-*.test.cjs
```

For a fresh Root Homebrew test, append `--installer-cache /private/cache` and
`--version X.Y.Z` to the build command. Use the private cache for the pinned
Python archive. The output includes a single offline `click.cytv.installer`
IPK. Install only that IPK through Homebrew after supported cleanup of any
previous edition. Standalone Home and Overlay archives are inspection outputs.
Keep the personalized build private. Do not publish it to the standard OTA feed.
See [No-root development catalog](../../homebrew/SPLIT.md) for the Helper variant.

Select LG Home in Home Chooser before running Setup. Setup verifies the embedded
Overlay recipe, installs it with an independent receipt and rechecks the owner
before registering the startup input. It never writes the Home Chooser selection
or restarts SAM. Return to LG Home in the chooser before supported removal.
In the same Setup open Settings and choose Remove entire product. Keep Setup
installed until verification finishes. If prompted, restart the TV, open Setup
again and continue the existing removal. Older installers may leave the
Overlay and its receipt behind.

Use a Desktop build from this branch for subsequent installations as well.
The retained removal record includes a tenth package. Desktop 1.40.0 rejects
that record during installation inspection even when Setup verified cleanup.
Keep the record intact and use the compatible installer. This also applies
when returning to the standard single-window Home.

* The startup target is `click.cytv.root.home` (CARD). When Home auto launch is
  enabled, Setup registers the CARD through EIM, saves the previous input in
  `native-input.json` and verifies selection. Restore only reselects the saved
  input if CARD is still selected. A newer HDMI selection survives removal.
  CARD owns the wallpaper, normal themes,
  settings and tile editor. Grid Back and system shortcuts pass through.
* After a saved transition to built-in Ribbon, CARD requests
  `click.cytv.root.overlay` from Home Chooser. Returning to a regular theme
  requests CARD. The owner confirms the route. A cancelled preview does
  nothing. A declined prompt can leave the previous Home target selected.
  While leaving the chooser, CARD keeps its local grid until the next launch
  so it cannot cover the chooser with a second overlay. A failed launch
  releases this hold. No-root retries failed route writes with a bounded delay.
* The first Ribbon row in CARD is temporarily inert. A matching paint receipt
  hides the row and releases video playback. Keys are never replayed. A launch
  refusal or missing receipt restores local interaction within 6.5 seconds.
* Direct Home can use the last cached order, titles and Add tile visibility
  without CARD. A missing cache on an unpersonalized install opens CARD to
  restore the layout. After the first paint, CARD can send one more snapshot
  containing smaller embedded icons. The 96,000-character artwork budget is
  independent of the catalog size. The strip renders eight interactive tiles
  at a time and loads images as you move using arrows or the wheel. Hold OK
  to edit in CARD. The gear opens CARD settings. Back closes the input list
  first, then the strip. The overlay has no service or video decoder.

For hardware acceptance verify owner-confirmed routes, actual system
settings and Wi-Fi, physical Home and Back over an app, startup after standby
and AC loss, wallpaper playback, and removal with the matching receipts on
hardware. Browser results cover the UI and message exchange only.


See the [migration sequence](../../homebrew/SPLIT-MIGRATION.md) and [Root OTA proposal](OTA.md) before planning an upgrade.

## Desktop native Root and C1

CARD owns settings, editing and startup. When Home control is enabled,
a saved Ribbon selection routes short Home to the verified Overlay.
Other committed themes route to CARD. Theme trials leave the route alone.
Only the matching CARD may submit a boolean selection to its private
service. That request cannot activate Home control or clear emergency Stop.

Standard native routing journals the additional SAM destination before
switching it. C1 uses the existing compositor filter with the same saved
choice. Loss of the companion invalidates the choice. Repair the pair
through the installer before selecting Ribbon again. Neither backend
requires Home Chooser. Test physical Home, emergency release and system
settings on the target firmware before accepting either backend.

## Verification

| Case | Expected observation |
| --- | --- |
| RIB-C3-01 | Launch Root Home with Ribbon selected. Full Home shows cards over the bundled Black Hole wallpaper. |
| RIB-C3-02 | From a selected item in the YouTube catalog, press Home. The catalog and Ribbon appear together. Press Back once. The Overlay disappears and the same catalog item has focus. |
| RIB-C3-03 | Hold OK on a selected Ribbon tile. Move it and cancel with Back. Repeat and save with a separate OK. CARD owns the editor. Reopen Ribbon and full Home to verify the same saved order. |
| RIB-C3-04 | Hold OK on a Ribbon tile. Hide it with Up and OK, then undo. Verify its original position. Repeat with the pointer, dismiss Undo with Back, and reopen both windows to verify the tile stays hidden. |

For the overlay case, verify that cards are visible over the catalog. A
registered foreground Overlay can still be transparent while its renderer is
waiting. Compare the selected YouTube screen before Home and after Back.
Keep the source of Home input and the provider of foreground context in the
device record. A developer application relaunch covers the application entry;
physical Home on an installed Root system also exercises native routing.
