# No-root Desktop migration

The current Desktop installer delivers Home, Overlay and Helper. A normal
install also repairs a missing Overlay when the installed Home and Helper
match the embedded versions, capabilities and file hashes. It never converts
an older pair implicitly. See [supervised OTA](../../homebrew/SPLIT-OTA.md)
for installations managed by System Updater.

## Guided Developer Mode conversion

Choose **Install** with the saved No-root Developer Mode connection. If this
is the first connection from this computer, complete the usual host key
confirmation and use Install again. No existing pair is replaced during
first contact. Leave Helper stopped and automatic renewal disabled. The
default choice keeps the existing installation. No migration runs through
unattended installation or `--yes`.

For the standalone Homebrew pair distributed in v1.39.0 (Home 1.29.6 FHD,
Helper 0.11.31) choose to download the originals from GitHub or select a
folder containing both unmodified, originally named IPKs. The installer
checks the release SHA-256 pins, then checks the exact installed file sets.
No live catalog or TV-provided URL is trusted. The download sends no TV
identity or profile. Confirm migration separately after verification.
The standard Desktop folder picker also accepts an original unified-no-root
directory for other compatible builds and HD. The pre-protocol Homebrew pair
cannot use this route. Setup or another conflicting package blocks it.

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

## Automatic recovery on a rejected package

New migration operations bind the original Home archive to the same private
observer plan and pre-stage it beside the new packages. Desktop checks the
archive against the canonical package format before use. The original
Helper is the last package replaced. A rejected request must leave its
original slot unchanged. The observer retains the original exclusive lock,
forward replies and separate claims for the two possible reverse requests.

| Explicit terminal rejection | Verified recovery |
| --- | --- |
| Overlay | Verify its absence and both original packages. |
| Home | Keep the original Home and Helper and remove the verified new Overlay. |
| Helper | Require the original Helper, reinstall the original Home in place, then remove the verified Overlay. |

Before each reverse request Desktop checks package identities, immutable
files, state and Stop. It never uninstalls Home or Helper to force a downgrade.
After a Home replacement Desktop restores missing profile data, refuses
conflicting values and verifies the profile after reopening Home. Pairing,
Stop and startup state must match the private snapshot. Helper stays stopped.
A restored installation is reported as a failed upgrade.

For interruption use Recovery on the same computer. A claimed request with
no terminal, a refused downgrade, an unverified profile write, lost observer
storage or conflicting state keeps recovery pending. No new package request
is authorized by a timeout or by losing the SSH connection. A failure after
all three packages were accepted also requires inspection. Do not remove apps
to retry. Live device acceptance, including restoration after power loss,
remains outstanding.
