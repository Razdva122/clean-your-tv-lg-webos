# One-window No-root compositor probe

Build both QA resolutions from the repository root with the project Python
environment:

```sh
python prototypes/no-root-ribbon/single-window/build.py
```

The IPKs in `dist/ribbon-single-window/` have independent IDs
`com.cleanyourtv.lab.ribbonwindow.hd` and `com.cleanyourtv.lab.ribbonwindow.fhd`.
Each contains one popup web app and its own private readiness service. An
ordinary launch selects the full wallpaper. Launch parameters
`{"mode":"ribbon"}` select the lower strip. Both await a successful call
to the local service before activating. The Wallpaper and Ribbon controls switch
the same window between modes. Back hides it for the next launch.

For the device check, record the selected YouTube card and the background
outside the strip. Launch the probe cold, press Back once, and repeat the launch
and Back. Check focus, visible pixels and the selected card independently.
Then launch in full mode, switch to Ribbon in the same document and press
Back. Keep the physical Home button assigned to the installed launcher.

This probes composition and focus. The image is the bundled Ribbon still.
Production routing, Helper lifecycle and Stop, video wallpaper playback and
other installed themes require their own integration checks.

## Rehearse the full No-root Home under its own ID

Build the FHD QA app from the exact selected desktop launcher. Use the SHA-256
recorded when the launcher was selected.

```sh
python prototypes/no-root-ribbon/single-window/build-isolated.py \
  --launcher "$LAUNCHER_IPK" --sha256 "$LAUNCHER_SHA256" --output "$QA_OUTPUT"
```

The output contains one hidden popup app, `com.cleanyourtv.lab.singlehome`,
with its own browser origin and one private service. Install the IPK through
the ordinary supported QA package installer. Open the QA app with `{}` to show
the full Home. Select **Settings → Themes → Ribbon**. Bring the intended
underlying app to the foreground, then launch the QA ID with these parameters.

```json
{"cytvHome":{"reason":"home","generation":17}}
```

The fixture describes content beneath the popup. Real WAM handles activation,
visibility and native Back/hide. In Ribbon, hold OK, move a card, then press
Back to cancel editing. A second Back hides the QA popup. Repeat the launch
to check the resident window. Ordinary launch opens the full Home again.
Use **Settings → Wallpapers → Black Hole** and return to Home to check the
selected wallpaper and decoder. Keep QA settings in this app's own origin.

The six packaged catalog cards are synthetic. The service supplies a fixed
generation and session to its own app. It has no outgoing calls, and all
renderer bus calls pass through the three-method allowlist in
`isolated-bridge.js`. The app requests no system permission groups. URL
loading is restricted by its entry-page content security policy. The production
media-cache service is absent. The packaged Home uses its existing verified
local video fallback. The default fixture advertises an HD panel. Pass
`--uhd` for the C3's UHD panel with a 1920×1080 app viewport. This selects
the packaged 4K stream while keeping the same window and service permissions.
The generated `isolation.json` records the input and
output hashes, per-file changes, exclusions and private service inventory.

To run the browser rehearsal on a desktop with Playwright and Chrome, extract
the IPK data into a temporary directory, then run the test below. It checks
decoder progress in the actual settings-selected wallpaper, the displayed
resolution, theme selection, editing, Back and resident relaunch. It also
asserts which service methods leave the QA page and rejects unrelated callers.

```sh
node prototypes/no-root-ribbon/single-window/verify-isolated.cjs "$EXTRACTED_DATA"
```

For offline update compatibility, point the following rehearsal at the archived
b512 macOS ZIP and a candidate directory containing `launcher.ipk`,
`launcher-720p.ipk`, `ribbon.ipk`, `ribbon-720p.ipk` and `helper.ipk`.
It verifies the archived product reader, signs synthetic release tags with a
disposable key, runs the normal product manager, repeats the check on the same
saved profile, then rolls back from its retained cache. Platform package
events, network transport, graphics and Home health run in a host simulation.

```sh
python prototypes/no-root-ribbon/single-window/rehearse-existing.py \
  --predecessor "$B512_MACOS_ZIP" --payload "$CANDIDATE_PAYLOAD"
```
