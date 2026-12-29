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

Root Setup has a separate lifecycle. Its tile owns recovery and the
generation 2 updater checks its exact ID. Keep the approved Root Setup
until the complete replacement and matching updater are verified together.
A shortcut to the old tile is not a standalone Root installer.
