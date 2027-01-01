# Release order for CARD and Overlay migration

Release checklist for the development builds. The No-root catalog and
supervised update path support standalone triples and verified OTA-capable
pairs. Personalised builds, older package IDs and unverified ownership are
excluded. These notes do not authorize any public rollout.
Use the [Root plan](../root-edition/ribbon/OTA.md) and
[No-root plan](SPLIT-OTA.md) for admission, recovery and case IDs.

1. Ship compatible readers and cleanup in Desktop, Homebrew Setup and update
   services while the installed windows stay unchanged. Keep both feeds
   serving compatible fixes. Identify layout by verified package contents,
   ownership and capabilities. Version numbers overlap in the lab builds.
2. Prove restoration of profiles, app order, wallpapers, startup state and
   the **original** binaries from each supported source. Test power loss
   between each write. An installer that only knows how to reinstall from
   scratch cannot perform this migration.
3. Offer the first conversions explicitly. Start with Root under Home
   Chooser and a separately tested computer-assisted Developer Mode path.
   Keep the existing route for owners who decline. Require a compatible
   supervisor before a TV-side update. No change of edition is implicit.
4. Enable routine updates within the new layout only after successful
   forward, rollback and removal tests. Keep a working recovery tool
   available before widening distribution.

## Shared compatibility gates

* [Root cleanup](../root-edition/clean_removal.py) must distinguish popup
  and split layouts when identifiers are bound to the current generation.
  Separate the set checked
  on the TV from the persisted package list. Preserve nine entries for
  proven legacy popup installations, ten for split. Record the layout before
  removal and keep it through resume. A missing app alone cannot prove the
  previous layout. Require recovery when evidence disagrees.
* Always check all known live identities in [Python](../root-edition/install_device.py)
  and the [cleanup tail](../root-edition/cleanup_tail.js). Never truncate or
  rewrite a completed receipt to accommodate an old reader. Exercise actual
  bound builds, legacy receipts, an interrupted removal after Overlay was
  removed, a stale Overlay on disk and unexpected services.
* Extend [No-root cleanup](../cytv/no_root_cleanup.py), the
  [Root gate](../cytv/root_gate.py) and [lightweight checks](../cytv/lightweight.py)
  together. Prove that an orphan blocks activation and can be removed only
  after ownership and Helper Stop are verified. Test both directions between
  editions. Preserve any emergency Stop latch and newer HDMI choice.
* Keep the private three-IPK catalog separate. Public packages need a local
  source of app metadata. Never distribute a test TV inventory with a feed.
