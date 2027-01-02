# v1.41.1 verification ledger

## 2027-01-02 · RC1

[Release PR](https://github.com/Razdva122/clean-your-tv-lg-webos/pull/1421). Compare with v1.41.0. This preliminary inventory records offline observations and prerequisites for the selected build. The inventory below tracks current results. The initial reconciliation is preserved below it.

```cytv-qa
{
  "source": "7ad3788744b0b42ffb5677d765b91a9d166caf1f",
  "plan": {
    "D01": [
      "Exercise desktop migration, package roles, refusal reasons and localization",
      []
    ],
    "D02": [
      "Check Root Setup report and Homebrew version fallback in the packaged UI",
      []
    ],
    "P01": [
      "Check original-ID admission, signed archive separation and failure paths with fixtures",
      []
    ],
    "P02": [
      "Check both Homebrew catalogs and compare installer package bytes",
      []
    ],
    "Q01": [
      "Replay C3 preview, network TV QA and idle CPU tooling offline",
      []
    ],
    "A01": [
      "Audit final installers, dual archives, signatures, manifests and package hashes",
      [
        "@artifacts"
      ]
    ],
    "A02": [
      "Upgrade the signed Android installer on an emulator with synthetic saved profiles and check retention",
      [
        "@apk"
      ]
    ],
    "R01": [
      "Verify signed original desktop Root update, cancellation before removal, profile, startup, Home, rollback and forward update",
      [
        "@signed",
        "@original-root"
      ]
    ],
    "N01": [
      "Verify original managed No-root update from Root SSH, settings, startup, Home, rollback and forward update",
      [
        "@signed",
        "@original-pair"
      ]
    ],
    "H01": [
      "Verify final Root Setup on clean C3, access check, saved diagnostic, chooser routing and cleanup",
      [
        "@final-setup"
      ]
    ],
    "H02": [
      "Verify final No-root Setup on clean C3, component readback, Home and cleanup",
      [
        "@final-setup"
      ]
    ],
    "B01": [
      "Check the packaged Root reader command and signed Root variants",
      [
        "@artifacts"
      ]
    ],
    "B02": [
      "Verify the live Homebrew Root 0.34.3 reader conversion and settings through OTA and rollback",
      [
        "@homebrew-root"
      ]
    ]
  },
  "results": {
    "D01": [
      "passed",
      "Combined focused Python run below. Failure reporting does not establish a fix for the original TV reports."
    ],
    "D02": [
      "passed",
      "Five channel replies and three packaged chooser cases below."
    ],
    "P01": [
      "reused",
      "PR #1426 dual archives, disposable signing keys and simulated SSH. Fixture moved to the dual-input runner after the bare Node invocation failed."
    ],
    "P02": [
      "passed",
      "17 reviewed entries. Root Setup is the only changed IPK."
    ],
    "Q01": [
      "passed",
      "Focused Python run and Node CPU replay below."
    ],
    "@artifacts": [
      "unavailable",
      "The RC1 CLI lacks #1422. RC2 required for the packaged command and final inventory."
    ],
    "@apk": [
      "unavailable",
      "The Android payload includes the host source. RC2 package comparison required."
    ],
    "@signed": [
      "unavailable",
      "The private signer admits only the clean generation 2 payload from this CLI. No protected generation 1 offer for the original installations."
    ],
    "@original-root": [
      "unavailable",
      "No verified active original managed Root installation available for this transition."
    ],
    "@original-pair": [
      "unavailable",
      "No verified original managed Home, Helper and updater set available for this transition."
    ],
    "@final-setup": [
      "unavailable",
      "Final catalogs verified. Exact-run signed update and rollback prerequisite for full Setup acceptance remains unconfirmed. RC6 evidence covers unchanged package behavior only."
    ],
    "A01": [
      "blocked",
      "Requires the replacement artifacts. Keep RC1 results below for comparison."
    ],
    "A02": [
      "blocked",
      "Requires the replacement artifacts. Keep RC1 results below for comparison."
    ],
    "R01": [
      "blocked",
      "Needs the original Root installation and signed offer."
    ],
    "N01": [
      "blocked",
      "Needs the original managed No-root installation and signed offer."
    ],
    "H01": [
      "blocked",
      "Access and cleanup passed. Healthy Homebrew did not expose Save diagnostic. No complete exact-run transition evidence. See limited C3 observations below."
    ],
    "H02": [
      "blocked",
      "All four IPKs match RC6. Reuse its observed Setup behavior. The final acceptance prerequisite remains open."
    ],
    "@homebrew-root": [
      "unavailable",
      "Setup 1.0.7 cannot admit the ten verified absence receipts on C3. No eligible installed baseline."
    ],
    "B01": [
      "blocked",
      "Requires the replacement artifacts. Keep RC1 results below for comparison."
    ],
    "B02": [
      "blocked",
      "No eligible Homebrew Root 0.34.3 installation. See admission evidence below."
    ]
  }
}
```

Preliminary reconciliation for the plan above covers 11 cases. Four passed, one used existing evidence, six have blocked prerequisites, zero failed, zero deferred and zero independent cases remain untested. Revisit the blocked cases as inputs become available. This is not hardware acceptance.

- D01 and Q01 share one macOS run covering C3 preview, network TV QA, migration, diagnostic context, previous installations, SSH diagnostics, package identities and i18n. 181 passed out of 184 with three skips. The CPU replay passed on Node 23.11.0. No claim about physical input or sustained TV CPU load.
- D02 used the extracted Root Setup 1.0.9 in Chrome with simulated webOS replies. Versions 0.7.3 and 0.8.0, denied metadata, delayed reply and timeout passed. The generic UI suite assumed a different chooser configuration in three cases. With the packaged chooser requirements, lost reply, stale Setup retirement and dropped request storage all passed. Source UI coverage included 13 languages at HD and FHD. The version is informational. Access still depends on the real permission check.
- P01 uses [the compatibility tests and archive rehearsal](https://github.com/Razdva122/clean-your-tv-lg-webos/pull/1426). The six desktop packaging tests passed with the original updater digest fixture in 08a170c2. Final signing and TV rollback remain separate. The proposed standalone Homebrew Root conversion in #1422 is outside this candidate.
- P02 used the [candidate inventory](../../homebrew/catalog-candidate.json). Compared with v1.41.0, Home, Helper, Overlay and No-root Setup are byte-identical. Root Setup SHA-256 is `4b956de74dd23183fa5b056b0943af136661083cb98c148eebe7094a0c25c634`. No new Helper transition. No device action or digest approval is inferred.
- Target for Setup is the project OLED55C3RLA. Firmware, remote, build and actual observations must be recorded at acceptance. No TV access for this preliminary pass. Keep protective removal records intact.

## 2027-01-02 · RC1 artifact and device follow-up

Selected [53301989075 attempt 1](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/53301989075), source `37a0f121c37b40432e52b7668e93cf2dec9108cd`, pin `7d6212f7`. All times UTC. This session selected changed inputs and outstanding cases only.

### A01 and A02

- 14:00–15:09. GitHub SHA-256 verified before extraction for all 14 selected artifacts. A transfer reset interrupted the ARM64 CLI. Verified the complete reassembled download after retry. The ARM64 receipt matched the CLI, desktop and 212 catalog files. All five No-root component files matched in each installer. Both Homebrew catalogs, all 17 pins, five packages and source passed in the exact build checkout. The catalog checker correctly rejected the later pin commit as the build source.
- 15:09. Dual archive round trip passed using the final ARM64 CLI and original System payload, including original supervisor digest and generation 1 signing with disposable fixture keys.
- [Private signing 53315341532](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/53315341532), 15:09:21–15:10:28. Publication and maintenance skipped. Signed archive SHA-256 `90e3455eaeef020dac0d4ca1262be51b19c9a22a7c3c8c16f1cef45de7dd0b3c`. By 15:14 the trusted verifier confirmed bootstrap signature, exact provenance, both editions and both resolutions. All nine binary assets matched [RC6](qa-1.41.0.md#rc6-focused-c3-qa-on-2027-01-02-utc) byte for byte. The catalog matches after excluding release notes and tag references. No new signed transaction or downgrade was performed.
- 14:28–14:29. Reused the [CI fresh smoke](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/53301989075/job/165071926275). On an empty Google APIs API 35 ARM64 userdebug emulator, Android 15 AE3A.240806.043/12960925, verified pinned certificate on both 0.32.0 code 71 and 0.32.1 code 72. Seeded synthetic profile, key, preference and pending operation. Force-stopped before in-place upgrade. State, pending refusal, no replay, both editions, Python bridge and interrupted extraction checks passed. Test APK SHA-256 `e16dc4dbaa30aac40fed53a10e5e6d7f9772d0c1de46db150460b0e6c891311f`. Emulator stopped. No real phone or personal profiles.

| Installer artifact | Files | SHA-256 |
| --- | ---: | --- |
| cytv-android-arm64 | 718 | `a255baa7cd5609097878c3d98345a8fa7aaa16d5071d5b0111879a48e8d8c56a` |
| cytv-linux-x64-desktop | 718 | `5b914e6208744418e6151ccf7ea992a8b88274f62a04ad161b94464e34045490` |
| cytv-linux-x64 | 718 | `4217f1bd8fcb0a4233183d2099ae7150a721d4a5d59f2e3d868c9e5b884c58d6` |
| cytv-macos-arm64-desktop | 718 | `dc1b56107e80097d190f2bf5a004e7c568fbeccf27fa9461d2a6f28117b589d7` |
| cytv-macos-arm64 | 718 | `574214093c2fc486ac2da70b6a441ce9ecb94efaaff994d74692671aa9af8a4b` |
| cytv-macos-x64-desktop | 718 | `ccf1e5de17dd8a7bdbdbd5cd175a9e35bf3b4207f58e9d46c51455ab7546e965` |
| cytv-macos-x64 | 718 | `54c30e88298f36b8c2f64fd10a35294c43433d55fcf16eddb0ce1d3ff5de1107` |
| cytv-windows-x64-desktop | 720 | `996a704b10955e70eb6d099baa2374b63543a2689a346f17110e422e56eff9b8` |
| cytv-windows-x64 | 720 | `4126cd16e97eb66ea794d4e2cbee2192989059cdde7103e436033ef6bc620aa8` |

### C3 focused checks and reconciliation

- Project OLED55C3RLA, 43.21.71, SDK 11.2.0, macOS ARM64, pinned Root SSH and paired network remote. No physical input. At 14:02 and again at 15:11 the TV had no CYTV applications. Transient SSH and SSAP timeouts cleared after reconnecting and a directed wake. Verified matching identity, idle profiles, completed private removal, stock LG Home, inactive Chooser and absent startup hooks.
- R01 and N01 require actual original managed installations and a protected matching offer. Neither installation exists on this C3. The private clean CLI signer requires clean_pair_qa and only signs generation 2. A signed original offer cannot be inferred from the archive fixture. No ownership override, receipt changes or substitute update.
- H01, 15:14–15:17. Only Root Setup changed among the five IPKs. Verified the explicit LG Home default after a local probe initially expected a null default. The pinned 1.0.9 installer returned installed status 30. All eight on-screen checks passed with Homebrew Channel 0.8.0. Verified installed app.js, diagnostics.js and setup.html hashes against the IPK. Access was granted, so the error report action was absent. The SSH metadata read returned 0.8.0. A separate Chrome replay using the packaged UI, observed ID and version and a simulated access denial saved 0.8.0 and retained the error. This does not establish app-context permission or report saving after a real denial on the TV.
- Removed only the test Setup tile (status 31). Confirmed LG Home in foreground, no CYTV apps or startup hooks, unchanged verified removal and inactive Chooser. Restored the original input. Retained the existing RC6 Chooser routing and H02 No-root evidence for unchanged components. No new full installation, external review, physical control, standby or power cycle claimed.
- [Original plan](#2027-01-02--rc1) and current results above. 11 selected, six passed, one reused, four blocked, zero failed, zero deferred and zero independent untested. R01, N01, H01 and H02 remain open for final acceptance. The prior signed No-root transition covered identical component bytes. Do not represent it as a new RC1 run or infer approval of this catalog.

### 2027-01-02 · RC1 follow-up and next candidate preflight

- 16:17 UTC handoff. R01/N01 could not start on the project OLED55C3RLA, 43.21.71, SDK 11.2.0, macOS ARM64, pinned Root SSH. No remote input. Readback confirmed no CYTV apps or startup hooks and idle profiles. The matching verified-clean completion records ten package absences and successful private cleanup. Both stock v1.38.3 validators refused those receipt keys offline. No records changed, applications installed or settings migrated. The private generation 1 proposal [#1435](https://github.com/Razdva122/clean-your-tv-lg-webos/pull/1435) is separate from Homebrew Root OTA.
- 16:24–16:26 UTC. The clean Helper preflight rejected the stale release field. All five No-root IPKs matched the published v1.41.0 inventory by SHA-256. With the proposed updated compatibility record both rollback IPKs and the candidate Helper archive passed verify_baseline. This only reuses compatibility. H01/H02 still lack exact-build transaction acceptance. The RC1 tally above is unchanged.
- 16:27 UTC. [#1422](https://github.com/Razdva122/clean-your-tv-lg-webos/pull/1422) is missing from RC1. Local integration passed 22 reader tests and CLI help. Its catalog validator accepted both actual RC1 Root variants, infrastructure and Engine 2.0.5. Engine 2.0.6 from #1435 falls outside this binding. Setup 1.0.7 previously refused the expanded removal record. Live conversion of an original Homebrew Root 0.34.3 installation, activation, settings and rollback remain unverified. No conversion was attempted on an empty TV.

### RC2 selection · 2027-01-02

16:27 UTC. Added #1422. Keep Engine 2.0.5 and exclude the incompatible experimental #1435. Retire RC1 because the packaged CLI changed. Reuse D01, D02, P01, P02 and Q01 for unchanged behavior. Recheck A01, compare A02 inputs, verify B01 and retain all five device dependencies. Before dispatch 13 selected, four passed, one reused, eight blocked, zero failed, deferred or independently untested. The earlier totals describe RC1 only.
