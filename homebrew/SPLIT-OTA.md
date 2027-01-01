# No-root updates and migration to CARD, Overlay and Helper

Development implementation and remaining acceptance requirements. No feed
has been published or device migration authorized by this document.

## Implemented update path

The [unpersonalized build](SPLIT.md) emits five No-root archives across the two
graphics variants. Setup receives three components per TV. A paired installation
on a rooted TV can use a **separately provisioned** System Updater. Only the
current standalone IDs with a compatible schema 2 engine qualify. Protocol 4
requires a complete Overlay, Home and Helper set, matching Home and Overlay
versions, and signed component URLs for the requested graphics resolution.
A prior pair must have `cytvPairOTA` markers. Pair migration requires strictly
newer Home and Helper versions. A previous dispatcher that rejects protocol 4
needs a compatible bootstrap before this offer can be consumed.

The normal explicit update action reserves the browser profile and records
verified prior Overlay absence for a pair. The adapter checks both SAM and
on-disk slots before reservation and again before installation. It validates
all staged archives, suspends control and installs Overlay first. An existing
triple has a prior Overlay archive. For a pair, rollback removes only the new
Overlay after terminal install evidence, a matching signed package, exact
installed inventory and registration checks. Unknown submission outcomes keep
the recovery journal. Startup input ownership and the Helper Stop generation
are retained. The health check reads SAM window types before promotion.

The offline rehearsal uses simulated installer and bus effects and synthetic
prior versions. It does not prove a platform downgrade, profile restoration on
real firmware or a successful bootstrap upgrade. Developer Mode alone does not
provide a privileged updater. Do not use manual Homebrew replacements as a
migration shortcut. The following tables and transaction describe the full
target and remaining device gates, including cases outside current support.

## Delivery decision

Keep the existing pair on its own update channel until a migration controller
can restore it. Start with a computer-assisted migration on Developer Mode
TVs. Allow Homebrew Channel to install a fresh set after the public packages
and Setup checks described below exist. Three separate Install clicks cannot
provide transaction recovery for an occupied installation.

| Installation | Available mechanism | Required change |
| --- | --- | --- |
| Developer Mode without root | Homebrew installs packages individually. Desktop can submit and observe installs over the existing Developer Mode connection. | Use [Desktop migration](../cytv/no_root_migration.py) with the original older pair archives, Helper stopped, automatic renewal disabled and a verified Home profile. Keep this explicit operation separate from fresh install and missing Overlay repair. No silent TV-side OTA. |
| Standalone pair on a rooted TV | Only a compatible, provisioned System Updater can apply an authenticated offer. Installing the pair via Homebrew alone does not provision it. | Update the supervisor through a supported bootstrap or matching installer before offering a topology change. Keep Home, Overlay and Helper unprivileged. |
| Three private lab IPKs | The packages reuse production IDs and versions and contain a supplied app inventory. | Exclude from public downloads, baselines and rollback offers. Use the documented lab Stop and cleanup procedure. |

The distinction is enforced by [Desktop admission](../cytv/unified_no_root.py),
[supervisor setup](../system-updater/setup.py) and [package verification](../system-updater/device.py).
The visible shared pair requires both `cytvTwoPackage: true` and integer
`cytvPairOTA: 1` for schema 2 updates. [The split builder](split_no_root.py)
and [identity binding](pair_identity.py) require `cytvSplitOverlay: 1` and
`cytvTripleOTA: 1` for the public triple. Private, personalized builds omit
the triple OTA marker. Home and Helper still carry the two-package flag.
Checking only IDs, versions, this flag or a 2/2 presence count would admit
a mixed installation. The existing supervisor also rejects embedded
companion recipes in standalone Home. Keep these checks intact.

## Identify the source before choosing an operation

| Observed source | Decision |
| --- | --- |
| Verified empty slots, stock Home, idle profiles, no competing owner | Fresh install in Home → Overlay → Helper order. Pair only after all three pass readback. |
| Home alone, with an exact pending operation | Resume that operation using its own capsule and installer. Observe any submitted step first. |
| Home alone, no matching journal | Distinguish a known independent Home from an incomplete pair. Require an authenticated original package and readable profile. Preserve a genuinely standalone Home on rollback without creating a Helper or input. Unknown ownership blocks changes. Adding Helper needs separate pairing and activation approval. |
| Same-ID visible pair, exact matching baseline | Eligible for the pair-to-triple transaction after capability checks. A pair without OTA support needs compatible installer assistance. |
| Older managed Home and Helper, older standalone IDs or hidden components behind a single tile | Use the original owner for maintenance. Cross-ID migration needs a separate profile bridge, fresh LG pairing and verified retirement of old startup ownership. A single tile alone says nothing about the package count. |
| Same-ID verified triple | Apply only a compatible triple release through its recorded authority. A missing component requires recovery of the original transaction or verified repair. |
| Root, competing Helper, unknown companion, mixed generations or stale ownership | Stop before mutation. Keep the matching recovery record. Never adopt another application's EIM registration. |

