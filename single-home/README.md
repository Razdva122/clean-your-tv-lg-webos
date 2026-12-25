# Single-package Home pilot

The private 1080p package installs one tile and one bundled JavaScript service under the development ID `io.github.razdva122.cytvhomepilot`. Its main screen uses the product launcher in `launcher/`, including application artwork, bundled themes, wallpaper and the Home layout editor. The Russian/English setup screen requests LG consent to read the app catalog. Background startup has its own control in Settings and is off on a fresh install. The launcher can also open before pairing. Its app catalog becomes available after the TV owner approves the native prompt.

Homebrew Update retains the pilot's pairing. On the first successful catalog read the product Home imports the old pilot tile order, including a deliberately empty selection, if the user has no product layout yet. Later launches use the product's regular layout and theme storage. Other package IDs have their own application data. The physical Home button retains its system behavior.

After installing the project dependencies, build from the checkout root using the project Python environment. Runtime sources must be in the Git index. Select a new output path for each build.

```sh
.venv-cytv/bin/python single-home/build.py build --output build/single-home/pilot.ipk
.venv-cytv/bin/python single-home/build.py catalog --ipk build/single-home/pilot.ipk --base-url https://example.org/private-home --output build/single-home/feed
```

Use the base URL actually serving the private feed. Add its `apps.json` in Homebrew Channel, install the card, then open Home. After pairing, Home shows installed applications. To enable background startup, open Settings and select **Start the service when the TV turns on**. Select **Stop background startup** to cancel it. If the TV cannot confirm cancellation, reopen Settings and retry Stop. Pairing again and updating the package preserve that choice, including an existing pairing with startup off. A service callback can run while HDMI stays in the foreground. Use a distinct numeric `--version` for a selected update test.

For physical acceptance, verify the actual packaged service's harmless storage canary across service exit, upgrade, restart and power loss before submitting a real pairing request. Check a boot-scoped callback receipt before crediting background startup. The [design and acceptance cases](../docs/superpowers/specs/2026-11-28-single-package-home-design.md) define the evidence required for publication.


## Desktop No-root parity

The desktop installer is the reference for the product files and setup. The pilot has a different application ID and controller. A successful pilot install does not qualify the desktop product for publication.

For a private component comparison, run the following with the unpersonalized payload extracted from the verified desktop installer and the URL that will serve the feed. Select the TV's resolution. The feed carries the original Home, native Helper and Screensaver IPKs, plus Ribbon when the selected payload includes it. Installing the cards individually does not perform the desktop setup steps.

```sh
.venv-cytv/bin/python single-home/build.py desktop-catalog --desktop-payload /path/to/desktop/payload --resolution 1920x1080 --base-url https://example.org/private-home --output build/desktop-reference-feed
```

The [one-tile installer build](../homebrew/build.py) accepts `--desktop-payload` for both offline payload assembly and final packaging. With a compatible single-tile desktop build, it copies both Home resolutions, Helper, Screensaver and the fallback image directly from that build. Release assembly compares the packaged No-root files to the selected desktop installer's payload before including the Homebrew candidate. Retain the existing signed update and rollback contracts.

The public v1.30.0 desktop release uses visible Home and Helper packages. The one-tile installer expects the second-generation product and supervisor. Hiding the v1.30.0 apps would change their IPKs. A single installer entry that deploys those original packages and configures them on an unrooted TV remains an open requirement. Acceptance also requires matching installed files after the per-TV app catalog and connection type are applied, real pairing, Home control, startup and durable Stop.

For a private single catalog entry, pass `--setup-version` with a new numeric version to `desktop-catalog`. Select **Open catalog in Homebrew Channel**, confirm the repository in Homebrew and choose Install or Update on each component card. Homebrew receives the IPK URL and SHA-256 from each card’s manifest. Return to Setup after installing the missing components. The checklist refreshes when Setup becomes visible. Use **Check again** to repeat the query. Counts reflect presence only. Versions in the list are catalog versions, so check the installed Helper version in Homebrew before opening Helper setup. Once all required components are present, open Home Helper to approve SSAP pairing and review startup.

The standalone Setup tile does not manage a separate Root, System Updater or full Installer installation. When one of those apps is detected, Setup shows its checklist and directs the owner to the main product without offering another installation or pairing. An unconfirmed ownership check also hides those actions. This package never submits an installation itself.

The setup card opens the common native Helper's manual configuration window. Pressing OK on its focused pairing button starts the LG consent flow. Opening the window alone checks its private storage. A first approval can request the existing desktop activation using the current initial Stop generation. An explicit Stop is retained during later pairings. PC-provisioned credentials continue to take precedence. Ordinary boot and controller starts have no manual window. The [C3 hardware results](https://github.com/Razdva122/clean-your-tv-lg-webos/blob/694ec565187eb9b2e22550cd09f35475fff617c3/docs/history/2026-11-28-homebrew-desktop-parity-c3.md) list verified behavior and remaining checks.

## Compatibility and catalog review

The two private cards have different API prerequisites. Setup uses LG's application query to check component presence (webOS 4.0+). The Home pilot uses DB8 and Keymanager3 to store a pairing credential (webOS TV 24 / 9.0+ for Keymanager3). If storage verification fails, the pairing control is disabled and the owner can still open Home. Neither card runs an inbound network server. The Home service connects to the TV's own SSAP endpoint as a client. Updates and package removal go through Homebrew Channel. [LG Application Manager](https://webostv.developer.lge.com/develop/references/application-manager#getapploadstatus) · [LG Keymanager3](https://webostv.developer.lge.com/develop/references/keymanager3)

The private feeds use those API versions as lower bounds for QA. Before declaring a public `requirements.webosRelease`, run the selected IPK on the oldest release to be claimed. Exercise every control with arrows and OK, including pairing, settings, layout, themes, wallpaper and returning to Home. For the separate native desktop components, verify the selected ARM payload and graphics on their own target. Record unavailable features, actual foreground behavior, and cleanup both after Stop and on direct Homebrew removal with startup enabled. A surviving scheduled callback or active modification blocks submission. The unrooted, HDMI and rollback cases are in the [pilot acceptance plan](../docs/superpowers/specs/2026-11-28-single-package-home-design.md#proposed-hardware-acceptance). [Proposed webOSBrew review rules](https://github.com/webosbrew/apps-repo/pull/396)
