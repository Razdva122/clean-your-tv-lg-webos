# Root Ribbon development build

Standard Root Home uses one transparent webOS window for the full Home and the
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
