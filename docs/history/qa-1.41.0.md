# v1.41.0 RC1 verification

[Release draft #1377](https://github.com/Razdva122/clean-your-tv-lg-webos/pull/1377) · [Inventory](../../release-plan.json) · [Notes](../RELEASE-1.41.0.md) · [Catalog pins](../../homebrew/catalog-candidate.json)

Handoff 2027-01-01 11:23:36 UTC. Product cutoff cf0940d6. Offline preparation only. No TV access, signed matrix, physical acceptance, public feed change or publication. This ledger tracks preliminary and final cases separately. Complete independent forward checks before rollback or removal.

## Preliminary pass on 2027-01-01 UTC

- 11:23–11:26. Collected 18 PRs and 13 distinct issues. The original delivery paths in #1388 and #1390 were superseded. No firmware-specific acceptance inferred. Selected versioned inputs 8a988e0e. README matches protected policy 76f1fc28. Four README, ten input, five ledger and two Guardian shutdown checks passed.
- 11:26–11:27. Matched the v1.40.0 ZIP to GitHub SHA-256 `4e97c57d11aad4133c283b131400e84ba3c43d0a1fb883205e0fd5f176aca676`. Verified Home 1.30.0 and Helper 0.11.32 against the previous accepted plan and package identities. Signed Engine 2.0.4 verified. Engine 1.2.33 digest `03a115134db54ecb7abbb34645627b74a9d5c1b369729382d8a0964307938f78` and 2.0.5 digest `da80ef4c477b0922215f900a8161006e7463a887d1ec2ab03e1ee692aeb16b9a` passed the transition check.
- 11:26–11:28. Built clean Desktop payload and both Setup packages. Five archive tests passed. Root Setup audit failed looking for ribbon-companion. The independent generation 2 reference matched Setup and Desktop. The No-root transition check and both catalogs passed with 17 reviewed entries. FHD Home, Overlay and Helper matched Desktop byte for byte. Offline pair migration and triple update restored state at both resolutions. Helper canonical archive SHA-256 `ed2c410c6861b2fbfbcfbb4421fea31968c751638ff6c47fa2036797cec329d6`. These hashes do not approve the TV transition.
- 11:28–11:29. At 3ec112d9 all seven synthetic remote sequences and 25 bootstrap checks passed. The signed workspace fixture aborted before installation. Isolated reproduction exposed a missing expected_split argument on HostProduct.inspect. The Root Setup audit also omitted the split flag used by the production validator. Both findings concern test adapters.

## Original case plan and current status

The new window routing changes startup, focus and emergency handling. Adding a third package changes installation, identity checks, rollback and the updater. Include the two requested C3 observations in their matching sessions. Unchanged theme content and unrelated hardware are outside this pass. Device evidence must include the artifact, platform, model, firmware, remote, state, expected and actual behavior and recovery outcome.

Initial reconciliation before corrections: 25 selected, 4 passed, 2 failed, 0 reused, 19 blocked, 0 deferred, 0 independent untested. Device and signed artifact cases remain outstanding.

### Test corrections and reconciliation

11:29:51–11:30:20 UTC. The first ledger check required P03 and P04. At edd94190 the two test adapters now use the same split checks as production. Root Setup 1.0.8 passed on the unchanged package, including authorization and original rollback cache. The mandatory workspace gate passed all seven synthetic remote sequences, 25 bootstrap checks and signed fixture update, offline rollback, removal and Root reinstall. No product or package bytes changed.

25 selected, 6 preliminary passes, 0 current failures, 0 reused, 19 blocked, 0 deferred, 0 independent untested. No final acceptance. The device compatibility record remains at the last release pending P07–P09. Run the required pre-dispatch checks again against the eventual committed compatibility input.

```cytv-qa
{
  "source": "edd94190a1cec6e766e3d4e4f08770c5ef988739",
  "plan": {
    "P01": [
      "Check published package identities and authenticated Engine transition",
      []
    ],
    "P02": [
      "Verify both Homebrew catalogs and all five packages against Desktop and the independent reference",
      []
    ],
    "P03": [
      "Verify Setup Root Home companion and rollback cache with clean-root.py",
      []
    ],
    "P04": [
      "Exercise signed offline transition, reservation and rollback with the candidate workspace",
      []
    ],
    "P05": [
      "Exercise both resolutions of pair migration and triple update with offline state restoration",
      []
    ],
    "P06": [
      "Check README, release inputs, QA inventory and Guardian shutdown with and without remote loss",
      []
    ],
    "P07": [
      "Verify current C3 state and recovery readiness before staging the published pair",
      [
        "@c3"
      ]
    ],
    "P08": [
      "Use published Home with replacement Helper, check static files, pairing, Start, network Home, Stop and LG routing",
      [
        "P07"
      ]
    ],
    "P09": [
      "Restore the original Helper, verify baseline and record actual compatibility against the candidate archive",
      [
        "P08"
      ]
    ],
    "A01": [
      "Audit pinned full artifacts, signing, provenance, both resolutions, all hashes and recovery inventories",
      [
        "@build"
      ]
    ],
    "A02": [
      "Verify signed Android upgrade and preserved private profiles on emulator",
      [
        "A01"
      ]
    ],
    "A03": [
      "Frozen Desktop install conflict, empty-directory reinstall, identity recovery and interrupted Root Beta uploads",
      [
        "A01"
      ]
    ],
    "N01": [
      "Signed No-root migration with compatible supervisor, Engine, profile and Helper pairing",
      [
        "A01",
        "P09",
        "@feed"
      ]
    ],
    "N02": [
      "Check CARD startup, Ribbon focus over player, Back, settings, emergency Stop and Start",
      [
        "N01",
        "@physical"
      ]
    ],
    "N03": [
      "Standby and wake with visible Overlay over LG, verify no second launch and input ownership",
      [
        "N01"
      ]
    ],
    "N04": [
      "Signed rollback and original two-package routing after forward checks",
      [
        "N01"
      ]
    ],
    "N05": [
      "Developer Mode guided conversion, explicit rejection recovery and no resubmission on unknown result",
      [
        "A01",
        "@devmode"
      ]
    ],
    "N06": [
      "Desktop Restore, LG routing and verified removal, then recheck idle profiles",
      [
        "A01",
        "@c3"
      ]
    ],
    "R02": [
      "Desktop native Root install, CARD startup, Ribbon, Back, emergency LG and verified recovery",
      [
        "A01",
        "@c3"
      ]
    ],
    "C3-ROOT-1189": [
      "Measure seven Root Preview registrations and dismissals after Back and OK during R02 before removal",
      [
        "R02"
      ]
    ],
    "R03": [
      "Standby and wake, physical Home, Back and stock fallback",
      [
        "R02",
        "@physical"
      ]
    ],
    "R05": [
      "Arm #1227 Guardian and input-wait capture before mains restart, observe before first input, then Home and Back",
      [
        "R02",
        "@ac"
      ]
    ],
    "R06": [
      "C1 compositor lease, startup and idle CARD, Home Overlay and emergency release",
      [
        "A01",
        "@c1"
      ]
    ],
    "H01": [
      "Root Setup admission, generation 2 Chooser, LG interlock, signed update and rollback",
      [
        "A01",
        "@c3",
        "@feed"
      ]
    ],
    "H02": [
      "No-root Setup three-component installation, icon and version checks, missing Overlay repair and removal",
      [
        "A01",
        "@c3"
      ]
    ]
  },
  "results": {
    "P01": [
      "passed",
      "Published and candidate hashes below"
    ],
    "P02": [
      "passed",
      "17 reviewed files, reference comparison and archive checks below"
    ],
    "P03": [
      "passed",
      "Root Setup audit repeated on the same bytes with the correct split contract"
    ],
    "P04": [
      "passed",
      "Signed fixture transition, offline rollback, removal and Root reinstall at edd94190"
    ],
    "P05": [
      "passed",
      "pair-ota.py and schema 2 comparison below"
    ],
    "P06": [
      "passed",
      "Policy and focused gates below"
    ],
    "P07": [
      "blocked",
      "Requires @c3"
    ],
    "P08": [
      "blocked",
      "Requires P07"
    ],
    "P09": [
      "blocked",
      "Requires P08"
    ],
    "A01": [
      "blocked",
      "Requires @build"
    ],
    "A02": [
      "blocked",
      "Requires A01"
    ],
    "A03": [
      "blocked",
      "Requires A01"
    ],
    "N01": [
      "blocked",
      "Requires A01 P09 @feed"
    ],
    "N02": [
      "blocked",
      "Requires N01 @physical"
    ],
    "N03": [
      "blocked",
      "Requires N01"
    ],
    "N04": [
      "blocked",
      "Requires N01"
    ],
    "N05": [
      "blocked",
      "Requires A01 @devmode"
    ],
    "N06": [
      "blocked",
      "Requires A01 @c3"
    ],
    "R02": [
      "blocked",
      "Requires A01 @c3"
    ],
    "C3-ROOT-1189": [
      "blocked",
      "Requires R02"
    ],
    "R03": [
      "blocked",
      "Requires R02 @physical"
    ],
    "R05": [
      "blocked",
      "Requires R02 @ac"
    ],
    "R06": [
      "blocked",
      "Requires A01 @c1"
    ],
    "H01": [
      "blocked",
      "Requires A01 @c3 @feed"
    ],
    "H02": [
      "blocked",
      "Requires A01 @c3"
    ],
    "@c3": [
      "unavailable",
      "Maintainer requested offline preparation only. No C3 access."
    ],
    "@build": [
      "unavailable",
      "Full RC waits for the TV Helper baseline. No signed run selected."
    ],
    "@feed": [
      "unavailable",
      "No reviewed signed candidate feed yet."
    ],
    "@physical": [
      "unavailable",
      "No physical input session in offline scope."
    ],
    "@ac": [
      "unavailable",
      "No authorized mains cycle in offline scope."
    ],
    "@devmode": [
      "unavailable",
      "No device operations in offline scope."
    ],
    "@c1": [
      "unavailable",
      "No C1 device session in offline scope."
    ]
  }
}
```
