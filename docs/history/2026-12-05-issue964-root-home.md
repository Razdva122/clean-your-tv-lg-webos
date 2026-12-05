# LG 65SK8000PLB Root Home preflight

The public report identifies an LG 65SK8000PLB running firmware 05.50.70
and webOS 4 (SDK 4.4.0), with Node 0.12.2. The Windows x64 desktop installer
was CYTV 0.26.3, configured for Root Beta. The remote model and installed
Root component versions are unknown. [Issue #964](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/964)

The first install attempt stopped at SSH authentication. Doctor subsequently
verified SSH sign-in and stopped at `root-home-interfaces`. It recorded
System Profile as absent, Home settings as rejected, KeyFilters as readable
and the native Home executable as unavailable. No installation was pending.

## Exact factory image

The model is in the applicable list for the 05.50.70 ZIP. The EPK identifies
platform `HE_DTV_W18H_AFADABAA` and build `05.50.70.01`.
[LG model support](https://www.lg.com/lv/atbalsts/produkcija/lg-65SK8000PLB.AEE)
[Firmware ZIP](https://gscs-b2c.lge.com/downloadFile?fileId=OIAtou3triSX2iJ8ddhaA)

| Input | SHA-256 |
| --- | --- |
| LG ZIP | `772bef44712031a71c2eb3733ccc7eb97eda4923799c4b2a5258b2730e504d76` |
| EPK | `1b5ea0998a7bb1e5a28f89db36eaaccbc1866a5bc441546c84dbfe9a3ddc12c8` |
| Factory Surface Manager | `5b1ff581d4d3ed82630b8eed784739fbc23bbc68eaf71e219fcdd4b49e0e0d07` |

`unzip -t` passed. `epk2extract -s -n` extracted the EPK and reported successful
verification for the header, package table and the rootfs and BSP segments.
`unsquashfs` 4.6.1 listed both partitions and read the compositor, Upstart job
and base KeyFilters configuration. [Pinned epk2extract revision](https://github.com/openlgtv/epk2extract/tree/a0ccd8a4b4f48d05675a4cddd233f8780ee36767)

The rootfs and BSP lack `/usr/bin/com.webos.app.home`. The Upstart job launches
the ARM32 `surface-manager-starfish`. That binary contains
`qrc:///YSM/main.qml` and lacks the `LSM_MAIN_QML` override required by the
existing embedded adapter. The base KeyFilters include
`systemUi.js / handleSystemKeys`.

In a network-disabled Linux container, QEMU ARM 7.2.22 ran the factory BusyBox
unprivileged against the read-only extracted files. The native Home file
predicate exited 42. The embedded override `grep -q` predicate exited 1.
Replaying both exits with the factory KeyFilters and modeled Luna responses
from the Doctor evidence reproduced `root-home-interfaces / native-home-unavailable`
in CYTV 0.26.3. The Root install therefore needs a compatible Home backend.

## Installer draft

The saved report reproduced the stale SSH authentication headline. After the
fix, the draft leads with the Doctor failure and preserves the earlier
authentication failure in the body. The replay confirmed the same Root refusal.
Root and No-root installs, Home routing, sound, standby, cold boot, OTA and
rollback were untested on the TV.
