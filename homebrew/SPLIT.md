# No-root CARD, Overlay and Helper

## Unpersonalized packages

Use the [transition build](transition/README.md) to create the catalog used
for release review. The unpersonalized Home and Overlay packages start with
an empty app inventory. Home discovers apps on the TV. No TV pairing, app
inventory or Helper credential belongs in an artifact. Both graphics variants
share the same Helper. The desktop and Homebrew builders share packaging code
and the release reference compares their bytes.

Setup offers Home, Overlay and Helper in that order. Before offering a launch,
it reads installed package metadata through SAM. A mixed set, an old pair or
an unreadable reply blocks the launch. A missing component is offered through
the component catalog. Homebrew Channel installs these packages individually.
Use the [supervised transition](SPLIT-OTA.md) for existing supported pairs.

The shared Home and Helper retain `cytvTwoPackage` for their standalone service
behavior. All three components declare integer `cytvSplitOverlay` and
`cytvTripleOTA` markers set to 1. No component declares `cytvPairOTA`.
The engine accepts the three-component set under schema 2 with supervisor
protocol 4. A compatible bootstrap must already be installed to process it.
No signed offer or hardware acceptance is implied by a local build.

## Private inventory experiment

Use the repository Python environment, npm dependencies and the TV build
prerequisites. The following creates a private Homebrew Channel catalog in a
new directory. Supply a private inventory in installer format containing
at least one visible app. The address must match the private server used
for this test. Building the catalog never starts a server or installs apps.

```sh
python -m homebrew.split_no_root --inventory /path/to/inventory.json \
  --output build/split-no-root --base-url http://HOST:PORT --check
node --test homebrew/tests/split-route.cjs
```

The optional check uses locally installed Chrome and simulated platform
replies. It also checks the compiled Helper stop and pairing modules. Keep
the feed private because the packages contain the supplied app inventory.

To exercise a stale initial inventory, use `preview/reference-apps/inventory.json`
with the command above. The simulated TV reports 40 different installed apps.
On first launch, when no packaged position survives that confirmed inventory,
Home initializes the grid from the TV before sending the layout to Ribbon.
Existing layouts, including empty ones, keep their saved choices. An incomplete
reply cannot authorize removal of the packaged tiles.

Use only a clean QA environment with no active CYTV edition or competing Home
route. Install **1. CYTV Home**, **2. CYTV Overlay**, then **3. CYTV Helper**
from the private catalog. Open Helper to pair. Each package uses ordinary
app privileges. The build reuses the shared Home and Helper identifiers
and omits the standard pair OTA marker. Never mix this catalog with the
two-package feed or update an active Helper in place.

Home owns the theme, editor and wallpaper. The Home renewal service
authorizes only its own application to write the committed Ribbon boolean
to the fixed `split-route-request.json` record through the existing protected
channel. Helper reads that preference for a Home press. Startup, wake and
recovery still target CARD. An absent preference uses CARD. Overlay caches
the layout for use after CARD unloads and receives no service or credentials.
An explicit launch refusal can fall back to CARD while the same press still
owns the relay. A timeout does not replay the key.

Helper keeps the existing startup-input receipt and emergency release.
Before removing the standalone test packages, stop Helper, verify its input
and boot activity are gone, and check LG Home. Remove Helper, Overlay and
Home with the package manager. Preserve any Stop latch during recovery.
Verify theme changes, cached Home after CARD unload, the actual remote,
cold startup, standby, and cleanup separately on a test TV.

Test the physical Home button from Media Player. A network Home event can
take the LG Home fallback, opening CARD with the wallpaper before the strip.
It does not establish that Helper intercepted the physical button.

See the [migration sequence](SPLIT-MIGRATION.md) and [No-root OTA proposal](SPLIT-OTA.md) before planning an upgrade.
