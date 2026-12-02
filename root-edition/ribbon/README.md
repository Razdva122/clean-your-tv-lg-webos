# Root Ribbon development build

Root Home keeps its normal CARD identity, renderer, profile and wallpaper. In
the standard Root build the resident CARD handles webOS relaunch events. A bare relaunch
or the C3 system Home request (`launchType=homeKey`, `activateType=home`)
with the confirmed Ribbon theme asks the existing Root status
service for the current compositor context before calling native activation.
With one external content CARD it opens the companion POPUP. The companion
hides its own window on Back. When the companion is missing, the query fails,
or the current screen is ambiguous, Home activates its normal CARD.

A repeated Home over the same visible popup keeps the current cards and editor.
The full CARD masks its Ribbon strip before delegating. Once the popup renderer
is ready, the CARD rechecks the external foreground and grants a short permit
to show the cards. Back cancels a pending show. On return to full Home the CARD
waits for the compositor to report the companion absent before exposing its strip.
The Root Home origin stores one numeric command counter
(`tvhome.root.ribbon.sequence.v1`) so a reopened document can retire an older
popup. While the strip is visible, the CARD checks which application is underneath.
When that application changes, the Root service verifies the installed companion
and rechecks the visible window and current Home request before closing Ribbon.
The application identifiers used for comparison stay inside the service.
If Home is pressed while the previous popup is closing, the service waits up
to two seconds for the compositor to remove it and checks the underlying CARD
again. If the surface remains visible or the app changed again, a fresh Home
press is needed after the transition.
If the service restarts while the popup stays on screen, it loses its ownership
record. Home stops monitoring that presentation. Back still hides Ribbon, and
the next Home press establishes a fresh session over the current application.

Cold Home startup and explicit settings or recovery launches use the fullscreen
CARD. Ribbon preloads its companion after the renderer is ready. Other themes
and unconfirmed theme previews use the fullscreen CARD. The popup loads the
renderer from its packaged inventory after localization is ready. On each
invocation it receives the current visible tiles from Home. Hold OK on a tile until its move arrows appear over the app. Release OK,
then use Left or Right to move it. A separate OK saves; Back cancels the move.
Outside the editor, Back hides the popup. The canonical CARD writes the order
and returns its current layout to the popup. Each displayed layout has a
one-use token. Home checks the submitted permutation against the visible
inventory and the layout that was displayed before saving it.

While the move arrows are visible, press Up and OK, or click the × above the
selected tile, to hide that app in both windows. Select Undo to restore it to
its previous position. Back dismisses Undo and keeps Ribbon open. To restore
the app later, use Add app in full Home.

## Build

From the repository root, install the normal build dependencies and provide a
private inventory in the format returned by the installer's TV inventory reader.

```sh
.venv-cytv/bin/python root-edition/ribbon/build.py --integrated \
  --inventory /path/to/private-inventory.json --output dist/root-ribbon-candidate
```

Use a fresh output directory. The `root/` subdirectory contains the normal Root
development bundle with the relaunch handler. The normal installer reconstructs
the service-free popup from the embedded
recipe. No separate IPK is needed. The integrated CARD reads the user's selected theme; select the
built-in Ribbon theme to exercise popup routing. Both renderer packages target
1920×1080. Personalized IPKs contain the device's app inventory and artwork.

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
node root-edition/ribbon/card.test.cjs
node root-edition/ribbon/popup.test.cjs
node root-edition/ribbon/route.test.cjs
node root-edition/service/test-presentation.cjs
```

| Case | Expected observation |
| --- | --- |
| RIB-C3-01 | Launch Root Home with Ribbon selected. The fullscreen CARD shows cards over the bundled Black Hole wallpaper. |
| RIB-C3-02 | From a selected item in the YouTube catalog, press Home. The catalog and Ribbon appear together. Press Back once. The popup disappears and the same catalog item has focus. |
| RIB-C3-03 | Hold OK on a selected popup card. Move it and cancel with Back. Repeat and save with a separate OK. The underlying app stays visible during both edits. Reopen Ribbon and full Home to verify the same saved order. |
| RIB-C3-04 | Hold OK on a popup tile. Hide it with Up and OK, then undo. Verify its original position. Repeat with the pointer, dismiss Undo with Back, and reopen both windows to verify the tile stays hidden. |

For the overlay case, verify that cards are visible over the catalog. A
registered foreground popup can still be transparent while its renderer is
waiting. Compare the selected YouTube screen before Home and after Back.
Keep the source of Home input and the provider of foreground context in the
device record. A developer application relaunch covers the application entry;
physical Home on an installed Root system also exercises native routing.
