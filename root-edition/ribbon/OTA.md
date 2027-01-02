# Root CARD and Overlay updates

**Development implementation.** Standard Homebrew Setup builds a generic
CARD and projects Overlay from the same authenticated Home IPK. Desktop
builds matching CARD and Overlay pairs for Home Chooser, native Root and
the C1 compositor filter. Native and C1 installations use Desktop for
replacement after verified removal. The OTA rules below apply to Chooser. Only current generation
2 Home Chooser installations can take the split System Update. The standalone
updater, personalized lab builds and generation 1 Desktop have no split OTA.

## Updating an existing installation

For Homebrew Setup 1.0.7, see the
[reader transition and its limits](../../docs/development/SYSTEM-SELF-UPDATE.md#homebrew-root-reader-transition)
before checking for a split offer. The original reader rejects protocol 4.

1. Keep the compatible installer and rollback cache. Select LG Home in
   Home Chooser before checking for updates. Check again if the initial
   offer was blocked by the previous Home selection. Launching the LG Home
   app alone leaves the saved choice intact.
2. Use System Update. Leave LG Home selected until health and recovery are
   complete. A popup conversion preserves the remembered input. The update
   never treats LG's Home auto launch preference as consent to register CYTV.
3. For optional startup after conversion, enable Home auto launch in LG
   settings, leave LG Home selected in Home Chooser, open Clean Your TV and
   select **Settings → Home → Open Clean Your TV first**. This switch
   registers CARD with EIM. It also withdraws the registration when switched
   off. If Home Chooser has already been changed, select LG Home again before
   using this control. A later manual HDMI selection survives withdrawal.
4. Choose the desired Home button destination in Home Chooser. Use CARD
   for ordinary themes and Overlay for Ribbon. Startup and the button are
   separate choices. Return to LG Home before rollback or removal.

A split-to-split update leaves the original EIM receipt and current selection
in place. A completed conversion rolled back to popup withdraws a subsequent
CARD enrollment. A partial input operation requires recovery before updating.
The original popup has no split startup control.

The checks below include release acceptance requirements. Device registration,
renderer replacement, signed engine handoff, cold boot, standby and rollback
on TV still need release verification. Keep the live feed unchanged until then.

The [offline build](README.md) can optionally include a private TV inventory. Never publish
these IPKs or use them as a generic signed baseline. A fresh installation,
theme switch or power cycle does not test replacement of a running popup
under the same application ID.

## Ownership

* Home remains `click.cytv.root.home`. It owns the profile, editor, wallpaper
  and startup input. The old wire-3 compatibility app is
  `click.cytv.root.ribbon.popup`. The new `click.cytv.root.overlay` is a
  service-free, transparent companion with its own ID. Keep the screensaver
  independent. Never relabel the old package as the new one.
* [Package projection](../updater/package.py) already validates the split
  recipe in current-identity builds. It derives Overlay from authenticated
  Home files, checks matching version and resolution and restricts resources
  and permissions. Its per-app journals bind each direction to exact content
  and terminal evidence. [System Updater](../../system-updater/device.py)
  already calls this logic through `companion_targets` and
  `sync_screensaver`. The latter handles multiple companions.
* [System transaction](../../system-updater/core.py) owns component
  replacement, reverse-order rollback, profile recovery and launcher health.
  Use one transaction for infrastructure and Home. The standalone
  [Root updater](../updater/device.py) cannot deliver a required runtime or
  supervisor change. Keep cross-layout offers out of that channel.
* [Setup](../install_device.py) and [runtime](../runtime/cli.py) currently
  provision CARD startup under a fresh setup lease. The split build enables
  this path explicitly. An update cannot reuse a fresh-install lease.

## Admission by installed state

| Verified starting state | Admission policy |
| --- | --- |
| Existing standard popup with active native Change Home or with Home Chooser absent | Keep popup and the current routing backend. Offer conversion separately only after explicit withdrawal of native control, verified stock routing and enrollment in supported Home Chooser mode. Do not silently install Chooser. |
| Native Home disabled, emergency recovery or manual Off | Preserve Off. A normal update must not enable an input, launch a chooser request or start a guardian. Require explicit user enrollment for a later conversion. |
| Chooser installed but CYTV external ownership unconfirmed, another launcher selected or conflicting route evidence | No migration. Preserve that selection. Presence of the Chooser package alone grants no permission. |
| Confirmed external Chooser, popup and verified rollback cache | Offer conversion after the owner has selected LG Home. Leave subsequent choice to the owner. |
| Already split with verified external ownership | Use the same signed path, including the stock-route interlock, for a split-to-split update. Never consume a normal popup offer implicitly. |
| Older identities, nonstandard C1 gate, recovery-only build, unsupported bootstrap or missing rollback anchor | No direct conversion. Resolve existing recovery first and use a documented compatible installer transition if one exists. Keep the old product otherwise. |
| Foreign Overlay, unexpected companion, active Helper, interrupted operation or inconsistent receipt | Stop before any write to launchers or routes. Use the existing operation owner for recovery. Never adopt an unknown app because its version happens to match. |

## Publication and compatibility gates

1. **Readers.** [Desktop policy](../../cytv/root_policy.py) and
   [direct QA](../../scripts/root_qa_companion.py) distinguish the recipes.
   Popup removal can retain its nine receipts when identified before
   deletion. Expanded removal requires ten. Both check live absence of the
   current Overlay. Keep older completed records intact and use a compatible
   installer. Desktop 1.40.0 rejects the expanded record.
2. **Signed protocol.** Split uses schema 2, protocol 4 and minimum supervisor
   1.2.13. Home and infrastructure must both advance for a popup conversion.
   The signed release contains the original Root component set. Home projects
   Overlay and the screensaver. Verify both HD and FHD and the installed
   bootstrap per generation using the
   [engine update contract](../../docs/development/SYSTEM-SELF-UPDATE.md).
   Where the reader authenticates a newer engine first, activate that engine
   before offering split. A reader that rejects the catalog first needs a
   compatible installer.
3. **Rollback floor.** The active recovery engine must read both candidate
   and prior descriptors, package journals and removal records until
   rollback and cleanup are terminal. Keep its verified slot available
   across app rollback. Do not downgrade it to a reader that cannot account
   for Overlay. Test the original installed reader against the actual signed
   bridge catalog before changing any public offer.

## Transaction contract

1. Under the existing product lock, pin the signed set, engine, resolution,
   prior installed hashes and cache. Check free space for both directions.
   Preflight every Root companion against the prior projection, including
   expected absence, before replacing Home. Reject a
   missing expected popup or stale Overlay before suspension.
2. Capture and validate the Root profile and
   [browser state](../../launcher/browser-profile.js) with the existing
   system backup flow. Decline a theme trial or incomplete snapshot.
   Preserve the app order, hidden tiles, local themes, personal wallpapers
   and settings. The protected transaction and cached releases identify both
   layouts and the rollback profile. The EIM baseline remains in the original
   private input receipt. Never export these data in logs or catalogs.
3. Before suspension, require the owner to select LG Home in Chooser.
   Recheck immediately before the first write and before rollback. Current
   `routing_safe` requires LG Home for SAM, default Home and idle app, with
   idle support enabled. Launching LG Home or dismissing an overlay does
   not meet that check. Reject a route race. Never edit Chooser's files,
   restart SAM or force a choice. On refusal leave the packages intact.
4. Use [update_guard.suspend](../runtime/update_guard.py). It saves native
   intent, and [restore](../runtime/intent_runtime.py) can withdraw EIM even
   with no active native intent. Therefore a normal resume ticket cannot
   authorize external startup. The split suspension path preserves a verified
   input when keeping CARD. It never writes a new selection during update.
   For first conversion, obtain explicit permission for startup. Only
   register CARD through the [native adapter](../runtime/device_adapter.py)
   with verified ownership, unchanged preconditions and last-input readback.
   Never register Overlay. A partial add or delete requires reconciliation,
   never a blind retry. On final removal restore the saved baseline only
   while the owned input remains selected.
5. Apply the pinned components through the existing coordinator. Keep Home
   stock throughout. Install and verify incoming
   companions before withdrawing obsolete ones, in both directions. Remove
   only a verified prior package. Check SAM metadata and running window
   type after the same-ID replacement. If the old renderer or registration
   persists, keep recovery on stock and require supported restart/readback
   before enabling the route. No manual SAM restart.
6. Restore the profile through the normal application handshake. The public
   build must supply an inventory path for Overlay without embedding
   someone's TV data. Verify that a generic signed Home plus restored local
   profile produces the same apps, artwork and settings in the companion.
   Invalidate the previous Overlay cache on layout/profile changes and prime
   it from restored CARD. For committed Ribbon, verify an interactive row
   and matching paint acknowledgment in addition to normal launcher health.
   The 6.5-second local fallback in [split-card.js](split-card.js) is a
   recovery UI. It cannot prove companion health. For ordinary themes confirm
   usable CARD with no visible Overlay.
7. Keep component health separate from routing consent. After package
   verification reconcile startup and offer the appropriate Chooser target
   explicitly. Verify [split-routing.js](split-routing.js) for restored
   profiles as well as a committed theme change. Confirm Overlay for Ribbon or CARD for
   ordinary themes. Preserve LG Home or another user choice on cancellation
   and provide a retry from Settings. A successful launch reply does not
   prove selection. Report package, startup and button outcomes separately.

### Failure and rollback

Before submission, abort cleanly on an invalid prerequisite. If suspension
already changed startup, reconcile the original input under the same lease.
Never infer authorization to change the Home button. For a known terminal
failure or failed candidate health, use the existing single rollback attempt
only when all package submissions are accounted for. Restore the original
Home, infrastructure, screensaver and prior companion from verified bytes.
Remove only the proven candidate companion. Verify the prior profile,
running window, absence of the retired companion and rollback health.
Reconcile the previous EIM state and offer the former verified Chooser
target. Never offer an app that is no longer installed.

Unknown install or removal outcome, mismatched receipt, changed ownership,
failed rollback or unresolved runtime identity must leave recovery pending.
Do not replay the request, start another update or discard the record.
Version equality, an idle installer and visible tiles cannot substitute for
terminal proof. Explicit Off and emergency recovery always take precedence.

## Proposed acceptance matrix

These are planned cases, not hardware results. Pin the source and target
artifacts and record the bootstrap, engine, graphics variant, route owner,
startup preference and input path. Exercise both graphics variants offline
and use matching hardware for device-specific claims.

| ID | Input or fault | Required observation |
| --- | --- | --- |
| RO-01 | Old reader, new engine, unsupported bootstrap, mixed edition catalog | Compatible bridge verified first or safe refusal before mutation. Legacy update still usable. |
| RO-02 | Missing, mixed, foreign or mismatched recipes and wrong resolution | Release checks and device reject before suspension. No unexpected service or permission. |
| RO-03 | Native active, native Off, absent Chooser, unrelated launcher, Helper present | No unsolicited migration or EIM change. Off and emergency state retained. |
| RO-04 | Chooser-managed wire-3 popup with Classic, then a separate fixture with committed Ribbon | Same Home ID now CARD, verified Overlay, old popup absent, profile equal. Confirm the correct target without reselecting a theme. |
| RO-05 | Chooser declined before update, selection changed during suspension, declined after install | No package mutation before stock proof. No forced route after install. Settings offers recovery. |
| RO-06 | EIM disabled, owned active, changed HDMI, stale adding/removing state, Off during update | Only owned unchanged selection restored. No duplicate entry or wrong baseline. |
| RO-07 | Split to split with reordered/hidden apps, custom wallpaper and local theme | Correct assets after restore, direct Home while CARD is unloaded, no stale rows. |
| RO-08 | Power loss before and after each component and companion terminal receipt in both directions | Same transaction resumes from known evidence. Unknown outcome blocks replay and rollback. |
| RO-09 | Known install failure, retained popup metadata, lost paint receipt, profile timeout | Health withheld. One eligible rollback or explicit recovery on stock. Original settings and old companion verified. |
| RO-10 | Reboot or ownership change during rollback, rollback health failure | No second rollback, no route takeover, retained state readable by recovery engine. |
| RO-11 | Classic and Ribbon after migration and after rollback | Network Home from Media Player, separately physical Home and Back, focus, LG Wi-Fi and Quick Settings, tile edit and settings. Verify layers and interactivity. |
| RO-12 | Same-boot standby wake and AC cold boot independently | Record boot identity, EIM readback, startup CARD, single interactive Ribbon row and moving video when selected. Button route survives. |
| RO-13 | Full supported removal after update and rollback, then Desktop reinstall | Stock Home, prior input preserved, no owned companion or hook left, verified private cleanup. Compatible installer accepts retained receipt. Legacy refusal preserves evidence. |

Extend the [projection tests](../tests/test_split_overlay_package.py),
[startup input tests](../tests/test_split_card_input.py) and
[resume tests](../tests/test_update_home_resume.py) with these fixtures.
Use the [signed candidate procedure](../../docs/development/SIGNED-ROOT-CANDIDATE-ACCEPTANCE.md)
for later authorized device work. Keep migration evidence separate from
fresh setup and release acceptance.
