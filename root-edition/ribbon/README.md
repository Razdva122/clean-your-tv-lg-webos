# Root Ribbon development build

Root Home keeps its normal CARD identity, renderer, profile and wallpaper. In
the opt-in build the resident CARD handles webOS relaunch events. On a bare
relaunch with the confirmed Ribbon theme, it asks its existing Root status
service for the current compositor context before calling native activation.
With one external content CARD it opens the companion POPUP. The companion
hides its own window on Back. When the companion is missing, the query fails,
or the current screen is ambiguous, Home activates its normal CARD.

Cold Home startup and explicit settings or recovery launches use the fullscreen
CARD. Ribbon preloads its companion after the renderer is ready. Other themes
and unconfirmed theme previews use the fullscreen CARD. The companion has its
own profile storage and takes the same initial inventory as the CARD.

## Build

From the repository root, install the normal build dependencies and provide a
private inventory in the format returned by the installer's TV inventory reader.

```sh
.venv-cytv/bin/python root-edition/ribbon/build.py --integrated \
  --inventory /path/to/private-inventory.json --output dist/root-ribbon-candidate
```

Use a fresh output directory. The `root/` subdirectory contains the normal Root
development bundle with the relaunch handler. The companion IPK sits next to
that directory. The integrated CARD reads the user's selected theme; select the
built-in Ribbon theme to exercise popup routing. Both renderer packages target
1920×1080. Personalized IPKs contain the device's app inventory and artwork.

Omit `--integrated` to build two isolated developer apps. On a TV running
No-root, the QA controller can query the existing Root presentation reader
over its authorized test connection and immediately launch the **test CARD**
with `{ "ribbonTestContent": true }` or `false` according to the observed
result. The test CARD then makes the launch decision. The integrated build
accepts the context solely from its own Root service.

## Verification

```sh
node root-edition/ribbon/home-entry.test.cjs
node root-edition/ribbon/card.test.cjs
node root-edition/ribbon/route.test.cjs
node root-edition/service/test-presentation.cjs
```

| Case | Expected observation |
| --- | --- |
| RIB-C3-01 | Launch Root Home with Ribbon selected. The fullscreen CARD shows cards over the bundled Black Hole wallpaper. |
| RIB-C3-02 | From a selected item in the YouTube catalog, press Home. The catalog and Ribbon appear together. Press Back once. The popup disappears and the same catalog item has focus. |

Keep the source of Home input and the provider of foreground context in the
device record. A developer application relaunch covers the application entry;
physical Home on an installed Root system also exercises native routing.
