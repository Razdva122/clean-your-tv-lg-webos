# v1.39.0 RC1 verification

[Draft #1304](https://github.com/Razdva122/clean-your-tv-lg-webos/pull/1304) · [Inventory](../../release-plan.json) · [Notes](../RELEASE-1.39.0.md)

Freeze handoff 2026-12-29 16:16:07 UTC. Product cutoff 9e6b326b. 25 PRs since v1.38.3.
One full run after preflight. Keep new features out until publication.

## Preflight

- P01. Authenticate v1.38.3 FHD Home and Helper against the signed system catalog and ZIP. Build Helper 0.11.24 because #1309 and #1311 changed handoff and press handling. #1267 used different bytes.
- P02. Check C3 identity, installed editions, outstanding operations and recovery before changing routing. Only use an available isolated slot. Preserve existing installs.
- P03. Observe installation of Home 1.29.1 and new Helper. Confirm static files and paired Start, network HOME from Media Player to stable popup over LG.
- P04. Stop, confirm stable LG without popup, restore starting state, verify transition against exact packages and recorded approval.
- P05. Check signed Engine transition because startup support changed. Validate README with both policies and verify inventory and catalog selection.

P01 passed. Signed v1.38.3 system No-root catalog and ZIP members matched Home 1.29.1 and Helper 0.11.23. Candidate Helper IPK SHA-256 914e8d9dd9b60426ce93ac229589e0698d1a2757822e789fcabf25f98444e9ca.
P05 Engine passed. Published 1.2.30 SHA-256 3b0931d0992894a4fcc8b54f353549fb7d045556b7978b2dbbe30b1c6c58696f. Installer Engine 1.2.31 SHA-256 786e0fec8d5d38c9c308563f0094238c1d7d60f471e03e087fd7ad9a6edaaf2a.
Neither previous Homebrew approval targets this tag. Build private catalogs for review only. The final #1327 behavior replaces #1326.

## Original final artifact plan

All rows pending. Use the verified full run and attempt, record extracted hashes per case, observation time, result, evidence, problems and remaining gaps here. Target project OLED55C3RLA, 43.21.71, SDK 11.2.0, macOS ARM64, Magic Remote model unknown. Other devices explicitly named below. Check recovery and pending receipts before each transition. Preserve the existing Home Chooser install until authorized to change it. Finish independent observations on each state before rollback or cleanup.

| ID | Changed path and starting state | Minimum expected observation |
| --- | --- | --- |
| A01 | Frozen CI and packaged payloads | All required jobs pass, pin provenance, verify both resolutions, Android and desktop versions, Helper archive, Engine, signing and recovery baseline before TV delivery. |
| R01 | Root update from confirmed prior installation, appropriate manager and signed source | Verify versions, Recovery, Updater and intended routing from Media Player. Preserve Home Chooser ownership. Check startup and migration diagnostics against actual state. |
| R02 | Screensaver Preview from a fullscreen app then Root Home | OK shows progress, preview opens, Back exits, second launch works. Use async refusal fixture for the negative path. |
| R03 | CYTV-managed Home on eligible Root installation, active before standby | Wake, first Home and Back work, controller healthy after slow reply. Verify intentional Off survives restart separately in R04. |
| R04 | Root deliberately Off, software restart | LG remains selected, diagnostics identify Off. Re-enable explicitly and verify Home. |
| R05 | Active managed Root after full mains cycle | First Home, release, Back, direction and volume each respond once. Check reader channel and recovery status. No stuck key or duplicate routing. |
| R06 | Signed Root update and supported rollback after other Root cases | Prior version usable, original routing restored, no unresolved transaction. Busy and rejection traces via fixtures, no induced power loss. |
| N01 | Published managed No-root to candidate, existing pairing | Confirm versions and new Engine, one network HOME from Media Player yields one stable popup. Compare with P03 only for matching bytes. |
| N02 | Physical Home from playback and a fresh press after switching apps | Single usable popup, Back returns to source. No stale reopen, stuck key or duplicate. Check emergency Stop and explicit Start. |
| N03 | Live TV with audible sound, then AirPlay with a sender | Open and dismiss Home, start AirPlay. Check tuner audio, focus and prompt dismissal, no background mixing. C3 does not resolve G6-specific evidence. |
| N04 | Paired No-root after standby | Wake and use first Home. Verify relay, popup and release. |
| N05 | Paired No-root after mains cycle | Check cold startup and first Home separately from resume. |
| N06 | Supported Home rollback with candidate Helper | Verify previous usable Home, Stop and LG routing. Reuse P03/P04 only for matching package and state, verify actual update transition separately. |
| N07 | No-root Restore with registered input | LG Home stable, input absent on readback. An uncertain reply must stay unconfirmed across retry. |
| H01 | Private Root Setup on a clean eligible slot with Home Chooser | Check install, Home, updates and boot links. Delete only Setup after approval. Verify Home and updater still work after restart. |
| H02 | Dedicated removal check after H01 and recovery review | Verify loss of actual launcher retires only owned 50/52 links. Check supported full removal separately, LG Home and retained manager. Never delete an existing user installation as a shortcut. |
| H03 | Private standalone No-root on clean compatible slot | Verify Setup, both package IDs, fresh pairing, Start, Home and Stop. Verify packaging and permissions. No transfer from managed pairing. |

### Device-specific evidence

- D01 W17M private recovery callback and legacy interrupted Beta removal require matching Node and state. Use offline evidence for guards. Do not stage a broken installation on C3.
- D02 webOS 5 stock ribbon restoration and webOS 6 WAM79 late popup require matching firmware. Check first and subsequent Home separately.
- D03 C1 slow wake and G6 tuner audio require affected hardware for a claim on those models.
- D04 Standalone webOS 4 without Keymanager3 needs a real installation, pairing persistence across restart, Stop and credential cleanup. Existing factory replay is limited to APIs. A TV without root is separate coverage.

Existing PR fixtures cover intermittent Windows reads, missing optional input, late SAM rejection, interrupted C3 receipt mismatch, uncertain EIM responses and busy rollback. Review full test results. No synthetic fault injection on the project TV. No theme, unrelated HDMI, or phone UI regression on TV because their interaction paths did not change. Run the Android installer check on an emulator. Keep private catalogs outside public acceptance until separately reviewed.

Reconcile each selected ID before the fix batch, preserving blocked dependencies, explicit deferrals and independent untested counts. Owner input only for selection, pairing, physical keys, visual/audio observations and power.
