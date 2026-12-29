# Private clean Homebrew installation

These No-root packages have independent app IDs. They start empty, require
fresh LG pairing and do not import a profile, pairing data or Home settings.
There is no intermediate release. Desktop-managed installations keep their
own identities. Do not remove desktop components to install this catalog.

Use an unused output directory and a private staging URL. The example is
for local package checks only. The reserved address cannot serve a TV.

```sh
.venv-cytv/bin/python -m homebrew.transition.build --output build/clean --base-url https://example.invalid/clean
PYTHONPATH=. .venv-cytv/bin/python homebrew/tests/transition.py build/clean
```

On a clean test TV install click.cytv.setup, click.cytv.home and
click.cytv.helper. Setup checks for conflicting products and Helper refuses
to start alongside the previous standalone Helper. If an earlier standalone
test pair exists, Stop it, verify LG Home, then remove its Helper and Home
through the TV app manager. Remove the old standalone No-root Setup tile.
A new ID does not uninstall another app.

The old cross-app prototype failed on the C3 with access denied on
transitionRead. The clean packages have no broker, transfer actions or
cross-app profile calls. Existing published artifacts stay unchanged.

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
of workers and absence of the input before removing a test pair.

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
`get/apps.json` lists Root and No-root Setup. `ipk/apps.json` lists Home
and Helper. Each directory also contains its manifests and icons. All four
IPKs are under `packages/`. No-root Setup requests the short component feed
at `https://cytv.click/ipk/apps.json`.

The URLs in these manifests target the planned release assets. They will
work only after the corresponding approved files and site catalogs ship.
Artifact creation grants no approval to publish or replace a live feed.
Keep the existing publication review and hash checks in place.
