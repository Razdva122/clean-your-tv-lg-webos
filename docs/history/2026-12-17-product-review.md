# Home and installer product review, 17 December 2026

**Decision.** Make setup failures easier to act on and make arranging Home
less repetitive in both editions. Keep existing Home routing, emergency exit,
firmware admission and removal confirmations. This development branch makes
no release or device compatibility claim.

## Why people open issues

The [30-day creation window](https://github.com/Razdva122/clean-your-tv-lg-webos/issues?q=is%3Aissue%20created%3A2026-11-17..2026-12-16)
covers 17 November through 16 December inclusive, UTC. There were 86 distinct
issue numbers, including 65 open and 21 closed when reviewed. Pull requests
were excluded. These counts measure conversations. Several can concern the
same TV or operation. They cannot establish the probability of failure per
installation. Time coverage was 0/86, with active minutes and waiting time
unknown.

I used the [support review script](../development/INSTALLER-DIAGNOSTICS.md#find-recurring-symptoms-before-requesting-more-reports)
on titles and the structured fields it consumes. For a fresh export, run
`gh issue list --state all --limit 1000 --search 'created:2026-11-17..2026-12-16' --json number,title,body,state | .venv-cytv/bin/python -m scripts.support_review`.
The first pass gave 25 Home title matches and 15 cases requiring manual
classification. Its output groups titles, phases and reported reasons separately.

The following manual pass uses one primary problem per thread, considering
the body and follow-up comments. It separates four project device cases and
one internal task. A later working sign-in takes precedence over an old SSH
title. A pending removal blocking progress takes precedence over an earlier
install failure. A specific visible symptom takes precedence over an unrelated
saved operation. Counts include resolved symptoms in the period.

| Primary topic | Total | Open | Issue numbers |
| --- | ---: | ---: | --- |
| Home, Helper, startup, standby and foreground input | 27 | 22 | #1121, #1092, #1089, #1078, #1036, #1035, #1034, #1033, #994, #983, #971, #970, #965, #954, #949, #923, #825, #818, #813, #810, #741, #720, #715, #710, #702, #687, #686 |
| Removal, retained operations, recovery and update interruption | 17 | 12 | #1105, #1069, #1055, #1031, #985, #950, #946, #925, #909, #896, #892, #875, #863, #841, #830, #791, #692 |
| Installation, build, compatibility checks and deployment | 16 | 14 | #1090, #1072, #1016, #964, #897, #895, #878, #859, #854, #799, #798, #795, #770, #740, #739, #722 |
| Home display, app inventory, themes and screensaver | 10 | 6 | #1131, #1084, #1079, #917, #908, #902, #898, #829, #828, #766 |
| Key Server, SSH, pairing and Developer Mode renewal | 4 | 3 | #918, #779, #778, #748 |
| Questions, requests, submissions and inconclusive results | 7 | 5 | #997, #922, #910, #797, #792, #713, #712 |
| Project QA and internal follow-up | 5 | 3 | #1096, #1041, #1002, #1000, #999 |

Three distinctions matter for prioritization.

- **Home has several failure modes.** The expected destination after Back,
  a TV waking from standby and missing focus after launching an app require
  separate observations. For examples see [#1034](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/1034),
  [#923](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/923) and
  [#954](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/954).
  The next device work should distinguish correct foreground app, usable
  remote input and preserved routing after wake. A successful package check
  cannot establish any of these.
- **The failed step can change.** In [#854](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/854),
  [#878](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/878) and
  [#964](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/964),
  later Doctor evidence shows a successful login and a requirements or Home
  interface check. An installer that shows the current step, code and next
  action should reduce repeated sign-in attempts.
- **A saved operation can obscure the user's actual problem.** The title of
  [#1131](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/1131)
  describes recovery, but the owner confirmed a quarter-screen Home. The
  [app list report](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/766)
  concerns stale discovery. It does not establish a catalog overflow on that TV.

## Alternatives and product choice

| Alternative and documented behavior | Inferred user priority | Decision for Clean Your TV |
| --- | --- | --- |
| [LG startup settings](https://www.lg.com/us/support/help-library/how-to-set-the-startup-screen-on-your-lg-tv-CT10000018-20155412183664) offer Home or the last input on supported sets. | Predictable power-on behavior | Keep startup and recovery independent from cosmetic edits. |
| [webOS Launcher](https://github.com/partridgeworks/webos-launcher) separates apps and inputs and offers a bundled catalog on webOS 6. | A short route to a known source without root | Keep one ordered grid. Let users filter inputs or recover hidden tiles when arranging it. |
| [Aurora](https://github.com/WafflingNinja/aurora-webos) offers a rooted carousel and refreshes the app list at boot. | Fast access to real apps and inputs | Preserve chosen tiles through partial inventory updates and add several in one visit. |
| [Home Chooser](https://github.com/webosbrew/home-chooser) selects a launcher on rooted TVs and restores LG Home when the selected launcher is removed. | Reversible Home control | Preserve the existing integration boundary and show evidence for each recovery step. |
| [webOS Dev Manager](https://github.com/webosbrew/dev-manager-desktop) supports graphical device setup, app installation and scheduled Developer Mode renewal. | Less manual device administration | Explain the exact point of failure and let the owner find evidence without exporting a log. |

If other launchers add filters, users still benefit from preserving a layout
through discovery failures. If device managers improve sign-in, a verified
handoff to recovery still matters. These are product hypotheses. No market
share, revenue estimates or claims about competitors' future releases are
assumed.

## Implemented scope

| ID | Change | Observable check |
| --- | --- | --- |
| UI1 | Desktop check summary and active step | Running, passed and unverified checks stay distinct. |
| UI2 | Selectable failure code and highlighted guidance | A known connection error has a clear next action. Recovery keeps its own instructions. |
| UI3 | Remote focus, item position and row state in Add app | Focus remains visible in a long list, distinct from a selection mark. |
| FIX1 | Classify unreadable Developer Mode credentials locally | A damaged key yields `ssh-key-file`, leaves the file intact and avoids network retries. |
| FIX2 | Finish an interrupted first Developer Mode login during No-root removal | Interactive desktop/CLI recovery checks the same saved TV key first. Changed identity, other operations and read-only checks cannot request a replacement credential. |
| FIX3 | Protect Home tiles when discovery fills the catalog | A page of 200 discoveries preserves pinned and hidden entries. A confirmed removal still prunes the tile. |
| CODE1 | Index app IDs and read HDMI inputs once per layout operation | Keys such as `constructor` work, and batch validation uses one input snapshot. |
| CODE2 | Commit layout and catalog together after storage readback | Ignored or rejected writes cannot expose a partial in-memory result. Existing layout schema stays intact. |
| CODE3 | Separate inventory reply validation from transport retries | Only matching Root tokens allow unchanged replies. Confirmation uses raw IDs before display filtering. |
| USER1 | Filter All, Hidden and HDMI inputs | Switching filters keeps marks and restores the position for each filter. |
| USER2 | Add multiple apps and inputs in selection order | One confirmation writes once. Back discards all marks. Single selection stays the default. |
| USER3 | Find in desktop Details | Literal, case-insensitive search cycles in both directions. The exported report is unchanged. |

These fixes address failure paths reproduced in local fixtures. They do not
establish the cause of an individual owner report or resolve the broader Home
routing backlog. No new endpoint, telemetry, stored preference or permission
was added. The original saved profile owns the credential and removal record.
Android uses a separate connector.

## Development evidence

A Node comparison used the integration baseline `35da3db8` and the working
tree. The same fixture restored two hidden apps and pinned one HDMI input.
The counts cover layout mutations only. Both variants restored the same four
tiles on reopening. Then a partial inventory supplied 200 different apps
without proof of removal.

| Observation | Three single additions on baseline | One selection on this branch |
| --- | ---: | ---: |
| Writes to the layout key | 3 | 1 |
| Input snapshot reads during the additions | 6 | 1 |
| Tiles remaining after the partial response | 1 of 4 | 4 of 4 |

The [layout tests](../../tests/apps/partial-inventory.cjs) cover the limit,
failed writes and the single-snapshot batch. The [browser checks](../../tests/themes/add-tile-ui.cjs)
exercise both editions, including keyboard, pointer, Back and retry. The
[inventory tests](../../tests/themes/app-inventory-refresh-ui.cjs) cover
offline fallback and selection changes during refresh.
The [desktop checks](../../tests/cytv/test_gui.py) use Qt offscreen. The
[SSH handshake test](../../tests/cytv/test_ssh_loopback.py) uses a local
socket pair and synthetic credentials. It rejects a changed host key before
contacting Key Server and checks partial authentication both before and after
a client key write.

Local checks on macOS, using Python 3.14 and Node 23, included the following.

- `scripts/test.sh installer` exited successfully. Its main Python suite ran
  2,281 tests including 17 skips. Focused Qt and SSH tests covered the final
  edits made while the broader suite ran. The Android bridge suite passed
  33 tests. The new pinned login path is specific to the built-in desktop
  and CLI transport.
- `scripts/test.sh ui` passed with local receiver sockets available. The final
  compiled TV web build passed the four legacy browser profiles and geometry
  checks for one through eight columns. Running the legacy probe directly
  against uncompiled sources had omitted polyfills and CSS prefixes.
- App management, picker refresh, Channel, Liquid Glass and localization
  checks passed in browser simulations. The locale check covered 14 TV
  languages. Qt checks covered 13 desktop languages.
- The edited JavaScript and CSS passed Prettier. The repository-wide check
  flagged six unchanged files in the No-root prototype, Root Ribbon, Root
  updates and the generation 2 browser fixture.

No physical TV, Magic Remote or device firmware was involved. Browser and
local socket results cannot verify button routing, wake, audio, software
restart or a complete removal on a TV.

## How to measure the next release

1. Compare equal 30-day windows after publication. Count distinct operations
   with a second support request for the failed step, per installer report
   with a known version. Keep unknown versions and project QA separate.
2. Count interrupted removals with a subsequent verified completion on the
   original profile. Track blocked identity changes separately. Any acceptance
   of a different TV identity is a release blocker.
3. In a supervised remote test, restore two hidden apps and pin one HDMI
   source. Measure picker openings, confirmations, incorrect tiles and
   cancellations. The new flow needs one visit and one save instead of three
   single additions. Compare elapsed time before claiming a speed improvement.

Use existing reports and supervised tests. No background collection is needed.
