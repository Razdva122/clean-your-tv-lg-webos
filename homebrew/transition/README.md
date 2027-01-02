# Private clean Homebrew installation

These No-root packages have independent app IDs. They start empty, require
fresh LG pairing and do not import a profile, pairing data or Home settings.
The fresh Desktop build uses these same packages. Earlier managed Desktop
installations keep their own identities. Do not remove them to install this
catalog. See [shared No-root System Updates](../../docs/development/PACKAGE-IDENTITY-MIGRATION.md#shared-no-root-system-updates)
for Root SSH provisioning and private verification.

Use an unused output directory and a private staging URL. The example is
for local package checks only. The reserved address cannot serve a TV.

```sh
.venv-cytv/bin/python -m homebrew.transition.build --output build/clean --base-url https://example.invalid/clean
PYTHONPATH=. .venv-cytv/bin/python homebrew/tests/transition.py build/clean
```

On a clean test TV install click.cytv.setup, then click.cytv.home,
click.cytv.overlay and click.cytv.helper. Setup checks for conflicting products and Helper refuses
to start alongside the previous standalone Helper. For an existing installation,
see the [migration prerequisites](../SPLIT-OTA.md) before changing packages.
A clean install does not preserve a previous profile.
A new ID does not uninstall another app.

The old cross-app prototype failed on the C3 with access denied on
transitionRead. The clean packages have no broker, transfer actions or
cross-app profile calls. Existing published artifacts stay unchanged.

## Standalone pairing on earlier firmware

For [#1302](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/1302),
the clean Helper first probes Keymanager3. Only a specific LS2 missing-service
reply on initial key generation selects file storage. DB8 must still work.
Timeouts, access denials and failed decryption must stop pairing. The native
window still requires a focused action and LG approval.

The app writes an unencrypted credential to `state/standalone-pair.json`
with mode 0600. The separate service does not need the key. Its isolation
depends on the TV retaining the app UID, file permissions and jail boundaries.
The packaged test checks storage and simulated replies. For device acceptance
verify a stable identity, private readback after restart and cold boot, Home,
Stop, input and scheduler cleanup and removal. Do not copy the file to reports.
The catalog allows installation from webOS 4.0, the Setup presence query
minimum. This is an eligibility threshold. The oldest offline pairing test
ran the packaged JS on webOS 4.4.3 ARM Node under QEMU with simulated LG
and DB8 responses. End-to-end operation on older TVs remains unverified.

For [#1382](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/1382),
the unified Helper checks both previous Helper IDs before pairing or starting.
An explicit unknown-method reply for `getAppLoadStatus` allows one public
`listApps` query. The reply must include stock Home and the current pair.
An installed desktop Helper still needs a stopped and disabled service.
The previous standalone Helper blocks startup. A denied or inconclusive check
stops startup and requests a notification during manual pairing only.
The OLED55C7P report contains no pairing trace. Public inventory access and
completeness on that firmware still need device confirmation. Run
`node homebrew/tests/legacy-guard.cjs` and the compiled catalog check above.

## Private Root Setup

Build the complete offline installer from the repository root with the
[Homebrew prerequisites](../DEVELOPMENT.md#reproducible-candidate-preparation).
Use a new output directory. This variant binds the installer, recovery caller,
bootstrap paths and removal checks in an isolated source tree. It regenerates
the local rollback baseline with the matching single-tile supervisor. The
desktop and previously published builds retain their original identities.

```sh
.venv-cytv/bin/python -m homebrew.transition.root --output build/clean-root
PYTHONPATH=. .venv-cytv/bin/python homebrew/tests/clean-root.py build/clean-root
```

For clean testing, return Home to LG and complete removal through the current
installer before removing its tile. Verify the old product and standalone
Helper are absent before installing click.cytv.installer. Wait for installation
to finish. On the Home Chooser path, the installer saves the verified Root
selection, opens Home Chooser and closes its own pre-registration process.
Choose Clean Your TV Home and check Recovery on the first new tile launch.
An access denial or a required manual exit fails this check. Do not change
bus permissions. Verify Home routing separately. The local baseline
does not establish OTA compatibility or approve public distribution.

## External Stop

An external Stop can publish a new Stop generation before the controller
reads the command. The standalone Helper disables boot and withdraws its
own startup input before exit. A pause for installation does not select
that operation. Confirm the blocked latch, disabled boot service, absence
of workers and absence of the input before removing the three packages.

The controller creates the boot activity and must cancel it under its own
identity. The separate service persists the disabled flag. Check both
`boot-activity-cancelled` and `boot-start-disabled` replies. For device QA,
use the detailed activity inventory described in
[`clean_removal.activities`](../../root-edition/clean_removal.py) before and
after Stop. Match the app creator, `click.cytv.helper.boot` and the Helper
tick callback before Stop. Verify zero matching activities afterwards.
A disabled service flag alone cannot establish scheduler cleanup.

## Full candidate artifact

Every full candidate must pass the `homebrew-catalogs` job. Download the
artifact of the same name from the selected run and verify `SHA256SUMS`
from its root. `build.json` identifies the release and source commit.
`get/apps.json` lists Root and No-root Setup. `ipk/apps.json` lists Home,
Overlay and Helper. Each directory also contains its manifests and icons. All five
IPKs are under `packages/`. No-root Setup requests the short component feed
at `https://cytv.click/ipk/apps.json`.

The URLs in these manifests target the planned release assets. They will
work only after the corresponding approved files and site catalogs ship.
Artifact creation grants no approval to publish or replace a live feed.
Keep the existing publication review and hash checks in place.
