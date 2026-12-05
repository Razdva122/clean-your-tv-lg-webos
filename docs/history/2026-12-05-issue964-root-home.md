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

## Volatile KeyFilters adapter

The W18H compositor's embedded QML subscribes to
`com.webos.surfacemanager.keyFilters`, reloads the configured filters and exposes
the ribbon's `goHome()` callback. Its one-shot Luna service bridge adds
`subscribe: false` to requests. The installer selects the new experimental
adapter after confirming readable vendor KeyFilters and the factory compositor
fingerprint. The device rechecks the stock files,
System Profile absence, mount topology and emergency input before preparing the
backend. The installer and Root Beta bundles bind the matching filter bytes.

The existing embedded guardian keeps ownership of the emergency input and
authorizes Root launches. The adapter uses `configd`'s volatile setting, waits
for an authenticated subscription from the stock KeyFilters client and uses the
stock ribbon transition callback to authorize Root. LG Home appears first and
stays available if the Root launch fails. First-use, modal, unrelated and
unleased events follow LG's path. The owned entry follows the stock screensaver
wake filter. Recovery removes only the owned entry. The filter keeps ownership
of an accepted Home pair through Qt's synthetic repeat-release events.

| Offline case | Observed result |
| --- | --- |
| Exact ARM configd and LS2 under QEMU 7.2.22 | Selected and restored chain readback. The persistent database hash stayed unchanged. Restarting configd discarded the volatile entry and returned the factory chain. Hardware selectors were modeled in the Linux container. |
| Stock LS2 Home ribbon role | The factory hub refused `getCurrentHomeUIState` from the default and named SSH Luna clients with the mock Qt service registered under LG's role. Admission uses verified factory files and the existing KeyFilters readback. |
| Exact ARM Qt 5.6.2 and `WebOSKeyFilter` under QEMU | Loader invoked the packaged filter's initialization. The stock wake handler and an allowed ribbon transition preceded the guarded Home request. Volume, modal and unleased Home reached stock dispatch. A denied stock transition submitted no Root request. Dispatch failure left LG visible and retired the subscription. Removal returned subsequent Home pairs to stock. The QML carrier modeled the LS2 broker response and ribbon rendering. |
| Complete factory compositor under QEMU | The headless run stopped in hardware input initialization before loading the stock UI. The test carrier used the unchanged ARM Qt and KeyFilter libraries. |
| Host and package fixtures | Verified selector refusals, Root Beta asset binding, typed LS2 requests, volatile inverse transaction and final removal evidence for the factory ribbon. |

Run the ARM Qt fixture with the verified rootfs and BSP extracted outside Git,
mounted read-only in a network-disabled Linux container. The container needs
Clang, an ARM GNU linker and QEMU user mode.

```sh
sh root-edition/tests/w18-keyfilter/run.sh /stock /bsp/bsp/usr/lib
```

The reporter's TV was untouched. End-to-end package install, real LS2 broker
delivery from the stock compositor, rendered Home, physical remote and
emergency input, sound, standby, cold boot, OTA and device removal remain
unverified. The next physical acceptance must cover both activation and return
to LG Home on this model and firmware.
