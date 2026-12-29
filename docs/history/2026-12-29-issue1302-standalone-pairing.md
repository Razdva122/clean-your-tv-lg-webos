# Standalone No-root pairing on older webOS releases

[Issue #1302](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/1302)
remains open. Keep the published catalog floor. A working computer installation
does not exercise the standalone Helper's first credential write.

## Factory comparison

Read both project archives directly with dissect.squashfs 1.12. Compare
`/etc/starfish-release` and the Keymanager entries under
`/usr/share/luna-service2/{services.d,manifests.d,api-permissions.d}`.
No new signature verification or device run.

| LG image | Release | rootfs.pak SHA-256 | Observed services |
| --- | --- | --- | --- |
| [65UP77006LB W21P 03.53.46](2026-12-25-issue1167-helper-cleanup.md) | 6.5.3-4701 | `6aa00676c447df3d65f67586e34e54ebff057b65502421b00bae869dc5fd8635` | Keymanager2 only among these two services |
| [C3 O22N 43.21.71](https://www.lge.co.kr/support/product-OLED55C3SNA) | 11.2.0-3701 | `33833c92636b515515b5540e39ae7458b77ce3f1f8d3f071d77f429249737fb8` | Keymanager2 and Keymanager3 |

The W21P EPK and ARM Node hashes match the linked #1167 record. No
Keymanager3 registration was found in the W21P LS2 tree or extracted BSP.
Keymanager2 lists generate, encrypt and decrypt. It lacks the transaction
interface used by [pair-store](../../native/app/pair-store.js). Changing the
service name alone would fail. O22N lists generateKey, begin, finish and abort
under securitykey.operation. Presence cannot establish caller access or
credential persistence. LG documents [Keymanager3](https://webostv.developer.lge.com/develop/references/keymanager3)
from webOS TV 24. Neither image tests the exact 9.0 boundary.

## Package and catalog checks

Used the [approved v1.38.3 hashes](../../homebrew/catalog-release.json) for both
apps.json files and all three No-root IPKs from the [release audit](2026-12-29-candidate-1300-verification.md).

- Setup 1.0.7 checks presence with [getAppLoadStatus](https://webostv.developer.lge.com/develop/references/application-manager#getapploadstatus),
  available from 4.0. Its 2/2 count cannot establish pairing.
- Home 1.29.3 also queries Helper presence from its control panel. Older
  desktop reports do not establish the standalone package minimum.
- Helper 0.11.28 checks private DB8 storage and a Keymanager3 round trip
  before offering LG consent. In the packaged JS fixture, reject putKind,
  generateKey, begin or finish individually during the probe. All four cases
  showed unavailable and ignored a subsequent pair action. These were
  simulated failures. The firmware comparison establishes the missing service.
- Both catalogs declare webosRelease >=9.0 for No-root. The
  [upstream Setup submission](https://github.com/webosbrew/apps-repo/pull/471)
  has the same range. [Repository verification](https://github.com/webosbrew/apps-repo/blob/9b185545e22f6695e6a91d33ed0f368d8f27cd11/repogen/check_compat.py#L129-L133)
  selects firmware rows with that range. [Homebrew Channel 0.8.0](https://github.com/webosbrew/webos-homebrew-channel/blob/18932f07c5ac74b5638b99c5e6889ea540760511/frontend/views/BrowserPanel.js#L165-L171)
  returns the catalog entries without filtering on that field.

Before lowering any floor, verify protected storage under the installed
identity, explicit LG pairing and readback after restart on the proposed
oldest TV. Record model, firmware, SDK and exact package hashes. Check clean
installation, Home, physical emergency Stop, input and scheduler cleanup and
removal. Update both catalogs, upstream metadata, guides and tests together.
