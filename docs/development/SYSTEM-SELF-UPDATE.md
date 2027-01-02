# System Updater self-update

This feature establishes a new provisioning baseline for Root and No-root on
rooted TVs. It does not repair older retained supervisors, switch edition on root
detection, or implement on-TV Developer Mode installation. Product release
numbering remains the release coordinator's choice.

## Homebrew Root reader transition

This is a maintainer test procedure pending an end-to-end upgrade and
rollback on a TV with the original installation. The permanent 2.0.4 reader
validates all release manifests before downloading an engine. It rejects
protocol 4, including the signed offer that would supply 2.0.5. Retrying
**Update all** alone cannot update this reader.

The one-time tool targets generation 2 Root from Homebrew Setup 1.0.7
(v1.40.0, Root 0.34.3) with its original local snapshot, no prior engine
activation or update transaction, Home Chooser and an existing trusted
Root SSH profile in the desktop installer. The local snapshot uses the
sentinel `v0.0.0`. Both installed components must match the captured cache.
Desktop native, C1, No-root and other snapshots are outside this procedure.

1. Select **LG Home** in Home Chooser. Leave it selected until the update
   and health checks finish. Close Setup and any update or recovery session.
2. On the computer, save [Setup 1.0.7](https://github.com/Razdva122/clean-your-tv-lg-webos/releases/download/v1.40.0/click.cytv.installer_1.0.7_all.ipk)
   and [Setup 1.0.8](https://github.com/Razdva122/clean-your-tv-lg-webos/releases/download/v1.41.0/click.cytv.installer_1.0.8_all.ipk)
   in one directory with their original filenames. Do not install either
   package. Use the console installer from this change or
   substitute `python -m cytv` for `cytv` in the source environment.
   Verify the files offline with
   `cytv upgrade-root-reader --packages DIRECTORY --verify-packages`.
   Then check the TV with
   `cytv upgrade-root-reader --host TV_IP --packages DIRECTORY`.
   Without `--apply`, this command does not replace the reader.
3. Only for `eligible`, repeat with `--apply`. The tool checks both package
   hashes, identical System IPK bytes and the signed offer. It retains the
   original bundle and integrity records in `reader-204.origin` in the
   private System Updater state. It replaces six reader files and commits
   the new bundle and integrity records last. Home, credentials, profiles,
   signing keys and rollback caches are left in place.
4. After interruption, repeat the check. For `resume`, repeat with
   `--apply` to finish the verified sequence. For `current` the reader
   already matches. Repeating `--apply` before starting OTA also rechecks
   the signed offer. On refusal retain every record and investigate.
5. After the reader and offer are confirmed, open Clean Your TV and use
   **System Update** for the verified offer. The tool accepts v1.41.0
   or a v1.41.1 host patch only with the same signed engine, HD and FHD
   Home packages and Root infrastructure. Verify Home, Overlay, profile retention
   and recovery separately. The tool never starts the product update.

The optional `--rehearse` mode uses a temporary TV directory. It checks
reader replacement, signed engine staging and component downloads for
the TV resolution. It does not test the installed state, activation or
rollback.

## Root Home during initial registration

The first supervisor setup holds the product mutex while registering services.
A repeated boot callback in that interval sees a busy coordinator. For the
nonterminal `system-bootstrap` reservation with journal `bootstrap.json`, the
Root runtime preserves an already authorized, live guardian while the mutex is
held. It never enables Home from this callback. A pending receipt without the
lock, a competing update block, an inactive intent or a failed guardian check
still takes the recovery path. Explicit Off and emergency recovery stay available.

The installed Root runtime decides how to handle this callback before any
signed product update. A later update must respect a disabled Home preference.
Check the intent before registration and again before update suspension when
diagnosing a skipped resume.

## Stable entry and replaceable engine

The registered service calls the provisioned bootstrap. Before interpreting a
product protocol, it verifies the separate signed `system-bootstrap-v1.json`
catalog at `releases/latest/download/system-bootstrap-v1.json`. Every capable
future release must retain that asset name, all four edition/graphics descriptors
and the referenced immutable engine archive.

The catalog authenticates exact Root, Root HD, No-root and No-root HD product sets
without requiring the first bootstrap reader to interpret their future protocol.
The selected engine interprets the product set. Python and Node requirements are
checked before staging. The engine is staged in an inactive private slot and
verified against its signed archive and complete inventory before activation.

Engine and product work share the existing device operation owner. Recovery
retains the selected catalog, edition, graphics variant and profile snapshot;
retry does not silently select a different release. A previous confirmed engine
remains available during trial activation. Own-package migration uses a separate
journal and generation receipt while preserving the original provisioning trust.

The existing installer observation rule remains mandatory: an unknown submission
is never permission to submit again. A matching version or idle installer is not
terminal evidence. Do not clear ownership or modify inventories to bypass this.

Recovery offers **Reinstall System Updater** when the signed catalog supplies
the installed engine version. A newer engine is installed through **Update all**.

No-root keeps Home, Helper and Home Updater. Its signed Home package contains the
authenticated screensaver Companion recipe, using the existing fixed component
set. Root retains its recipe in Root Home. Both HD/FHD packages carry the recipe.
Explicit and emergency-stop intent remains authoritative.

Root Home embeds its Overlay recipe. No-root updates install the matching
Overlay, Home and Helper in that order. See [No-root update validation and
recovery](../../homebrew/SPLIT-OTA.md) and [Root update support](../../root-edition/ribbon/OTA.md).

The v1.31.0 release published a generation-1 bootstrap catalog and engine
1.2.19. That bootstrap can authenticate a newer engine before the engine reads
the product's protocol. The generation-2 bootstrap from the same source was
built for offline single-tile candidates. It validates the product manifests
before fetching an engine, so it refuses a catalog containing protocol 3 in
either edition. For devices provisioned with that candidate bootstrap, use
the desktop installer to review
recovery and removal before a fresh setup. Removal can reset Home preferences.

The retired desktop migration for that test build cannot be resumed by
the current installer. Keep the original installer and saved data for any
interrupted migration. The [legacy Ribbon investigation](LEGACY-RIBBON-MIGRATION.md)
records the original acceptance results.

Older Root installations with System Updater 1.2.10 can first use the complete
v1.31.0 installer to provision generation 1, then choose **Update all** on the
TV. Interrupted replacement requires its original installer and archived
proofs. [Root System Updater recovery](../RECOVERY.md#replace-the-root-system-updater-candidate)

## Build and publication

The bootstrap and engine have independent versions. `engine_version` is recorded
in the complete installer bundle. The reproducible engine archive contains its
inventory and System IPK; setup-only host code is excluded.

Signing preparation reads the immutable source commit and requires artifacts for
engine-capable sources. It reconstructs the engine independently from the Root
installer archive and No-root installer ZIP, then compares both with the proposed
public archive. Version regression and changed bytes under the same engine
version stop publication. The builder's explicit historical-fixture exemption is
not the normal release path.

The bootstrap signature binds all four independently checked product manifests.
Final publication verifies the catalog against BUILD-INFO, product feeds and
archive bytes. Retain the catalog even on releases without updater changes:
unchanged older clients still need their route to the current product. Existing
Home/Root/Helper version and rollback compatibility gates remain mandatory.

## Signing-key rotation

`system-updater/bootstrap-public.pem` is the stable trust root. Initially it equals
the product release public key. Keep this separate file unchanged when changing
`updater-service/release-public.pem`, including in every new engine.

Catalog envelopes optionally carry `keyChain`: up to eight ordered delegations,
each containing `publicKey` (SPKI PEM) and `signature`. Sign the exact UTF-8 bytes
`CYTV bootstrap key v1\n` followed by that PEM with RSA-SHA256 using the preceding
trusted key. The final delegated key signs the catalog payload. The first reader
already understands this format. Missing, reordered and substituted links fail.

The protected workflow accepts secret `BOOTSTRAP_SIGNING_PRIVATE_KEY` and public
JSON variable `BOOTSTRAP_SIGNING_KEY_CHAIN`. Without a separate secret it uses the
product signing secret, which must still verify against the bootstrap root.
A product-key change without valid bootstrap signing configuration fails closed.
Private keys never belong in Git or on the TV. Retain an offline root and a
bounded delegation route; this does not recover from compromise of all trust.

## Sign a pinned candidate catalog

After the complete candidate succeeds and the release plan pins its run and
attempt, dispatch the protected signing workflow on `release/next`:

```sh
gh workflow run publish-release.yml --ref release/next \
  -f publish=false -f system_candidate_qa=true \
  -f tag=vX.Y.Z -f candidate_build_run=RUN_ID
```

The Actions artifact `signed-system-candidate-RUN_ID-ATTEMPT` contains the
catalog, four edition/graphics manifests, exact packages, engine archive and
build provenance. It stays separate from the public release feed. Verify it
against the pinned bootstrap public key. The TV's ordinary online updater
still requests the published channel, so signing the artifact establishes
signature and package evidence. Live delivery also needs a supported way to
present the unpublished assets and a compatible starting engine.

### Private QA for a clean No-root pair

Use the full CLI artifact pinned in the plan. For an installer with
`canonical_root` and `pair_catalog`, add `-f clean_pair_qa=true` to the
command above. Keep `publish=false` and `system_candidate_qa=true`. The
protected job uses a separate checkout of the trusted workflow revision
for click.cytv package IDs. The bootstrap key, verification chain and
signature format are unchanged. The ordinary generation 1 path remains
separate. No code from the candidate artifact runs in the signing job.

The clean catalog requires the shared Home packages for both resolutions,
Helper, both hidden generation 2 Root packages and the generation 2 Engine
from one CLI inventory. Desktop's visible Root packages cannot supply this
catalog. A Homebrew reference can compare binaries but cannot supply them.

Use a compatible earlier pair and the matching QA-capable System Updater
on the authorized C3. Preserve the existing pairing. Verify provenance and
signature before transfer. Start the update from Home so the current profile
is captured on the TV. Record the observed versions, layout, preferences,
pairing and Home routing separately after update and rollback. A local
rehearsal or signed catalog alone cannot establish those results.

## Verification scope

Keep the [original acceptance case IDs](../superpowers/plans/2026-11-16-updater-self-update.md#9-release-acceptance-and-future-publication-gate).
SU-11/SU-12 concern genuinely unrooted TVs and are outside the maintainer's selected
implementation scope. Host tests cover signatures, build provenance, slots,
journals, recovery and edition contracts. They do not establish real LS2 recovery,
physical power-loss behavior, Home routing, remote input, audio or firmware support.

Before release, preserve the selected first-baseline bytes and provenance as
upgrade fixtures. Test new artifacts with that unchanged client, skipped releases
and a newer product protocol. Run affected Root and No-root/root device cases on
selected final artifacts using the canonical release ledger. The existing
Root-only preliminary signer cannot provide No-root/full self-update acceptance;
do not broaden its authority implicitly.
