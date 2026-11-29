# Root Ribbon experiment

This branch builds two 1920×1080 developer packages from the Root Home renderer.
Both packages use the same device inventory and default to the bundled Ribbon
theme. The Home CARD includes the Black Hole wallpaper. The companion POPUP
omits the Ribbon video variants, uses a transparent background and hides its
window on Back. The application's private storage is separate for each package.

From the repository root with the regular build dependencies installed:

```sh
node root-edition/ribbon/route.test.cjs
.venv-cytv/bin/python root-edition/ribbon/build.py --inventory /path/to/private-inventory.json --output dist/root-ribbon-c3
```

The inventory uses the format returned by the installer's TV inventory reader.
The resulting packages contain that device's application catalog and artwork.
Keep personalized IPKs local.

The test controller selects the destination before changing focus. It uses the
Home CARD on startup and the companion for a physical Home press when the Root
foreground query identifies a content CARD. On C3 the temporary controller
preloads the companion before the physical input check. Permanent Root startup
and Home routing are separate integration work.

| Case | Setup and expected observation |
| --- | --- |
| RIB-C3-01 | Launch Root Ribbon Home. Verify that the fullscreen CARD shows Ribbon cards over the bundled Black Hole wallpaper. |
| RIB-C3-02 | Open the YouTube catalog, remember its focused item and short-press physical Home. Verify that both the catalog and Ribbon are visible. Press Back once. Verify that the popup disappears and the same catalog item has focus. |
