# Root runtime and Home checks on three offline firmware images

Development evidence for [PR #1076](https://github.com/Razdva122/clean-your-tv-lg-webos/pull/1076),
with the Root changes through `360042f3` integrated with `release/next` at
`57afc4dc`.
The host ran macOS, with QEMU ARM 7.2.22 in a disposable Linux container.
No television was connected. Remote type and live webOS settings are unknown.

## Factory observations

| Image | Stock Node | Packaged service tests | Host admission replay |
| --- | --- | --- | --- |
| [W17P 06.10.50](../development/TV-DEVELOPMENT.md#w17p-root-beta-package-completion), 43UJ635V-ZF reference | 0.12.2 | Passed with compiled services | Known appinstalld fingerprint. Fresh setup stops before confirmation or upload. No keyFilters in the base layer. |
| [W21O 03.53.45](2026-12-08-issue1031-root-home-readback.md), OLED55C16LA reference | 8.12.0 | Passed with standard services | All 15 file references resolve. The native Home header check accepted the factory ARM32 executable. |
| W22O 43.21.94, HE_DTV_W22O_AFABATPU, exact model unconfirmed | 20.12.2 | Passed with standard services | 19 well-formed references, none of those JS files in the factory tree. Home is a Flutter app. The native Home probe returned `native-home-unavailable`. |

For this replay we supplied the factory base layer as a configd response and
used synthetic system identity fields. We used the SquashFS file listing,
C1 shell and Home headers, and absence of the native executable on W22O
to model the read-only SSH probe. W22O also lacks the required embedded
compositor executable. Live overlays, System Profile availability and the
actual Home backend remain unknown. No firmware allowlist was added.

## Reproduction

Follow the [offline workflow](../development/TV-DEVELOPMENT.md#reproduce-firmware-dependent-bugs-offline).
Use the stock loader, libraries, Node, frameworks and jsservicelauncher.
The W22O extraction used the local memory-bounded build of epk2extract
based on `a0ccd8a4`. SHA-256 values identify the inputs, without claiming
new signature validation.

| Image | EPK SHA-256 | usr/bin/node SHA-256 |
| --- | --- | --- |
| W17P | `ae17c8c7b73a8eb3df1416f83fc765e272f3c469fae2701bb227431c09a63830` | `6de9359a41f42826498f89895fa4f7079d61e5ef46abce625e6aa06e467835bd` |
| W21O | `a015e1686121e59c0bed3a5aa76e6e17ffca274bd1afcca21ef4940ea8a71391` | `1b00bbcfa0e7ffebbf5cd92f29344812fabc7570aedbfbf7883c385aa61ab557` |
| W22O | `eb322443975a7e37af2c990e7be93617825d15d16776b4f80365e6c99eb00d26` | `34ecc9ecb846832118afef071f998319ba6ca27cd67fa2e0d1071aaeddcf11d2` |

Stage new private directories outside the checkout after installing build
dependencies. Each includes a temporary TLS test key. Discard these directories
afterward and keep them out of release artifacts.

```sh
.venv-cytv/bin/python tests/root-node-compat.py --node012 --stage "$scratch/node012"
.venv-cytv/bin/python tests/root-node-compat.py --baseline --stage "$scratch/standard"
```

Inside the unprivileged container with external networking disabled, use
read-only mounts and a disposable executable temporary directory.

```sh
sh tests/root-node-firmware.sh "$w17" "$scratch/node012"
sh tests/root-node-firmware.sh "$w21" "$scratch/standard"
sh tests/root-node-firmware.sh "$w22" "$scratch/standard"
```

All three stock runtimes imported webos-service, palmbus and pmloglib.
The test exercised startup logging, 30 generated scripts, signed fixture
acceptance and rejection, local HTTPS failures, Python launcher integrity,
recovery, caller checks, updater dispatch, screensaver registration and
the audio operation lock. Service calls and device processes were modeled.
The original fixture expected boot to be the second child process. The
screensaver status read runs first, so the test now checks the exact boot
command and argument at dispatch.

## Build and limits

The final development payload passed embedded verification for 642 members,
including eight Root 0.30.0 packages across two runtimes, two resolutions
and two routing families. The firmware runs used the 1080p System Profile
test bundles. After the recovery menu change and Home Chooser integration
we compared the final service files and staged Node scripts byte for byte with the tested copies. They
matched. The menu was tested separately on the host.

After integration, 247 installer and 77 deployment tests passed. A simulated
SSH run with real compatibility packages stopped both W17P and cancellation
before upload. The successful scenario submitted once. Losing the reply kept
the original coordinator receipt. Home Chooser retained its separate Home
choice and passive status used the saved connection without a variant flag.

| Final 1080p package | SHA-256 |
| --- | --- |
| Root, Node 0.12.2 | `7dbb60e0f145bcacc88ac6cbb3ffffb44e6b8719c811fe32fc9e068774233c8a` |
| Root, Node 8+ | `e06edaa3313b396ecaae236a7808584af5898c5606faa1d5fbec45039e3ad075` |
| Root Updater 0.6.16 | `b20e06827b8a405ab7984da9bb78161d2bff6d679fb474990c2add1a08905fcf` |
| System Updater 1.2.13 | `38262ae19da238951737444e80fc8b592823543ea896321a05a9888b0a061e5c` |

No device installation, real LS2 registration, Home press, physical emergency
exit, playback, window visibility, Quick Start+, standby, cold boot, OTA or
device rollback was verified. The [acceptance plan](../superpowers/plans/2026-12-12-root-unification.md#device-acceptance-and-rollout)
remains open. A firmware runtime pass cannot authorize installation or delivery
of the standard signed update to a different runtime.
