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

## Follow-up with both directories at 0775

The [later sample](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/1273#issuecomment-8284157341)
identifies Helper 0.11.32, Node 0.12.2 and modes 0775/0775. The controller
used 21 user and one system tick in 3017 ms, about 7.3% of one core at
100 Hz. The isolated timer and bus probes used two ticks and one tick
respectively. This sample did not capture the original saturation.

With this layout the private child exists, so the missing-child check in
[#1404](https://github.com/Razdva122/clean-your-tv-lg-webos/pull/1404)
still let the probe and all four fallback reads fail. On Linux x64 Node
0.12.2, 38 polls of `/media/channel` with a same-group `.private` child
went from 190 unsafe-storage exceptions and 3648 lstat calls at 0cc4a1bb
to zero exceptions and 760 calls. The Linux multi-UID test also checks that
the first request after owner repair is immediately visible.

For a longer replay, use the SHA-256 verified v1.40.0 Helper 0.11.32 JS,
a simulated service with unavailable catalog and no key, panel startup
with Home off, an acknowledging relay fixture and the full developer
Renewal channel path. Count hint calls, fallback reads and exceptions in
the published controller on Linux x64 Node 0.12.2 under emulation.
Repeat with only the storage module replaced by the updated source.
The first 15 seconds include startup. Each subsequent row below covers
five consecutive 15-second intervals, using process user plus system ticks.

| Storage | Polls after startup | Fallback reads | Exceptions | Ticks per interval |
| --- | ---: | ---: | ---: | --- |
| Published | 175 | 700 | 875 | 56, 55, 59, 46, 49 |
| Updated | 182 | 0 | 0 | 27, 27, 22, 17, 15 |

A separate run of the published controller with a child process replying
to heartbeats over real pipes confirmed `--home-off`. After startup the
next two intervals cost 59 and 61 ticks, with voluntary context switches
increasing by 62 and 68. The timer, missing catalog, widened child and
pipe traffic together did not reproduce the original near-zero voluntary
switch rate or saturated core. The simulated service cannot establish
which events arrived on the original TV. A sample during recurrence is
still needed to distinguish user time from kernel time and check whether
the controller keeps sleeping between polls.

## Read-only recurrence probe (2027-01-02)

For authorized QA during an existing recurrence, use the desktop installer's
**Diagnostics → Run SSH command** with the affected TV's saved No-root
Developer Mode connection (`prisoner`). Leave Helper and startup as found.
Paste the following block, replacing the comment with the complete reviewed
[probe](../../scripts/helper-cpu.js) from the checkout, then run once.

```sh
unset NODE_OPTIONS NODE_PATH
exec /usr/bin/node <<'CYTV_CPU'
/* paste scripts/helper-cpu.js here */
CYTV_CPU
```

The standalone process reads the installed Helper PID marker and verifies
the controller command and start time around both samples. It never starts
Helper or contacts its service. One 15-second timer fits inside the desktop
runner's 30-second timeout. Keep only the single JSON result.

- `sampled` gives monotonic `elapsedMs`, process-wide `userTicks` and
  `kernelTicks` from PID stat, and main-thread `voluntary` and `involuntary`
  context switch deltas from PID status. Zero means an observed unchanged
  counter. Tick frequency is not assumed. The earlier owner probe used
  main-thread ticks, so worker CPU can affect this comparison.
- `stopped` means no PID marker in the visible state directory at entry.
  It says nothing about the startup preference.
- `changed` discards a window when the marker changes or disappears, or
  the PID's start time changes.
- `unavailable` means identity or counters could not be verified, including
  stale PID files, restricted proc access and decreasing counters. A timeout
  or missing result is also inconclusive. Do not start Helper to get data.

Run `node tests/helper-cpu.cjs` with `NODE012` pointing to Node 0.12.2.
The synthetic proc replay passed on macOS with Node 0.12.2 and 23.11.0,
including the later report's counter deltas with a simulated 15017 ms
window, an unchanged sample, PID replacement, PID reuse and missing data.
This reuses the W19P runtime identification above. It does not reproduce
saturation or establish which work consumed CPU on the TV.