Apply the [identity migration prerequisites](../docs/development/PACKAGE-IDENTITY-MIGRATION.md#required-work-before-a-device-migration)
to every change of owner. Keep a clean switch separate from migration.
Removing an installation can discard local data and pairing. A failed
migration must never select that option automatically.

## Release requirements

1. Produce unpersonalized Home and Overlay variants for each supported graphics
   resolution and one matching ARM Helper. Use strictly newer component
   versions for changed packages. Bind a release to its exact IDs, versions,
   hashes, sizes, resolution, service list, window types, expected prior
   topology and supported engine protocol. Preserve the existing release
   verification chain. Give the triple a distinct manifest and capability.
   Reject partial offers, stale engines, missing rollback assets and
   unexpected executables, state or services. Do not extend the pair feed
   with a third entry that an old client could ignore.
2. Keep `click.cytv.home` as CARD with its renewal service,
   `click.cytv.overlay` as a transparent service-free overlay and
   `click.cytv.helper` as the sole input owner. Validate the installed
   metadata and live window types after replacement. If SAM still presents
   the old popup, suspend activation and retain recovery. Never restart SAM
   to force registration.
3. Replace the build-time inventory in both web packages. Populate Home
   through the existing device-local catalog. Supply Overlay only bounded,
   validated display data and permitted launch targets. Rebuild its
   [layout cache](../root-edition/ribbon/split-overlay.js) from Home after
   update, rollback, profile change or package removal. Include a layout
   revision and invalidate obsolete records. Until the first usable layout
   is acknowledged, route Home to CARD. Never send credentials to Overlay.
4. Update [catalog generation](transition/catalogs.py), Setup, Desktop and
   supported mobile readers together. Require 3/3 matching identities and
   protocols before activation. Add Overlay to the **No-root** package
   observer, storage estimate, uninstall, conflict and receipt checks.
   [Current cleanup](../cytv/no_root_cleanup.py) tracks the older Ribbon
   slot. Keep it separate from the new Overlay. Preserve support for reading
   prior records and recheck all current slots. Ship compatible recovery
   tooling before the first triple offer.
5. For supervised OTA, extend engine admission, manifest parsing, staging,
   mutable backup, transaction recovery, health reporting and rollback
   together. Verify the upgraded engine can still recover the pair before
   issuing a triple offer. Retain the prior pair baseline through migration.
   A subsequent triple update needs its own rollback baseline. Check the
   actual installed bytes before any delta or skipped component.

## Transaction and acceptance requirements

Use one writer per TV. Bind the operation to the existing owner, selected
artifacts, prior state, destination, observed Stop generation and a stable
operation ID. Persist intent before each submission, then its terminal
result and independent readback. Reuse [Desktop observation and capsules](../cytv/no_root_observer.py)
or the [System Updater transaction](../system-updater/core.py) according to
the selected authority. The supervised transition covers same-ID, OTA-capable installations only. A missing reply requires reconciliation, never blind replay.

1. **Prepare.** Verify Developer Mode availability where applicable, device
   identity, package ownership, free space for both directions, no outstanding
   recovery, stock fallback and compatible restore tools. Save the original
   versions, actual packages or authenticated equivalents, routes, activity
   owner, EIM receipt, enabled state and previous input. Recheck before writing.
2. **Protect the profile.** Capture Home settings, layout, hidden tiles,
   installed themes and personal wallpaper records under the original app
   origin. Validate and read back a private backup outside the replaced app.
   Use [the existing system profile capture](../launcher/system-updates.js)
   and [browser restore checks](../launcher/browser-profile.js) where supported.
   The [shared build](two_package.py) currently restricts transaction restore
   to the System Updater. The separate [Developer Mode operation](../cytv/no_root_migration.py)
   uses the original connection and Home profile API with an explicit
   capture and readback. Refuse on an active theme
   trial, incomplete capture or unavailable restore. Protect same-ID pairing
   within its original provider. Never export a pairing key to a PC backup,
   profile, package or report. If preservation is impossible, require an
   explicitly accepted re-pair path with proven source recovery.
3. **Quiesce.** Pause renewal, relay and boot starts through the source
   owner's supported maintenance path. Prove worker exit, no competing boot
   activity and usable LG Home. Distinguish maintenance pause from owner
   Stop. A later Stop always wins, including during rollback. Preserve
   [startup input ownership](startup-input.js). If an owner change requires
   withdrawal, verify removal and restore the previous source only while
   CYTV still owns it.
4. **Install.** For migration, stage and verify all packages first, then
   install Overlay → Home → Helper under the maintenance lock. This leaves
   the old Home intact if Overlay fails. Check exact files, service ownership
   and registration after each operation. Prevent partial sets from starting
   a relay. Keep Helper disabled through profile restoration. A new component
   must have an explicit prior-absence record.
5. **Restore and commit.** Restore and verify Home in its target origin.
   Recompute the route from the committed theme via [Home](../root-edition/ribbon/helper-routing.js)
   and [the protected channel](split-route.js). Invalidate stale preferences
   before enabling a new reader. Add acknowledgement and bounded retry for
   failed writes. A missing or invalid preference uses CARD. Only a physical
   Home request may select Overlay. A known launch refusal may fall back
   once while the press is current. Never replay a timeout. Resume only an
   originally enabled, still-authorized Helper. Verify one controller and
   one owned CARD input where enabled. A stopped installation stays stopped.
   Commit after target health and profile readback, retaining rollback data.
6. **Recover.** Resolve in-flight submissions before reversing anything.
   Quiesce the target, restore the original Home, its browser data and the
   original Helper if present, with startup held. Remove only an Overlay
   proven newly installed by this operation or restore its exact prior build.
   Verify the original package set, profile, pairing, active or stopped
   state, input and button behavior before closing the journal. If the
   platform refuses a downgrade or proof is missing, keep LG Home available,
   retain the operation and use the matching recovery installer. Do not
   delete protective records, broaden service access or enable a second relay.

## Acceptance matrix

These are proposed gates. Record actual results against pinned artifacts
in the release ledger. Reuse matching evidence only for identical inputs.

| ID | Exercise | Required result |
| --- | --- | --- |
| N01 | Present pair, mixed versions, spoofed flags, missing Overlay, wrong graphics or old engine to each reader | Old feeds remain usable for eligible pairs. No incompatible offer, activation or write. |
| N02 | Fresh triple at both resolutions, Developer Mode and rooted host with ordinary app privileges | Three verified packages, native pairing, one owner, no credential or inventory in distributed bytes. |
| N03 | Pair active, stopped and unpaired. Home alone with and without a journal. Legacy and managed sources | Correct admission per source table. No forced clean switch, takeover or automatic restart. |
| N04 | Inject loss before submission, after submission, after each terminal reply and during restore, including full storage and expired Developer Mode | Restart uses durable observations, no duplicate submit, one recovery owner and accessible LG Home. |
| N05 | Migrate custom layout, language, hidden tiles, themes and video wallpaper. Repeat with failed capture, trial and stale cache | Exact readback or refusal before replacement. Overlay shows current order after CARD unload. |
| N06 | Same-ID vault and local storage fallback, denied or missing storage, cross-ID transition | No secret export. Existing control retained where supported. Explicit pairing for a new identity. |
| N07 | Classic → Ribbon → Classic, failed route write, refusal and timeout. Physical Home from Media Player, Back, Wi-Fi, settings and editor | Correct foreground and input focus, no duplicate panel. Network Home alone does not prove physical interception. |
| N08 | Triple Home emergency release, watchdog, held key, unrelated keys, Stop during each phase and rollback | Key-up delivered, no stuck input, no automatic re-enable, owned activity and EIM cleaned on Stop. |
| N09 | Same-boot standby, software restart and AC cold boot independently. Repeat with startup disabled and a newer HDMI selection | Confirm boot identity and power state, CARD startup where enabled, interactive strip and motion. Preserve newer input and disabled state. |
| N10 | Authenticated pair → triple and triple → triple, interrupted rollback, unsupported downgrade and final removal | Recover exact prior topology and profile or retain guarded recovery. Check all package slots, original input, stock Home, service state and compatible reinstall. |

Run [the offline rehearsal](tests/pair-ota.py) and the update fault tests
before requesting a signed hardware candidate. Simulated
events and a successful fresh installation cannot establish migration safety.
