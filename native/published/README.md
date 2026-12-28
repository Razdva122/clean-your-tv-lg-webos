# Published Helper baseline

These exact release packages are historical references and test fixtures.
Both the source and installer builds compile Helper from tracked sources.
Use the original release assets to reproduce an older installation. Repacking
the same files can change archive bytes and invalidate a signed rollback pin.
The [release checks](../../docs/RELEASE-PROCESS.md) still require byte-identical
packages for an unchanged version and reviewed rollback compatibility for a
new Helper.

## Historical 0.6.19 baseline

`com.local.nativehome_0.6.19_arm.ipk` is the exact public Helper from
[v1.2.0](https://github.com/Razdva122/clean-your-tv-lg-webos/releases/tag/v1.2.0),
downloaded as a standalone release asset and verified against its `SHA256SUMS`.

SHA-256: `52510c9115a518a05849f6618516b41886aea54b7f74ea4763ffeeaf63c03e7b`.

## Historical 0.6.17 baseline

`com.local.nativehome_0.6.17_arm.ipk` is the exact Helper from
[v1.0.0](https://github.com/Razdva122/clean-your-tv-lg-webos/releases/tag/v1.0.0),
extracted from `clean-your-tv-no-root-1.3.6.zip` after verifying the release's
`SHA256SUMS`. Its SHA-256 is
`165d933c17f1ed24f0ab65986293c7488b0b5d875db5f7b1215e46f24d422f92`.

The [published UI regression](../../tests/helper-published-ui.cjs) exercises
this version's Home controls.

## Historical 0.6.16 baseline

`com.local.nativehome_0.6.16_arm.ipk` is the exact public Helper from
[v0.10.8](https://github.com/Razdva122/clean-your-tv-lg-webos/releases/tag/v0.10.8),
extracted from its digest-verified `clean-your-tv-no-root-1.3.4.zip`.

SHA-256: `ccabf56c814d2aaf35853d95be2aac67614a67b79e223151b93260d58b82f5f1`.

The [release feed tests](../../tests/setup/test_release_feeds.py) use this
package to check the original permission repair and rollback contract.
