# Clean installation with click.cytv package IDs

Desktop and Android candidate jobs select `--clean-install` for the shared
No-root pair. Android stages the same runtime bindings as Desktop. The
historical installer retains its original ownership checks. Existing signed
feeds and installed data remain separate. Never import an old pairing key.

Run `python scripts/build-cytv.py --desktop --clean-install` in a checkout
without a dist directory. For Android use `--payload-only --clean-install`
before Gradle staging. Both commands verify the two resolutions, the Helper,
four Root packages and separate System Updater generations. The private
catalog reference provides the independent Homebrew comparison. A verified
local build does not establish a signed update or rollback path.

## Original desktop System updates

The compatibility path keeps the original package IDs, controller and browser
origin. It does not import pairing keys or install a second Home. For standard
Root, the desktop verifies the exclusive original package set, original SSH
profile, idle installer and supervisor baseline. The existing supervisor
owns profile capture handoff, signed update, rollback and Home resumption.
A separate bundled original-ID supervisor supports one-time preparation.

Only an explicit interactive confirmation may retire a pristine local removal
request. The installer records it separately from completed removal evidence.
Inherited operations, uploaded cleanup support, changed receipts, mixed
identities, native Home and Beta remain blocked. Never use a diagnostic
summary as authority to change the device.

A full candidate builds the original desktop packages separately. Assembly
stores their verified subset under `build/original-system/` in the Root
archive. Trusted release tools regenerate both catalogs independently.
The original catalog uses separate infrastructure filenames and its own
engine, bootstrap signature and four signed product feeds. New desktop
IDs must never consume the old baseline. Existing same-ID managed No-root
installations need a compatible provisioned System Updater. One-time setup
requires the original Home, Helper and Updater, an exact Root SSH transport
marker and the saved pinned connection. Developer Mode
alone and old standalone Homebrew packages do not gain that authority.

Before shipping, verify the pinned upgrade on the correct original installation,
profile and layout readback, rollback and forward update, lost connection,
Home, Back, emergency release and restart. Keep the original-ID results
separate from clean product acceptance. The archive test accepts
`CYTV_CLEAN_PAYLOAD` and `CYTV_ORIGINAL_PAYLOAD` for offline reconstruction.

## Private clean builds

Use a separate empty output directory per build. Follow the [build prerequisites](../BUILD.md).
The first command builds the desktop CLI, its ordinary SSH installer and a
verified TV payload. Add `--payload-only` to skip PyInstaller. The second builds
Homebrew Root Setup and its components. The third prepares the standalone
No-root setup and components with a non-serving test URL.

```sh
.venv-cytv/bin/python -m homebrew.transition.desktop --output build/current-desktop
.venv-cytv/bin/python -m homebrew.transition.components --with-installer --output build/current-root
.venv-cytv/bin/python -m homebrew.transition.build --output build/current-pair --base-url https://example.invalid/clean
```

The desktop Root installer needs visible Home and the generation 1 supervisor.
It personalizes the selected package after reading the TV inventory. The
Homebrew channel uses hidden generation 2 Home, its own Setup entry and a
generation 2 rollback baseline. Both compile the same sources under the same
IDs. Do not mix the channels' Root packages, tiles, permissions or baselines.
The standalone desktop tile in the component directory is a validation
fixture. The complete Homebrew installer lives in `installer/`.

Use the original installation's matching installer for cleanup, recovery and
rollback before a fresh install. Keep its artifacts and backups until removal
is verified. Existing pending operations must finish with that original build.
No profile or key is imported. The fresh Desktop build excludes Node 0.12
Beta, historical replacement programs as entry points and the old Home-only
updater. Neither the new Root Setup nor the standalone pair installs a
second managed No-root controller. Select No-root directly for a standalone
install. The fresh desktop executable and its payload must stay together.

Check the final component metadata, cross-channel pair bytes, permissions
and offline baseline with the three output directories above.

```sh
PYTHONPATH=. .venv-cytv/bin/python homebrew/tests/current-components.py build/current-root build/current-desktop build/current-pair
PYTHONPATH=. .venv-cytv/bin/python homebrew/tests/transition.py build/current-pair
```

## Build the shared IPKs

Follow the [build prerequisites](../BUILD.md). To prepare just the three IPKs
and manifest under an unused output folder, run this from the checkout root.

```sh
.venv-cytv/bin/python scripts/build-cytv.py --unified-no-root-output build/shared-pair
```

