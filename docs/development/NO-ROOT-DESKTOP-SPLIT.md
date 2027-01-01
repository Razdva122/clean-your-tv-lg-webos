# No-root Desktop migration

The current Desktop installer delivers Home, Overlay and Helper. A normal
install also repairs a missing Overlay when the installed Home and Helper
match the embedded versions, capabilities and file hashes. It never converts
an older pair implicitly. See [supervised OTA](../../homebrew/SPLIT-OTA.md)
for installations managed by System Updater.

## Explicit Developer Mode conversion

Use the original saved SSH profile and pinned TV key. Keep the original
Desktop payload folder containing the public pair manifest and packages.
Disable automatic renewal, stop Helper with three short Home presses, clear
its startup input and return to LG Home. Run the current installer interactively.

```sh
cytv install --host TV_ADDRESS --edition no-root --migrate-no-root-from /path/to/original/unified-no-root
```

Only an older OTA-capable standalone pair with unchanged IDs and matching
installed files is eligible. Both components must advance. The TV must expose
the Home inspector over the saved connection and allow the same non-root
owner to preserve private state. This path requires a local pairing file
with a matching logged canary. Keymanager-only pairing, different file
owners, unverified Stop or startup state, conflicting packages, missing
proof and profiles above the transfer limit block conversion.

Desktop privately retains the original archives and the exported Home and
browser profile during the operation. The pairing key stays on the TV inside
the private observer operation. Desktop installs Overlay first, then Home,
then Helper, verifies the restored profile after reopening Home and leaves
Helper stopped. Keep power connected. No SAM restart is requested.

For interruption use Recovery on the same computer. An uncertain package
submission or profile write is never blindly repeated. Recovery requires
the original observer and its private files. Loss of volatile storage, a
rejected install or divergent state may require manual recovery. There is
no automatic downgrade. Do not remove apps to retry. Live device acceptance,
including restoration after power loss, remains outstanding.
