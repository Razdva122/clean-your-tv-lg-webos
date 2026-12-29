# Private Homebrew ID transition

These fixtures are for migration QA. Keep the public catalog and the accepted
IPKs intact. The regular build does not select either transition build.

From the checkout root, after npm ci, select an unused output path and a private
test origin. The example uses a reserved domain and makes no network publication.

```sh
.venv-cytv/bin/python -m homebrew.transition.build --output build/transition --base-url https://example.invalid/transition
PYTHONPATH=. .venv-cytv/bin/python homebrew/tests/transition.py build/transition
```

Update the standalone Home and Helper in place with the bridge packages. Restart
the TV before installing the target pair. The previous Root Setup must remain
installed for the separate Root entry to work. It delegates fixed navigation
actions including recovery to the original owner. It does not install Root on
a clean device or take ownership of the privileged updater.

The new No-root Setup offers transfer when both pairs are present. The old Home
asks permission and serializes the existing browser profile, including layout,
language, supported themes and personal wallpaper records. The old renewal
service holds ordered chunks in memory for up to three minutes. LS2 callers
are matched by application identity. The new Home reads back the restored
profile before requesting pairing. Pairing keys remain in their original vaults.
The helper reads Home routing, power-on input preference and screensaver
settings from the active controller. It rechecks owner and Stop state before
handoff. No app is automatically uninstalled. No remote endpoint receives
profile data. The destination stores a local transfer marker and its own
profile, controller preferences and pairing state.

Do not deploy without evidence for both controller ownership and routing on a TV.
Exercise declined pairing, expiry, interrupted copying, retained Stop and recovery.
After a failed switch, check LG Home before explicitly resuming either Helper.
Keep the source apps available for recovery.

## Device gate is closed

On the project C3, webOS denied the first cross-app transitionRead request
with error -1 even with public command declarations in the installed service.
The destination had no profile. The source retained its profile and Home
routing. A failed transfer can leave a popup over the previous Home.
Keep both lanes out of public manifests. Do not solve this by granting
system privileges or accepting unauthenticated callers. A replacement must
authenticate both endpoints on stock No-root, then pass the copy, pairing,
controller switch and rollback checks on hardware.
