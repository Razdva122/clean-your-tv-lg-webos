# Helper idle CPU on Node.js 0.12.2, 2027-01-01

The [owner's report](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/1273#issuecomment-8281291405)
describes around 1510 ticks in 15 seconds on the controller main thread even
with Home capture off. The owner stopped Helper and disabled startup.
The earlier No-root storage diagnostic identifies Windows x64 Desktop,
LG 49UM7100PLB, 05.40.97 and SDK 4.10.0. The CPU report names Node 0.12.2
and click.cytv.helper. Its exact build, model suffix, installation method,
remote and runtime directory layout remain unconfirmed.

## Offline comparison

[LG's supported models](https://www.lg.com/uk/support/product-support/cs-55UM7450PLA.AEK/)
for the [05.40.97 archive](https://gscs-b2c.lge.com/downloadFile?fileId=jtBritnLlsG45i2kcfBVlQ)
include 49UM7100PLB. ZIP, EPK and rootfs SHA-256 matched the
[previous W19P extraction](2026-12-24-no-root-ribbon-reinstall.md#offline-setup).
The ZIP extracted successfully. Local epk2extract 4.8 (checkout 8631d61)
with `-s -n` reported 168 successful verifications and no verification errors.
Factory build 05.40.97.01-HE_DTV_W19P_AFADABAA has Node v0.12.2
(SHA-256 `dd6abfe10aa293a12b8e12e75ca49e4e753a91a6d9da5e38a2530c7b4e487349`).
Its `etc/init/devmode.conf` recursively sets mode 0777 on developer storage
when Developer Mode is enabled.

1. Extract the ARM Node binary, libraries, webos-service and ls-hubd with
   unsquashfs into a disposable Linux container with networking disabled.
   Run as 5999:5000 with QEMU user mode 7.2.22, using
   `qemu-arm -L "$sysroot" -E LD_LIBRARY_PATH="$sysroot/lib:$sysroot/usr/lib"`
   for the factory executables. Use a temporary bus with simulated service
   policy and the factory dummy activity option. The hardware relay is a
   pipe fixture that sends READY, acknowledges P and exits with EXIT 29 on Q.
2. Compare the public split Helper build from 05033627 (0.12.0) with the
   same build including this patch. Earlier probes with the verified v1.40.0
   Helper 0.11.32 on Linux x64 and factory ARM also failed to reproduce
   continuous saturation. Both builds retain the 400 ms controller timer.
3. Start with a packaged 0777 Home control directory and no private child for
   this boot. Use panel startup with capture disabled and no saved key, then
   separately with capture enabled and a synthetic loopback WSS peer.
   Sample the controller process from the parent Linux environment, adding
   utime and stime from the PID stat file at 7 and 22 seconds (100 Hz).
   Do not use the synthetic self-stat counters returned by QEMU. Send Stop
   after the sample. Both variants reached READY and EXIT 29 in both cases.

| 15-second sample | Before (ticks) | After (ticks) |
| --- | ---: | ---: |
| Home off, no key | 187 | 112 |
| Home on, WSS | 165 | 94 |

These are single emulator samples. On an empty boot channel, a missing
private child caused the hint probe and four independent reads to fail
each tick. In a separate deterministic replay on factory Node, 38 polls of
a short two-component directory went from 152 fallback reads to zero and
3040 to 760 lstat calls. The next poll detected the first real request.
Repeated catalog failures now log once until recovery. Retries continue.

Run `node tests/home-control-bridge.cjs`, `node tests/controller-watchdog.cjs`
and the Linux multi-UID `native/prototype/test-state-permissions-linux.cjs`
for missing, unsafe and newly created channels, retries and relay liveness.
The model does not establish the owner's cause of sustained 98–100% CPU.
The remaining question is which controller work dominates during a live
saturated interval. No real TV, physical input, Home routing, sound,
standby, cold boot, update or rollback acceptance is claimed.
