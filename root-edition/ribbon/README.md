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

## Legacy popup compatibility builds

The legacy Root build uses one transparent webOS window for the full Home and the
Ribbon strip. The window starts transparent. A Root Home key request uses the
existing private presentation service to confirm an eligible foreground app.
With Ribbon selected, the lower strip appears and the app stays visible above
it. A normal cold app launch opens full Home with its wallpaper. A fresh Home
request also opens full Home when the compositor responds but the foreground
cannot be classified for Ribbon. Classic, Liquid Glass, unaccepted theme
previews, and Settings use the full view.

A repeated Home keeps the displayed strip and selection. Back closes the
current dialog or editor first. From the main grid it hides Home and returns
focus to the underlying app. Changing the underlying app dismisses Ribbon.
The main renderer keeps one profile for both views. The installed Ribbon
companion identity is retained for wire-3 install and rollback and closes when
launched.

Hold OK on a tile until its move arrows appear. Release OK, then use Left or
Right to move it. A separate OK saves. Back cancels the move. With the move
arrows visible, press Up and OK or select the × to hide the app. Select Undo
to restore its previous position. Add app in full Home restores a hidden app
after Undo is dismissed.

## Build

From the repository root, install the normal build dependencies and provide a
private inventory in the format returned by the installer's TV inventory reader.

```sh
.venv-cytv/bin/python root-edition/ribbon/build.py --integrated \
  --inventory /path/to/private-inventory.json --output dist/root-ribbon-candidate
```

Use a fresh output directory. The `root/` subdirectory contains the normal Root
development bundle. The installer reconstructs the service-free compatibility
companion from the embedded recipe. Select the built-in Ribbon theme to
exercise the normal Home route. The default experiment targets 1920×1080.
Personalized IPKs contain the device's app inventory and artwork.

Omit `--integrated` to build two isolated developer apps. On a TV running
No-root, the QA controller can query the existing Root presentation reader
over its authorized test connection and immediately launch the **test CARD**
with `{ "ribbonTestContent": true }` or `false` according to the observed
result. The test CARD then makes the launch decision. The integrated build
accepts the context solely from its own Root service.

## No-root development packages

Build the canonical No-root Home and the compatibility package for existing installers:

```sh
.venv-cytv/bin/python scripts/build-no-root-ribbon.py --version 1.23.5 \
  --resolution 1920x1080 --output build/no-root-ribbon
```

Use a new output directory. The build emits `launcher.ipk`, `ribbon.ipk` and
`SHA256SUMS`. The usual Home ID owns the renderer, stored profile and private
renewal service. A normal launch opens the selected theme with its wallpaper.
For a physical Home request the same window checks the request generation
against Helper. With a fresh eligible underlay and Ribbon selected, it shows
the strip and releases the wallpaper decoder. Classic, Liquid Glass and theme
previews use the full layout. Back first handles the current editor or dialog;
from the main grid it hides the window. An expired or invalid physical request
cannot activate it.

Older wire-3 installers verify and restore a matching companion. The
compatibility IPK retains that identity and closes if launched. The renderer,
tile order and settings live in the canonical Home.

## Verification

```sh
node root-edition/ribbon/home-entry.test.cjs
node root-edition/ribbon/no-root-entry.test.cjs
node root-edition/ribbon/root-window.test.cjs
node root-edition/ribbon/card.test.cjs
node root-edition/ribbon/popup.test.cjs
node root-edition/ribbon/route.test.cjs
node root-edition/service/test-presentation.cjs
```

| Case | Expected observation |
| --- | --- |
| RIB-C3-01 | Launch Root Home with Ribbon selected. Full Home shows cards over the bundled Black Hole wallpaper. |
| RIB-C3-02 | From a selected item in the YouTube catalog, press Home. The catalog and Ribbon appear together. Press Back once. The popup disappears and the same catalog item has focus. |
| RIB-C3-03 | Hold OK on a selected popup card. Move it and cancel with Back. Repeat and save with a separate OK. The underlying app stays visible during both edits. Reopen Ribbon and full Home to verify the same saved order. |
| RIB-C3-04 | Hold OK on a Ribbon tile. Hide it with Up and OK, then undo. Verify its original position. Repeat with the pointer, dismiss Undo with Back, and reopen both windows to verify the tile stays hidden. |

For the overlay case, verify that cards are visible over the catalog. A
registered foreground popup can still be transparent while its renderer is
waiting. Compare the selected YouTube screen before Home and after Back.
Keep the source of Home input and the provider of foreground context in the
device record. A developer application relaunch covers the application entry;
physical Home on an installed Root system also exercises native routing.
