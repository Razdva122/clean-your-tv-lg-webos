# No-root Ribbon reinstall on 05.40.97, 2026-12-24

## Evidence from the two reports

- The opening [#863](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/863)
  concerns removal with cytv 0.24.3. Only the
  [later 50UM7510PSB report](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/863#issuecomment-7493349111)
  records the install rejection. It used Linux x64 console 0.27.1. The last
  app catalog in the first failure lists Home and Ribbon 1.24.1 and Helper 0.11.12.
- [#1105](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/1105)
  reports the rejection on a 43LM5600PTC with Android ARM64 0.28.0. Its
  corresponding catalog lists Home and Ribbon 1.25.0 and Helper 0.11.13.

Both report firmware 05.40.97, SDK 4.10.0, Node 0.12.2 and a stale Helper
PID. In both installer versions the catalog comes from version review or
readback after an earlier successful slot. Ribbon is last. A rejected slot
raises before its readback. The matching Ribbon version was therefore already
visible before the rejection. Neither export identifies the failed slot, the
initial Home version, the state of opkg or the contents of any protected
directory. The remote types are unknown.

## Offline setup

The [Brazilian](https://www.lg.com/br/suporte/suporte-ao-producto/cs-50UM7510PSB.BWZ)
and [Indian](https://www.lg.com/in/support/product-support/cs-43LM5600PTC.ATR/)
support pages did not yield the exact images. The comparable
[55UM7450PLA.AEK](https://www.lg.com/uk/support/product-support/cs-55UM7450PLA.AEK/)
[05.40.97 archive](https://gscs-b2c.lge.com/downloadFile?fileId=jtBritnLlsG45i2kcfBVlQ)
matches the reported SDK and Node versions. The UK DVB build
`05.40.97.01-HE_DTV_W19P_AFADABAA` does not establish regional binary identity.

`unzip -t` passed. [epk2extract 4.8](https://github.com/openlgtv/epk2extract/tree/a0ccd8a4b4f48d05675a4cddd233f8780ee36767)
with `-s -n` reported 167 successful verifications and no verification errors.
SHA-256 digests for reproducing the run follow.

| File | SHA-256 |
| --- | --- |
| LG ZIP | `ed58b65b6b1192b6f382712f883bd10325573ae63b400447edf97633d6aaaf67` |
| k5lp-grampians-29 EPK | `064e4efbf0e77020dbaa91e2c868315d057c294bdf0e67307ac7446b8ebb9aa0` |
| rootfs.pak | `cb055c7e6314e10424d50f08ddeb7bea2df73b9170a80d4a3086c773f2a7fae1` |
| appinstalld | `348279e3932e2d485c895e1aeb3b4f7953b1c42258c8c7cd6844a0f6bcff862c` |
| ApplicationInstallerUtility | `b983717a3f7ee4c8fcedfabecc15c93cd8a3aa5b9892cc9982f0f50722c2af35` |
| opkg 0.3.3 | `2000e81d8d01ff40988cb6d2d17ef3a05a5ba39f0916800c8a7d011556f82e73` |

1. Verify the release digests for [v1.33.1](https://github.com/Razdva122/clean-your-tv-lg-webos/releases/tag/v1.33.1)
   `cytv-linux-x64` and [v1.34.0](https://github.com/Razdva122/clean-your-tv-lg-webos/releases/tag/v1.34.0)
   `cytv-android-arm64.apk`. Extract each installer's embedded IPKs and check
   the payload manifest. Use its own `cytv.package.personalize` for Home and
   Ribbon with synthetic catalogs matching the reported counts (16 FHD and
   14 HD respectively, one fallback icon each). Use the embedded Helper and
   screensaver 0.0.7 directly. Compare with the same files repacked using
   [#1106](https://github.com/Razdva122/clean-your-tv-lg-webos/pull/1106).
2. In an unprivileged, network-disabled Linux container with read-only image
   and disposable writable app storage, run ARM libraries and executables
   using `qemu-arm -L "$sysroot" -E LD_LIBRARY_PATH="$sysroot/usr/lib"`
   (7.2.22). Start stock ls-hubd and appinstalld with local manifests mapped
   to QEMU. Model application manager, notifications and database services.
   The CPU scheduling wrapper forwards the original arguments to the stock
   installer utility and opkg under QEMU. Use the factory opkg configuration.
3. Replay each original plan's requests in order through stock
   `luna-send-pub -i luna://com.webos.appInstallService/dev/install`, keeping
   stdin open through the terminal reply. Check installed file contents after
   each success, the opkg status database, control files and file lists.

## Results and prevention

| Scenario | Observed |
| --- | --- |
| Fresh install, both versions | Four installed replies (30). Helper 92/92, Home 198/198, screensaver 19/19 and Ribbon 11/11 regular files matched. |
| Same-version Ribbon alone with intact metadata | Installed (30) with `--force-reinstall`. |
| Replace Home while Ribbon is present | The opkg trace shows successful unlinks of `com.gathin.tvhome.ribbon.control` and `.list` under `var/lib/opkg/info`. The Ribbon status entry and manifests survive. Moving Ribbon first would still lose the metadata. |
| Same-version setup over the four packages | The first three slots succeeded. appinstalld could no longer read Ribbon's control file. It omitted `--force-reinstall`. opkg rejected the matching installed version (255). Ribbon returned `install failed`, `FAILED_IPKG_INSTALL`, error −5 and status 24 for both releases. Including the shared IPK parents did not prevent it. |
| Vendor removal after rejection | Helper, Ribbon, Home and screensaver returned removed (31). The application manifests disappeared. Ribbon's **nonempty** package directory still contained `packageinfo.json`. |
| Separate vendor removal before a clean setup | With intact metadata the four removals cleared the manifests. The new setup installed all four packages. |
| FHD upgrade from 1.24.1 to 1.25.0 | All four packages installed and matched. Ribbon's new control and file list were present. |

The original observer reply handlers on ARM Node and the corresponding Python
error handlers reproduced all seven reported Luna fields. The current handler
also names Ribbon using the bound request. With the manifest-derived catalogs,
the patched installer stops each matching reinstall at review and admits the
upgrade. It checks again after inventory and storage selection, before stopping
Helper or starting a package operation. A missing firmware or SDK observation
leaves the existing path unchanged.

An earlier [webOS 2.x removal case](2026-12-06-issue985-no-root.md) showed related
file-list loss with opkg 0.1.8. The install failure here came from stock 0.3.3.
This prevention cannot resolve a pending transaction. Retain all terminal and
cleanup checks. Actual SAM behavior, filesystem permissions, the failed request
on either TV and final recovery remain unverified. No TV, Home routing, sound,
standby, cold boot, OTA or rollback test was performed.
