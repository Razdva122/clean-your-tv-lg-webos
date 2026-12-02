# Migrating existing installations to Home with Ribbon

This development investigation tracks the separate migration required before
Ribbon can enter the release candidate. Its starting point is the original
installed updater. On 2026-12-01 the owner selected the desktop installer
for migration from standalone Root Updater. Acceptance requires preserving
the existing Root profile and verifying recovery after interruption.
For the test gen2 No-root installation the owner selected a single
desktop operation on 2026-11-30. The computer supplies the new System Updater
and Home with Ribbon together. Successful migration ends when the updated Home and
Ribbon are healthy. Returning the completed installation to its old
supervisor and engine is outside support. An interrupted installation must
still be recoverable. The standalone Root Updater has its own acceptance
requirements. If ordinary product Recovery offers a saved update, its
rollback restores that update's Home components and profile. The migrated
System Updater remains installed.

## Starting installations

| Starting installation | Desktop migration | Verification |
| --- | --- | --- |
| Published standalone Root Updater 0.6.10 and Root Home 0.27.0 | Enable System Updates from the desktop installer, then install the signed Root product through the System Updater. | On the project C3, the preliminary signed update reached Root Home 0.28.0 and Root Updater 0.6.11. The original worker completed, and both the Root and browser profiles matched. [Previous candidate ledger](https://github.com/Razdva122/clean-your-tv-lg-webos/pull/893) |
| Archived FHD No-root Home 1.22.0 with single-tile System Updater gen2, engine 2.0.0 | Run the desktop gen2 migration. It preserves the profile and updates the supervisor, engine and Home components in one operation. | On C3 the installer resumed after an interruption following profile capture and after an interruption during vendor installation. The latter completed under the original operation with one vendor submission. Home, browser and screensaver profiles matched after reload. [Previous candidate ledger](https://github.com/Razdva122/clean-your-tv-lg-webos/pull/893) |

The gen2 Root and 720p archives below are references for the earlier
on-TV bridge investigation. The device results in the table cover the
listed FHD starting installations. The new candidate's changed packages
and the Root double-strip regression are tracked in the
[new candidate ledger](https://github.com/Razdva122/clean-your-tv-lg-webos/pull/929).

The exact published Root source is `5efec54c8407a22391e535d2950bea9b57e9aa41`.
The gen2 developer archive from `24599b87e63c2bdb32bad3ba53e90a6a31d75e53`
contains both graphics variants. Its macOS arm64 zip SHA-256 is
`3ff569b278212115327278cff49777173b4291e89dc32ca5769ca33f38ebf7e3`.
The separate single-resolution test tile previously used on C3 has SHA-256
`24ad97ea5d027ea23b945b324d56b6757e3815e1ad63525911b77ce56af3871e`.
Both archives contain engine 2.0.0. The signed public v1.31.0 **gen1**
catalog delivers engine 1.2.19 and has a different product and trust path.
The two gen2 archives contain different Root Home bytes at version 0.25.0.
Each needs its own original package for rollback.

## Historical constraints on delivery through the original TV updaters

The old Root client reads `root-update.json` or `root-update-720p.json` at
the repository's latest release. The original gen2 client reads
`system-bootstrap-v2.json` there. Its verifier checks every edition and
graphics variant before fetching the engine. All four must belong to the
same release as the engine URL. A bridge therefore needs its own release
with genuine legacy products for those four entries. The final Home packages
require wire protocol 3 and must retain their actual requirements.

For gen2 the first operation should update only the engine when the installed
products already match. Acceptance of a second operation requires signed
product selection from the newly activated service, the ordinary product
installer and recovery while the original dispatcher still verifies the
active slot. Repeating Update all with the current service selects the old
bootstrap reader again. A private signed candidate, a local file and a
manually injected offer cannot demonstrate discovery by that reader.

Devices may skip a release. At the time the second product ships, an
untouched gen2 client must still find the bridge at its original latest URL.
A publication that replaces that entry with wire 3 strands those clients.
The second stage needs separate signed product feeds. Its active engine
must have a confirmed, authenticated way to select them on subsequent
checks and retries. It must keep the original catalog, cache and operation
ownership available to recovery.

The owner explicitly excluded launching or installing a migration client
from Homebrew Channel. This applies even on TVs on which that channel is
already installed. A migration starting in the old Root Updater therefore
needs an update capability in that installed client. Its authenticated
package destination is Root Home. Updating Home does not replace the code
of the separate updater or change its companion inventory.

## Profile and rollback acceptance

Capture an original reference on each predecessor. Use a distinctive order
that includes a moved card, a hidden card, the Ribbon theme, the selected
wallpaper and its display options, language and screensaver settings. Record
the old recovery owner, current version, package and companion receipts, Home
enable/Stop intent and prior rollback availability. Keep inventories,
credentials, media and raw settings private. Compare settings after update
and after recovery of an interrupted operation. For an edition with a
selected rollback case, compare them again after rollback. Hash actual profile data locally when comparing
captured values. A valid settings export alone does not prove the restored UI.

The standalone Root capture contains app inventory, configured dock and hidden
apps, legacy order and language. It cannot reconstruct the current browser
layout, selected theme or wallpaper by itself. The gen2 capture includes
selected browser settings and IndexedDB data. Screensaver service settings
need their own comparison. An install that retains browser storage and one
that restores it from a snapshot test different guarantees.

In Chrome the first restore by the published Root code cleared the selected
theme, column override and wallpaper quality/dimming even with the original
browser storage intact. Black Hole and the layout survived in that intact
storage. With empty storage the standalone snapshot could restore neither.
The gen2 round trip restored the tested browser settings and selected
IndexedDB records into an empty origin. Removing the fixture's separate
Root screensaver settings file restored service defaults under both profiles.

## Original C3 case selection (2026-11-29)

Run each row separately from the standalone Root baseline and from the gen2
baseline. Retain the edition in the gen2 result. The four-variant package
check covers HD on the host; C3 device evidence applies to FHD. The project
C3 previously reported firmware 43.21.71 and webOS SDK 11.2.0.

| Case | Observable result | Entry dependency |
| --- | --- | --- |
| M1 Original client and recovery | Exact starting updater and Home, original package cache/receipts, restorable settings and a known idle owner. Record whether any additional installer was already present. | Select the matching predecessor and a reachable, signed migration before replacing the current test installation. |
| M2 On-TV discovery and update | From the original UI, discover the offer and finish each installation. Record the actual package versions, both Home and popup readbacks and terminal results. | Standalone adoption or a signed gen2 bridge and second-stage product route. |
| M3 Profile and Home | Compare the selected settings with M1. Startup shows the original wallpaper and Ribbon. Physical Home overlays the YouTube catalog and Back returns to the same selected item. | Successful M2. |
| M4 Rollback | Use the TV recovery UI. Verify previous package hashes, expected companion presence or absence, previous effective Home controls, saved settings and terminal recovery status. Record the actual updater and engine versions after product rollback. If a full migration rollback is required, verify the original updater generation as well. | M2 and a verified original rollback baseline retained through M3. |
| M5 Interrupted migration | Resume the original operation or roll it back. Verify ownership, original target, profile and absence of duplicate install submissions at the interrupted boundary. | Recoverable signed test inputs and a selected interruption point. |

Existing C3 observations of Home over YouTube cover rendering and input for
the earlier development packages. They do not exercise M1–M5. Until the
original clients can discover their signed migration, the live cases remain
blocked. No device or release acceptance is recorded here.

## Development observations, 2026-11-29

* A read-only C3 check found No-root Home and popup 1.23.4, Helper 0.11.2,
  System Updater 1.2.11, Homebrew Channel 0.8.0 and no standalone Root
  Updater. The completed No-root provisioning record identifies generation 2,
  engine 2.0.0 and a local v0.0.0 baseline. There is an original terminal
  receipt, no activated engine slot and no System product or engine
  transaction. This TV has the old engine and **already has the new popup**.
  The coordinator independently verified the two cached Home/Helper hashes
  and ran the installed feed reader, which returned `feed-unavailable`. The
  cached Home contains Ribbon routing code but no embedded popup recipe.
  Its separately installed popup has no established binding to this rollback
  set. The C3 product reader also differs from the archived gen2 reader for
  Root protocol 3. The archive and this live baseline are distinct.
* The public GitHub latest release was v1.31.0. Its asset list included the
  standalone Root feed and omitted `system-bootstrap-v2.json`.
* On the host, all four edition/resolution combinations from the archived gen2
  desktop bundle retained their exact product bytes, wire 2 requirements and
  component versions. For a local unsigned rehearsal catalog, the original
  validators admitted these products. The predecessor selected an engine-only
  update from 2.0.0 to the Ribbon branch's 2.0.1 for each matching installed
  baseline. Each individual wire 3 substitution was rejected. The tested
  engine archive SHA-256 was
  `61b863e669229ebfd5a21289a07dfdf5b477e5e4bb5c7b488350889446500722`.
* With disposable RSA signatures, the original gen2 slot implementation
  staged that same engine, cancelled the trial back to the exact 2.0.0 slot
  and then confirmed a separate trial of 2.0.1. The original six product
  hashes remained identical. A mismatched signature, changed archive and
  wrong operation ID were rejected. After completed product handoff, the old
  client provides no general engine downgrade. Product rollback alone cannot
  substantiate full migration rollback.
* Use [the host preflight](../../scripts/check-gen2-migration.py) for two
  candidate release directories. Supply each signed directory, its intended
  release tag, an independently recorded bootstrap-envelope SHA-256 and the
  matching installer bundle. The preflight reads the actual signed
  manifests and package bytes. It has no TV or publication operations.

```sh
python3 scripts/check-gen2-migration.py --from-engine 2.0.0 \
  --bridge "$BRIDGE_DIR" "$BRIDGE_TAG" "$BRIDGE_CATALOG_SHA256" "$BRIDGE_BUNDLE" \
  --target "$TARGET_DIR" "$TARGET_TAG" "$TARGET_CATALOG_SHA256" "$TARGET_BUNDLE"
```

## Prepared second stage for gen2

The offline build uses the archived gen2 installer as the source for A and a
single-tile Ribbon installer payload for B. The same engine 2.0.1 is in both
sets. These are development inputs. The two example tag numbers are reserved
for the local rehearsal and no Git tags or releases were created.

| Stage | Root Home | No-root Home | Helper | Home companion protocol |
| --- | --- | --- | --- | --- |
| A, v9000.0.1 | 0.25.0 | 1.22.0 | 0.11.0 | 2 |
| B, v9000.0.2 | 0.27.0 | 1.23.1 | 0.11.8 | 3, supervisor 1.2.12 or later |

Build both graphics variants with [the preparation script](../../scripts/prepare-gen2-migration.py).
It checks the predecessor archive digest, its component inventory, the supplied engine
bundle and the actual companion recipes. The generated `PROVENANCE.json`
records the source and file digests. For these inputs its SHA-256 is
`c5a9578f53bba053c4299ffdff4d49dd134a3348196560882ad1c283ccf3e5e2`.

```sh
python3 scripts/prepare-gen2-migration.py --predecessor-zip "$GEN2_PREDECESSOR_ZIP" \
  --target-payload "$SINGLE_TILE_RIBBON_PAYLOAD" --output "$NEW_OUTPUT_DIR" \
  --bridge-tag v9000.0.1 --target-tag v9000.0.2
```

The latest release needs the original **signed A envelope** at
`system-bootstrap-v2.json` for TVs that skip releases. Its four
`system-update-v2-*.json` files are the independently signed **B product
feeds**. All URLs inside the envelopes retain the corresponding immutable
release tag. The preparation script writes unsigned inputs with explicit
suffixes. The host fixture used disposable keys for both signing roles.
Release admission would require pinned build inputs, the project's bootstrap
and product signatures, and verification of the complete release sets and
their five-file latest layout. The current private System QA workflow signs
the bootstrap catalog; it does not publish the latest layout or provide the
four independent B product signatures.

The local Stage B archive contains nine original inputs and a digest manifest.
Its size is 132654835 bytes, SHA-256
`576de71e2713d6c1eb67631c9f5fa5e68b4ec406bd2f6b533d3cbac89b2943b8`.
Its URLs are bound to the rehearsal tag. A real release needs inputs rebuilt
for the selected tag before signing.

The [product rehearsal](../../scripts/rehearse-gen2-product.py) uses
the signed fixture feeds and actual bytes from both stages. For each of the
four variants, compare installed package and companion data after update
and after product rollback. The disk-backed product manager validates the
saved profile. For No-root the test also exercises the Helper screensaver
preference and Stop state through package replacement. The host simulates
firmware installer events, foreground routing and Home health. In this
run all four product rollbacks restored the original product data and the
confirmed engine remained at 2.0.1. The independent browser regression
covers restoring actual browser storage. C3 still needs visual confirmation
of the selected wallpaper, layout and screensaver settings.

### Historical evidence for withdrawing gen2 M4

The [interruption regression](../../tests/system_updates/test_gen2_rollback_boundary.py)
exercises the original gen2 startup guard. During the original unfinished
engine update, the guard admits a supervisor package/registration mismatch
under the matching engine lease. After A has completed and B has restored
the old products, that engine lease is terminal. Restoring the original
supervisor IPK and publishing its generation are separate durable writes.
A power cut between them leaves the installed package and published receipt
in disagreement. Reversing their order produces the same admission failure.
The prior package, slot and terminal product receipt alone cannot restart the
original engine operation. These observations explain the one-way support
decision. They describe a downgrade after successful migration.

The signed, confirmed A service currently sends its next normal check back to
the provisioned bootstrap. A host rehearsal of B's signed product feed is a
separate result from discovering it through that TV UI.

On 2026-11-30 the original gen2 dispatcher was exercised offline with a
confirmed 2.0.1 slot, completed A operation and independently signed fixture
feeds. In all four variants its ordinary check returned A as current. The
direct product reader verified B, but the original install request for B
returned `Signed update offer changed` before reserving a transaction. The
original slot and lease remained intact. Signing the same five files with
release keys would still leave this offer-selection problem.

A [positive control](../../tests/system_updates/test_gen2_public_reservation.py)
ran the ordinary check and install request on a separately provisioned
protocol-3-capable bootstrap with B at its catalog endpoint. It reserved B
with the selected signed proof, captured profile digest and matching operation
lease. A changed offer or a competing owner prevented reservation. Transport,
the installed baseline observation and the worker launch were simulated.
This identifies the point that a supported on-TV bootstrap upgrade must
reach. The existing Installer only provisions a fresh installation.

### Current gen2 C3 acceptance (2026-11-30)

The release coordinator owns the device. The selected starting installation
is pre-popup **No-root gen2 FHD**, with the exact original Home/Helper cache,
original installation receipts, idle operation owner, and recorded settings.
The owner and release coordinator retained the original case identifiers.

The candidate desktop entry is **Maintenance action → Migrate test gen2 to
Home with Ribbon**. The equivalent console command is
`cytv migrate-gen2 --edition no-root --connection root-ssh`. Choose the
original saved TV connection and keep the same desktop build and data
directory if the computer disconnects. Confirm after the installer has read
back the settings backup. A successful operation replaces Home, Helper and
the updater, installs Ribbon and restores the profile. A second invocation
after completion checks the installation and keeps subsequent owner edits.

Source admission covers the pre-Ribbon No-root single-tile archive at
`24599b87` in FHD and HD, Home 1.22.0, Helper 0.11.0, tile 1.29.1,
Screensaver 0.0.7 and System Updater 1.2.11 with engine 2.0.0. It requires
the saved root SSH identity, existing TV pairing, original verified installation
and an existing application inspector for the canonical Home. Checking
identity, package contents and settings precedes removal. A separately
installed popup on Home 1.23.4 is outside this verified source set.

Offline verification on 2026-11-30 exercised two interruptions using the
ordinary desktop installation code. When the simulated vendor connection
closed during Ribbon installation, the package observer resumed the original
request and recorded one submission. After a partial System Updater upload,
the original setup ID and staging directory were reused. A different owner
or target, a changed private backup or an unknown submission without a
matching receipt prevented continuation. The Chromium rehearsal reopened
Home in a fresh document for each graphics variant and compared layout,
hidden cards, language, downloaded theme, personal image bytes, wallpaper
options and screensaver configuration. TV services in that rehearsal were
simulated. The source Home package and target profile codecs were taken from
the archived products. See the [device and interruption tests](../../tests/cytv/test_gen2_pc_device.py)
and the [profile rehearsal](../../tests/cytv/test_gen2_profile.py).

During C3 source preparation on Home 1.23.4, desktop build `4df23dd4`
could reach the running inspector. Its HTTP/1.0 catalog request closed
without a response. HTTP/1.1 returned 200 both locally on the TV and over
the saved SSH connection. The transport regression reproduces this close
and checks discovery and the subsequent WebSocket operation using HTTP/1.1.
This observation preceded removal and migration of the selected source.

The ordinary No-root removal on the development C3 first refused the different
installer tile. With matching tile bytes it then required the shared cleaner
for the installed System Updater. The shared cleaner reached verified-clean
and preserved the light entry. These observations concern preparation of the
test TV. For M2 the desktop binds the shared cleaner to the original terminal
System bootstrap lease. It checks the entire archived 1.29.1 tile tree under
the device locks before submitting its removal. The TV records the original
package-manager terminal, and the desktop checks catalog and file absence.
An interrupted desktop reads that record before advancing. An unknown vendor
result leaves the migration pending. A lost desktop intent before the TV creates
its claim can make one submission under the same lock. The offline fixture exercises the
original and target IPKs, changed files, extra files, indirect paths, a lost
stream and a different lease.

On the prepared C3 the device adapter verified FHD Home 1.22.0, Helper
0.11.0, System 1.2.11, engine 2.0.0, tile 1.29.1, Screensaver 0.0.7 and
absence of Ribbon. It also verified the original cache, installed trees and
terminal bootstrap owner. The archived Home could read saved screensaver
preferences while its popup was unavailable. The host now accepts that
response and requires the configuration reply to match every saved setting,
followed by a fresh Home capture after reload. The archived Chromium rehearsal
covers both resolutions, a denied write and a changed acknowledged value.

The archived installer cannot read a final cleanup receipt that includes the two
Ribbon package IDs. For project QA, `scripts/setup-gen2-qa-baseline.py` loads
the original installer and its verified 638-file payload. Its temporary cleanup
adapter uses the checked `cleanup_tail.js` from `3286ef3a` and the original
lifecycle gate. The host checks both hashes. This prepares the M1 fixture and
does not qualify the generic archived client for this cleanup history.

The macOS arm64 desktop build from `cecd18dd` completed the confirmed
migration on the project LG C3. The ZIP SHA-256 was
`39d074728a4acc3283b3a336181f7e331b19e45ef68504ac4c9b38fd16e580a9`.
The coordinator verified installed files, both child terminals and System
ownership. The installed Home and Ribbon were 1.23.1, Helper 0.11.8 and
System Updater 1.2.12 with engine 2.0.1. Comparison of the complete Home,
browser and screensaver profile after reopening Home matched the M1 capture.

| Case | Current decision |
| --- | --- |
| M1 | Verify the original gen2 installation, exact cached Home and Helper, presence and provenance of any popup, idle operation ownership and captured profile. Passed on the project C3. The prepared archive had no popup. After Home reload, the desktop captured and verified the control profile with a changed order, a hidden card, Russian, Liquid Glass, image quality, dimming at 0.37, a screensaver timeout and clock overlay. The private snapshot stayed with the coordinator. |
| M2 | Passed on C3 with the identified desktop bundle. The CLI exited successfully and the original migration journal reached complete. |
| M3 | Profile comparison passed, including the saved order, hidden card, language, wallpaper options and screensaver. Network Home routed from Media Player through LG Home to CYTV Home. The separate physical Home case failed. With Ribbon selected, the owner saw its wallpaper from the YouTube catalog. The existing Home document received a Home request. Helper knew YouTube was in the foreground and returned an eligible context with the matching generation. The full Home CARD took foreground 5.9 seconds after the key event. A subsequent network Back left that CARD in front for the 12-second observation. Return to the original YouTube card failed on this build. |
| M4 | Withdrawn by the owner for completed gen2 migrations. Retain the historical downgrade results above. |
| M5 | Both interruptions passed on `cecd18dd`. After interruption at prepared the desktop resumed the original operation and target. The first vendor-install rehearsal missed the active request and sent no interruption. On the next run the coordinator observed the matching Home IPK request on the TV before interrupting the Mac client. LG's terminal receipt followed the interruption. Resumption reused the same child operation, target and profile. The observer counted one matching vendor install call. Both child receipts were terminal, the installed files matched and the restored profile matched after reload. |

The coordinator schedules M1–M3 and M5 against an identified desktop build
after offline interruption checks. M4 is the single withdrawn case. Earlier
C3 Ribbon overlay tests exercised a different installation path. Of the five selected cases, M1, M2 and M5 passed on the archived FHD installation, M3 failed its routing check, and the owner withdrew M4. No independent case remains untested on this build. Checking **Update
all** from the migrated Home requires the next compatible signed offer.

### Focused C3 routing retest

The macOS arm64 desktop build at `b512861296ad` contains the change from
`ef2b00dd`. When Chromium delivered the request through the initial
`webOSLaunch` event, the previous popup closed before asking Helper for a
session. The updated packaged renderer kept the popup hidden until it verified
the session and display permit. Both HD and FHD passed this browser rehearsal
with simulated platform replies. LG documents delivery of the launch event
after DOM loading. [webOS events](https://webostv.developer.lge.com/develop/references/webos-event)

The desktop ZIP SHA-256 is
`da6865b36365235de7632ca635a0f5215b70422180d56a37c5c55b96aaf3d92d`.
The console executable SHA-256 is
`0f361ec0c12cb8277848d8ef1c4d31d0f339e9d9df0e24f315dd34282eab4d80`.
Both passed the embedded payload and runtime checks. All 642 payload entries
in the ZIP matched their manifest. Compared with `cecd18dd`, the only changed
file inside each No-root Home and popup IPK is `ribbon-popup.js`. The Helper
also contains the candidate's relay readiness change. System Updater, tile
and screensaver packages matched the previous build byte for byte.

The ordinary desktop migration from the verified Home 1.22.0 source completed
on C3. The installed files and restored order, hidden cards, language, theme,
wallpaper and screensaver matched. After changing a fresh visible Home from
Liquid Glass to Ribbon, the observer saw no popup launch within ten seconds.
The network remote Home from YouTube reached LG Home after 291 ms. Helper was
ready and enabled and recorded the foreground change without a physical Home
event. The coordinator left Back untouched because no popup was visible.
In an isolated preload from the visible Home, Helper returned a live session
and marked the foreground ineligible for display. SAM accepted the background
launch. WAM showed a new hidden popup without focus. About 1.6 seconds after
the launch request SAM received a close for that app. The observer did not
identify the close caller or a reply to the popup's session query. This
preload had no display token and did not exercise Home over YouTube.
Physical Home and Back both failed the routing case on this build. Starting
in the YouTube catalog, the Magic Remote Home event reached Helper and Helper
requested Home 24 ms later. The full CYTV Home CARD became foreground after
6.215 s. The owner saw Ribbon cover the screen. A short physical Back left
that CARD visible and focused; YouTube did not return.

The Home document was already resident and accepted the physical Home hint.
WAM observed one popup document start in preload mode with a session argument.
At document age 2481 ms its session lookup returned failure (code -1). The
popup entered its close path. A display relaunch with session, display and
layout arguments arrived 93 ms after the failure, immediately before the
inspector disconnected. This trace establishes the order of events. The
error text was captured in a separate hidden preload with the same installed
packages. LS2 returned `Denied method call "ribbonSession" for category "/"`
before the popup received a session. The Home's own context request and the
SAM preload both succeeded. The failing Home IPK declared no exported JS
service commands. LG lists a public command flag in its manifest reference;
LG support also identifies a same-package restriction on webOS TV. A
manifest-only host test cannot establish access from the separate popup
package on C3. [Manifest reference](https://webostv.developer.lge.com/develop/references/services-json)
and [LG support response](https://forum.webostv.developer.lge.com/t/service-method-call-denied-denied-method-call-for-category/27944).

On C3 firmware 43.21.71, two disposable web apps tested that package boundary
through real WAM callers. The app that owned the service could call both its
private and public ping. The other app received LS2 error -1 for both calls.
The coordinator removed both probe packages, verified their absence and checked
the original Home service manifest and popup script against their pre-test
hashes. Declaring the three Ribbon methods public therefore cannot fix this
build. The packaged Home and popup used in the physical test remain unchanged.

The ordinary LG packager rejects a second application manifest in one package.
LG also describes multi-window web apps as unsupported on TV. The isolated
single-window experiment instead draws either an opaque wallpaper or a
transparent lower strip within one popup and calls only its own packaged
service. A successful display in that experiment still requires separate
product tests of Home input, Stop and watchdog, wallpaper playback and other
themes. [LG packager](https://github.com/webos-tools/cli/blob/main/lib/package.js#L1622-L1627)
and [LG multi-window response](https://forum.webostv.developer.lge.com/t/how-can-i-get-http-url-from-the-clipboard/5243/3).

**Isolated compositor results, 2026-11-30.** The coordinator verified the
two probe packages from `aada4996` and ran them separately on the same C3.
With the 1920×1080 build, the cold Ribbon window had focus over YouTube. The
upper control area of the captured frame matched YouTube pixel for pixel.
Network Back hid the window and left YouTube visible. The repeat launch reused
the document. An explicit full launch and a cold launch with empty parameters
both showed the packaged wallpaper. Switching from full to Ribbon kept the
same document. The final frame after Back in those two cases matched the
original frame.

In the 1280×720 build, the window changed modes and returned focus to YouTube
after Back in all four cases. Its opaque wallpaper occupied the top-left
1280×720 area of the 1920×1080 compositor at device pixel ratio 1. The
comparison against the corresponding region of the wallpaper matched 100%.
The expected bottom strip of the 1080p frame remained unchanged. The installer
selects FHD for this C3. Acceptance on a native 720p TV remains open. Both
probe packages were removed, their absence was verified and the original
foreground and production package hashes were checked. These tests used
ordinary app launch and network Back. M3 for physical Home in the migrated
product remains failed.

### No-root single-window acceptance, 2026-12-01

The owner selected one canonical window for every No-root theme. The release
coordinator retains the project C3 and the existing b512 profile. The FHD
candidate uses the original Home browser origin. The old companion ID contains
a close-only page for wire-3 install and rollback compatibility. Root remains
a separate acceptance case.

| Case | Selected check |
| --- | --- |
| SW-01 | Launch Classic and Liquid Glass from their saved settings. Confirm each occupies the full screen and its cards respond to navigation. |
| SW-02 | Open Settings, navigate, save a preference, dismiss Settings with Back and retain it across a fresh document. |
| SW-03 | Start Ribbon with its wallpaper, play the selected video wallpaper and establish actual decoded frames. Release the video when showing the strip over an application. |
| SW-04 | In the YouTube catalog display Ribbon in the same Home document. Exercise editing and Back, compare the pre-launch and post-Back selection and image. Record the input source and any fixture used to identify the underlay. |
| SW-05 | Exercise a stale or invalid physical request, dismissal during an outstanding context lookup, and a late response from an earlier launch. Verify none reopens the dismissed window. |
| SW-06 | From the installed b512 pair check update, repeat check and rollback with the predecessor's manager and actual HD/FHD package bytes. Record signer, transport, device or host and profile evidence separately. |
| M3 physical | From YouTube on the installed canonical candidate, press Magic Remote Home and Back. Confirm the strip, its stable underlay and the same selected card after Back. |

The approved isolated C3 run uses a separate QA origin and its own private
fixture. Its display, wallpaper decoder and input observations apply to those
paths. Only the canonical installation can complete the physical M3 case. The
paired network remote is available. The coordinator found no controllable
hardware remote on this stand.

The FHD Home IPK used for the second probe has SHA-256
`df822c28dc7f4e182125bd3c6e2df3b1cdb0e6fc18c0074e25d9aca4d131ef29`.
The isolated app built from it has SHA-256
`99bffaa3a6b75f7d117b4fff31cb652103b2c0fea48266478b53a95a26773b32`.
The UHD panel fixture from the same Home has SHA-256
`f4f48fe313f16899f610691a2e1e6d155fd2f1ed51453754ed7ddc55fbdc29ed`.
Its only application-file difference from the second probe is the reported
display capability. Both run the FHD renderer.

The local macOS arm64 desktop from `b9441529` has SHA-256
`c41c8156c05dcfe574ef67f492be9346cf368f8964fa15bde88fd2ddbc91f3ec`.
The companion CLI has SHA-256
`2f73ca75beb70ef6fcdcc73caa8f68dbeb961ff3bf1c4e95213f3161156042a5`.
Both passed the runtime and payload checks. Extraction verified all 642
manifest entries, the HD and FHD Home IPKs, their close-only companions and
the unchanged Helper 0.11.8. The desktop has a local ad hoc signature.

| Case | Observations on the single-window build |
| --- | --- |
| SW-01 | Both themes rendered their dock grid and received focus in the first C3 session. Network Back closed each window. In two later cold-start controls, Surface Manager found the system screensaver above the QA popup and YouTube. Once the screensaver left, the same QA window gained focus. With a verified clear YouTube surface, a cold Classic launch covered the frame and took focus after 1.168 seconds. The FHD compositor showed an opaque 1920×1080 Home above YouTube. The C3 run for Liquid Glass established focus, layout and Back. Its full-viewport opacity was checked separately in Chromium. |
| SW-02 | On the C3, settings opened and Back returned to the overlay. A fresh document retained the QA theme, order and wallpaper. |
| SW-03 | On the C3 with the UHD fixture, the selected Black Hole wallpaper played at 3840×2160 in the 1920×1080 Home viewport. Playback advanced from 0.233 to 0.533 seconds and the reported frame count rose from 111 to 147. The video element disappeared after hiding Home and was absent in the overlay. The first fixture advertised an HD panel and showed the poster. |
| SW-04 | The focused Ribbon appeared above YouTube after about 0.577 seconds from the QA launch with synthetic Home context. The upper capture region matched the pre-launch YouTube frame at 100%. The editor kept the user in the window and Back cancelled a move. One network Back from the strip left only YouTube. The entire post-Back comparison matched the original frame, including its selected card. |
| SW-05 | Seven host lifecycle tests cover request validation, stale replies, an early hide, a pending lookup during blur and an expired busy retry. Packaged HD and FHD Chromium runs also exercised the changed dismissal paths. |
| SW-06 | The archived b512 product manager accepted the paired Home and close-only companion, reported current on a repeat check and rolled back from cache in both graphics layouts on the host. This used a disposable signer and simulated platform install events. C3 still has b512 and no signed delivery for this candidate. |
| M3 physical | Open for the canonical single-window build. The separate QA app has a synthetic Home context and its own browser origin. |

The coordinator removed the QA app, verified the b512 production hashes and
restored the initial foreground. Of the seven selected cases, SW-02, SW-03 and
SW-04 passed on the isolated C3, SW-01 combines C3 and browser evidence, and
SW-05 and SW-06 passed on the host. Physical M3 is blocked on delivery of
the canonical candidate and physical input. The public channel has no signed
offer for this change and this stand has no controllable Magic Remote.
There is no outstanding independent case in the agreed isolated test.
The host rollback restores the previous product through the existing b512
manager. The migration back to the original gen2 engine remains outside the
accepted rollback scope.

**Canonical installation and Magic Remote, 2026-12-01.** On the project C3
(firmware 43.21.71), the pinned macOS arm64 installer performed a clean FHD
installation of No-root Home 1.23.5. The previous installation's Home profile,
browser settings and screensaver matched the private backup before removal.
The first restore did not pass readback: a hidden card was visible and the
screensaver timer was 60 seconds. After restoring preferences through Home
and reloading the document, all three sections matched, including card
order, hiding, selected Ribbon, wallpaper and the 180-second timer. The
installed packages and System Updater completion were independently verified.

For M3, the coordinator closed the full Home window left open during setup
and confirmed the YouTube catalog was the only visible window. Physical Home
on the Magic Remote opened the canonical Ribbon popup above the catalog on
a cold launch. The top of the frame matched YouTube. One physical Back hid
the same Home document, leaving only YouTube. The entire RGB frame matched
the starting frame byte for byte, and the owner confirmed the same selected
card. M3 passed on this installation. The setup exercised a clean desktop
install with profile restoration; in-place delivery from the previous b512
installation remains a separate case.

**Cold Ribbon latency, 2026-12-01.** For the physical Home above, the TV
registered navigation at Home-down +36 ms, SAM acceptance at +41 ms and
DOMContentLoaded at +1,118 ms. The Home requested its presentation context
at +4,422 ms and received a reply at +4,458 ms. WAM recorded first paint at
+4,632 ms. The compositor separately established that the visible popup
contained cards. First paint alone cannot timestamp the first card frame.

The coordinator then traced the same installed bytes on C3 with an ordinary
cold SAM launch above YouTube, with no pending product restoration. These
times are relative to navigation in that new document. The tracepoints
continued execution without pausing. The two launches have different inputs.

| Phase | Begin (ms) | End (ms) |
| --- | ---: | ---: |
| System language lookup | 619 | 662 |
| Profile bootstrap waits for i18n | 941 | 942 |
| System restoreProfile | 943 | 2,495 |
| Load app.js | 2,524 | 2,547 |
| Construct tiles | 2,560 | 2,620 |
| Personal wallpaper startup through stored record read | 2,666 | 3,213 |
| Theme startup | 2,668 | 3,695 |
| Appearance ready / renderer ready | 3,706 | 3,723 |
| Native activation / WAM first paint | 3,739 | 4,013 |

DOMContentLoaded occurred at +958 ms. Wallpaper and theme work overlapped.
The target for the follow-up is at most 800 ms from physical Home-down to
visible Ribbon cards on a cold document, followed by physical Back to the
same YouTube selection. A resident repeat and the first Home after a normal
background preload are separate measurements.

**Candidate for the latency check.** Revision `9422384e` builds No-root Home
1.23.6 and Helper 0.11.9 for the existing System Updater 1.2.12. On a
single-tile Root SSH installation, the Home starts its ordinary profile
restore request while loading the page. The renderer still waits for the
authoritative result. If automatic Helper startup preserves an external app,
the ready Helper rechecks the foreground and asks SAM to preload the opt-in
canonical Home once. A physical Home still obtains a fresh presentation
context. Stop, watchdog and a visit to LG Home retire the preparation.

The FHD and HD packages passed the Chromium checks for Classic, Liquid Glass,
settings, Ribbon editing and Back, wallpaper video playback and release,
profile restoration and interrupted theme recovery. A regression reproduced
Back being lost while a previous theme recovered. On the final packages Back
cancelled that pending presentation in both layouts. The host checks exercise
simulated platform input. The first Home after automatic preparation on C3
and a separate physical Home from an unloaded document require device timing.

On C3 the macOS arm64 installer delivered the verified FHD packages. After
reapplying screensaver preferences, all three profile sections matched the
backup. A normal reboot reached LG Home and automatically opened full CYTV.
Opening YouTube from its tile left that Home document ready in the background.
This sequence exercised ordinary startup, which chose full Home. The separate
automatic preload for a preserved external foreground was still unverified.

With the Home document unloaded before each ordinary SAM launch, WAM first
paint took 3.969 s on 1.23.5 and 3.601 s on 1.23.6 in the coordinator's
comparison. These are single runs. The physical observation window on 1.23.6
expired without a key press, so neither the 800 ms target nor physical Back
on the new build has a result from that window.

Separately, network Home from YouTube opened LG Home and then full CYTV
above LG Home. During an ordinary boot the earliest paired network attempt
to launch YouTube disconnected during the handshake. The Helper therefore
observed LG Home again. The coordinator restored YouTube from its CYTV tile
and confirmed the hidden Home was ready for the next physical measurement.

**Simulated short Home and Back on the installed C3.** The coordinator
exercised the installed Helper's input path on the same FHD build. Helper
recorded Home and the document received Back. Both the resident and unloaded
cases showed Ribbon above YouTube, and after Back the entire RGB frame
matched the initial catalog frame, including the selected card.

| Initial Home state | Window or WAM measurement | Compositor card-frame interval after simulated Home |
| --- | --- | --- |
| Resident after opening YouTube via its tile | Popup surface observed at 107–195 ms on the repeat | 0.907–1.519 s initially, 1.016–1.588 s on the repeat |
| Document unloaded | WAM first paint at 4.316 s | 4.091–4.804 s |

Neither run demonstrated visible cards within 800 ms. The surface appearing
early did not establish when the cards appeared. The intervals reflect frame
sampling on the TV. The simulation left the radio path of the Magic Remote
and automatic preload over preserved external content outside this measurement.

On the installed 1.23.6, both Classic and Liquid Glass filled the 1920×1080
surface and moved focus. The theme selected in Settings persisted across
Back and a new document. Black Hole played at 3840×2160, advanced 49 frames
and released the video decoder on returning to YouTube. The final Home,
browser and screensaver readbacks matched the private backup.

A final resident check observed the surface at 82–174 ms and verified
cards at 1.109–1.714 s. Back restored the original RGB frame. On December 1
the owner retained 800 ms as an optimization target and accepted proceeding
with integration at the measured latency.

After integrating release/next at `7e30accc`, the canonical window code,
Helper, System Updater and Ribbon companions matched the C3 build. The Home
packages changed, including renewal diagnostics, theme quota messages and
fonts. The two compiled theme stores retain the same profile record format.
Both integrated graphics packages passed the Chromium UI checks and a
desktop profile round trip from the archived 1.22.0 Home in separate browser
origins. An altered theme store was rejected. Device timings above apply
to the measured build.
