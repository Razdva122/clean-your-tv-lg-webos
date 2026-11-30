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