For a mixed development build that retains the historical Root path use `--desktop --unified-no-root`. For payload verification
use `--payload-only --unified-no-root`. The No-root install command in this
build requires an empty slot. Remove the old installation with its matching
installer first and finish any requested restart and verification. Expect to
pair again and recreate settings and layout. There is no in-place update or
automatic conversion. Start Helper on the TV after installing the pair.
Use webOS app management for removal of this standalone pair.
The outer payload retains existing components for recovery. It also declares
`unified_no_root` and hashes all four files under `unified-no-root/`. The
inner `manifest.json` binds both component identities and versions, two Home
resolutions (1920×1080 and 1280×720) and one ARM Helper. The registry lives in
[package_identity.py](../../cytv/package_identity.py). Both channels call the
[same builders](../../homebrew/two_package.py). The shared IPKs contain empty
initial inventories and no pairing records.

On a clean slot, preserve the reviewed application bytes. Use Helper's native
window for owner-approved pairing, including the existing older firmware
[storage selection](../../homebrew/transition/README.md#standalone-pairing-on-earlier-firmware).
Never inject the computer's pairing state into this path. This build flag
alone provides no permission to overwrite an existing installation. Keep
the previous package identities and signed baselines intact for recovery.

## One No-root pair

Use the existing standalone Home and Helper IDs for both managed and standalone
installations. Both channels distribute the **same pair** with
the same update authority and version sequence. Select behavior by an explicit
installation mode. The channel that happens to deliver a newer IPK cannot change
the mode. Never infer the mode from the existence of a key or from an app ID.

| Source | Destination | Conditions |
| --- | --- | --- |
| com.gathin.tvhome + com.local.nativehome | click.cytv.home + click.cytv.helper | Managed. Keep Developer Mode and Root SSH setup distinct. |
| io.github.razdva122.cytvhome + io.github.razdva122.cytvhelper | click.cytv.home + click.cytv.helper | Previous standalone pair. Require fresh LG approval. |
| click.cytv.home + click.cytv.helper | Same IDs | Already occupied. Use signed System Updates for an eligible pair. Reject another source on this TV. |
| io.github.razdva122.cytvdesktopsetup | click.cytv.setup | Standalone setup only. |
| io.github.razdva122.cytvinstaller | click.cytv.installer | Keep setup and recovery caller bound to the reviewed edition. |
| com.cleanyourtv.root.preview | click.cytv.root.home | A separate leaf avoids the old opkg prefix deletion hazard. |
| com.gathin.tvhome.ribbon, com.cleanyourtv.screensaver | click.cytv.ribbon, click.cytv.screensaver | Standalone Home renders Ribbon internally. No wire-3 compatibility IPK is required. |
| com.cleanyourtv.root.ribbon.popup | click.cytv.root.ribbon.popup | Service-free Root companion. |
| com.cleanyourtv.root.updater | click.cytv.root.updater | Desktop generation 1 recovery. |
| com.cleanyourtv.system.updater | click.cytv.system.updater | Channel-specific generation and baseline. |

A shared namespace does not merge Root privileges with the No-root controller.
The [standalone packages](../../homebrew/transition/README.md)
cannot overwrite managed packages in place. Their pairing store, bootstrap, activity
creator and native paths differ. The previous cross-app transitionRead failed
on C3. Do not retry it by granting broader permissions.

## Shared No-root System Updates

Both fresh delivery channels use the same visible Home and Helper IPKs.
The private Desktop build selects a separate schema 2 supervisor bundle for
this pair. Provision it once with `enable-system-updates` over Root SSH.
Developer Mode alone cannot provision it. Homebrew installation alone does
not install the supervisor. Home falls back to local startup and Homebrew
instructions if the service is absent.

Both app manifests must declare `cytvTwoPackage: true` and `cytvPairOTA: 1`.
An older standalone installation with the same IDs needs a compatible pair
first. Keep the existing installation until its upgrade path is verified.
Historical managed IDs, hidden packages and incomplete pairs are excluded.
The Home-only updater remains historical. Root retains its own channel rules.

Build private artifacts in unused directories with the Homebrew prerequisites.

```sh
.venv-cytv/bin/python -m homebrew.transition.desktop --payload-only --output build/desktop-pair
.venv-cytv/bin/python -m homebrew.transition.components --with-ota --output build/ota-pair
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=. .venv-cytv/bin/python homebrew/tests/pair-ota.py build/desktop-pair/payload build/ota-pair
```

The catalog includes both graphics variants for each edition. The rehearsal
executes locally built code and compares supervisor files and No-root IPKs.
It uses a synthetic prior version and simulated installer, routing and health
events. Browser settings go through the transaction profile. The Helper's
local pairing fallback, when present, stays in the protected mutable backup
on the device. Never put it in a release payload or a diagnostic. Platform
pairing storage stays under the same app identity.

The catalog is unsigned. Keep it off the TV. Live acceptance requires a
compatible baseline, a newer authenticated offer and a supported channel
for the [signed candidate](SYSTEM-SELF-UPDATE.md#sign-a-pinned-candidate-catalog).
After update and rollback independently check versions, layout, language,
Helper preferences, Home and Back, and successful LG control without a new
pairing prompt. Preserve the installation if any result is uncertain.

### Verify an unpublished pair on the project TV

Use the full candidate pinned in the clean release/next checkout. Keep the
original same-ID pair installed. Provision its supervisor with the selected
Desktop build. Capture the starting versions, layout and control settings
without exporting pairing material. With RUN set to the pinned run ID and
TAG to the release tag, request the private catalog through the existing
signing workflow.

```sh
gh workflow run publish-release.yml --ref release/next -f publish=false -f system_candidate_qa=true -f clean_pair_qa=true -f tag="$TAG" -f candidate_build_run="$RUN"
```

Download the signed-system-candidate artifact for that run and attempt to
an empty directory outside Git. Set ARTIFACT to that directory. Use the
existing No-root Root SSH profile's host and port for HOST and PORT.

```sh
python -B scripts/pair-candidate-qa.py "$ARTIFACT" --dry-run
python -B scripts/pair-candidate-qa.py "$ARTIFACT" --stage --host "$HOST" --port "$PORT"
```

Keep the returned stage path private. Open System Updates in Home within
five minutes and check the offered version. Apply the update through Home.
Complete the checks above and any remaining cases that need the updated
pair before using the supported rollback. Verify the restored pair separately.
Only after a terminal result or before abandoning an unused offer, pass the
exact path as STAGE to retire that offer.

```sh
python -B scripts/pair-candidate-qa.py "$ARTIFACT" --cancel "$STAGE" --host "$HOST" --port "$PORT"
```

Preserve an uncertain transaction for recovery. Record results against the
[exact selected build](../RELEASE-FLOW.md#mandatory-pre-dispatch-check-for-the-release-coordinator).
Keep both clean Setup checks and maintainer approval separate from pair OTA.

## Offline profile conversion

Run from the checkout root with the project environment.

```sh
.venv-cytv/bin/python -m unittest discover -s tests/system_updates -p test_identity_migration.py
```

[The rehearsal](../../system-updater/identity_migration.py) takes an explicit
source family, a complete package ID list and a previously authenticated
System Updater profile in memory. It calls the existing profile validator on
both sides. It refuses partial pairs, conflicting or unknown CYTV packages,
duplicate keys in stored layouts and references to an unconfirmed component.
The package list is only an exclusion check. It cannot prove who owns a package.

Only typed app references in the inventory, inputs, dock, hidden list, layout,
order and usage counts change. The new origin must select its own connection.
The original retains its connection hint. The converter does not read pairing
files, TV databases, application code or service journals. Use synthetic data
only. A profile can include private media, account preferences and inventory.
Never put the returned objects in a log or diagnostic.

The preview and rollback are separate copies. Rollback returns the original
validated profile including original serialized layout strings only while
the observed target still equals the converted profile. Any user edit requires
preserving both snapshots. This check provides neither durable storage nor
authority to restore an IPK.

## Required work before a device migration

1. Bind the shared pair to a reviewed mode selector, fail closed for absent or
   conflicting mode receipts, and keep the emergency Stop latch across setup.
   Derive the Home renewal service, Helper service, LS2 roles, boot activity,
   EIM input, IPC paths and callbacks from the same package manifest. Verify
   the final IPKs and native binaries for both resolutions and all channels.
2. Under the existing installation lock, authenticate the complete old
   package set, mode, owner, service registrations, update generation and
   recovery state. Block active transactions and occupied destinations.
   Capture from the running old origin through a supported export. If the
   origin cannot export its current settings and media, stop before changes.
3. Save a private durable transaction bound to this TV, both manifests,
   original signed archives, original profile, intended routing and Stop state.
   Check available storage, read the backup back and verify the original
   rollback path before stopping anything. No pairing secrets in the profile.
4. Stop the old controller and verify LG Home, no workers, no boot activities
   and no stale input. Recheck the source immediately before each mutation.
   Install the target with startup disabled and a single owner. Re-pair through
   the supported mode. Require explicit selection for changing modes. Keep the
   old owner inactive and recoverable until final acceptance.
5. Check the target-origin profile readback, grid, hidden tiles, media,
   settings, one controller, Home, Back, emergency release and startup after
   software restart, standby and mains separately. Test both a fresh install
   and an in-place update from the existing standalone pair.
6. Inject interruption at each checkpoint offline. On uncertainty, retain
   both records and reconcile by observation before another submission.
   Exercise supported rollback to the original packages, original profile
   and original routing. Never restart a previously stopped Helper. Retire
   original packages only after confirmed target health and recovery.
