# v1.41.1 verification ledger

## 2027-01-02 · RC1

[Release PR](https://github.com/Razdva122/clean-your-tv-lg-webos/pull/1421). Compare with v1.41.0. This preliminary inventory records offline observations and prerequisites for the selected build. No build is accepted here.

```cytv-qa
{
  "source": "b512a0d395a21aeb10350b9115574dce2ae42663",
  "plan": {
    "D01": ["Exercise desktop migration, package roles, refusal reasons and localization", []],
    "D02": ["Check Root Setup report and Homebrew version fallback in the packaged UI", []],
    "P01": ["Check original-ID admission, signed archive separation and failure paths with fixtures", []],
    "P02": ["Check both Homebrew catalogs and compare installer package bytes", []],
    "Q01": ["Replay C3 preview, network TV QA and idle CPU tooling offline", []],
    "A01": ["Audit final installers, dual archives, signatures, manifests and package hashes", ["@artifacts"]],
    "A02": ["Upgrade the signed Android installer on an emulator with synthetic saved profiles and check retention", ["@apk"]],
    "R01": ["Verify signed original desktop Root update, cancellation before removal, profile, startup, Home, rollback and forward update", ["@signed", "@original-root"]],
    "N01": ["Verify original managed No-root update from Root SSH, settings, startup, Home, rollback and forward update", ["@signed", "@original-pair"]],
    "H01": ["Verify final Root Setup on clean C3, access check, saved diagnostic, chooser routing and cleanup", ["@final-setup"]],
    "H02": ["Verify final No-root Setup on clean C3, component readback, Home and cleanup", ["@final-setup"]]
  },
  "results": {
    "D01": ["passed", "Combined focused Python run below. Failure reporting does not establish a fix for the original TV reports."],
    "D02": ["passed", "Five channel replies and three packaged chooser cases below."],
    "P01": ["reused", "PR #1426 dual archives, disposable signing keys and simulated SSH. Fixture moved to the dual-input runner after the bare Node invocation failed."],
    "P02": ["passed", "17 reviewed entries. Root Setup is the only changed IPK."],
    "Q01": ["passed", "Focused Python run and Node CPU replay below."],
    "@artifacts": ["unavailable", "No completed v1.41.1 full candidate run or assembled archives yet."],
    "@apk": ["unavailable", "The final signed v1.41.1 APK has not been built."],
    "@signed": ["unavailable", "The original-ID offer requires the signed dual-channel candidate."],
    "@original-root": ["unavailable", "No verified active original managed Root installation available for this transition."],
    "@original-pair": ["unavailable", "No verified original managed Home, Helper and updater set available for this transition."],
    "@final-setup": ["unavailable", "The final candidate catalogs and signed update and rollback evidence required before Setup acceptance are unavailable."],
    "A01": ["blocked", "Needs final workflow artifacts."],
    "A02": ["blocked", "Needs the signed candidate APK."],
    "R01": ["blocked", "Needs the original Root installation and signed offer."],
    "N01": ["blocked", "Needs the original managed No-root installation and signed offer."],
    "H01": ["blocked", "Requires final Setup catalog after signed transition checks."],
    "H02": ["blocked", "Requires final Setup catalog after signed transition checks."]
  }
}
```

Preliminary reconciliation for the plan above covers 11 cases. Four passed, one used existing evidence, six have blocked prerequisites, zero failed, zero deferred and zero independent cases remain untested. Revisit the blocked cases as inputs become available. This is not hardware acceptance.

- D01 and Q01 share one macOS run covering C3 preview, network TV QA, migration, diagnostic context, previous installations, SSH diagnostics, package identities and i18n. 181 passed out of 184 with three skips. The CPU replay passed on Node 23.11.0. No claim about physical input or sustained TV CPU load.
- D02 used the extracted Root Setup 1.0.9 in Chrome with simulated webOS replies. Versions 0.7.3 and 0.8.0, denied metadata, delayed reply and timeout passed. The generic UI suite assumed a different chooser configuration in three cases. With the packaged chooser requirements, lost reply, stale Setup retirement and dropped request storage all passed. Source UI coverage included 13 languages at HD and FHD. The version is informational. Access still depends on the real permission check.
- P01 uses [the compatibility tests and archive rehearsal](https://github.com/Razdva122/clean-your-tv-lg-webos/pull/1426). The six desktop packaging tests passed with the original updater digest fixture in 08a170c2. Final signing and TV rollback remain separate. The proposed standalone Homebrew Root conversion in #1422 is outside this candidate.
- P02 used the [candidate inventory](../../homebrew/catalog-candidate.json). Compared with v1.41.0, Home, Helper, Overlay and No-root Setup are byte-identical. Root Setup SHA-256 is `4b956de74dd23183fa5b056b0943af136661083cb98c148eebe7094a0c25c634`. No new Helper transition. No device action or digest approval is inferred.
- Target for Setup is the project OLED55C3RLA. Firmware, remote, build and actual observations must be recorded at acceptance. No TV access for this preliminary pass. Keep protective removal records intact.
