# No-root Helper cleanup on webOS 6.5.3, 2026-12-25

The [v1.36.0 report in #1167](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/1167#issuecomment-8060344345)
concerns a 65UP77006LB with firmware 03.53.46 and a Magic Remote. The Windows
AMD64 installer 0.30.0 found No-root Home 1.27.0 and Helper 0.11.15. After a
manual Start the owner saw running, but a short Home press from VK Video did
not open CYTV. After a 20–30 second off/on interval the TV showed channels and
the installer found Helper stopped. The saved cleanup event has no numeric
outcome. The controller can record exit 11 when cleanup fails during recovery.
The export lacks the signal and timing needed to identify the actual failure.

## Offline comparison

Use the [LG image](https://www.lg.com/es/soporte/soporte-producto/cs-65UP77006LB.AEU/)
`03.53.46.01-HE_DTV_W21P_AFADATAA`, build 6.5.3-4701. The supplied EPK matched
the archive digest. Its signature was not independently checked. SHA-256 values
for the test inputs follow.

| File | SHA-256 |
| --- | --- |
| EPK | `e475d92ea1a05d9e32dbfba763a763796da01356df92cdc5cd521a28a3f800b8` |
| Factory ARM Node 8.12.0 | `76c98a854050a7e7bfcdf07b1a6343626e06a82863e6d6b578591f7a8aac41a0` |
| [Helper ARM IPK](https://github.com/Razdva122/clean-your-tv-lg-webos/releases/tag/v1.36.0) | `039c3957374e960a71cdde3c883dcd97e7af4f3b0983b2d4c7b6e28f97597f19` |

1. Compile `native/app/native.js` from `4cc3f2fa` and this fix separately with
   `node scripts/compile-helper.cjs`. Use the same IPK dependencies and relay.
   Run the controller under `qemu-arm -L "$sysroot" -E LD_LIBRARY_PATH="$sysroot/lib:$sysroot/usr/lib" "$sysroot/usr/bin/node"`
   with QEMU 7.2.22, unprivileged and offline. Adapt the controller test fixture
   for TV Node. Keep real child processes, monotonic time and cleanup timers.
   Model storage, Luna, power transitions and the foreground application.
2. Dispatch the initial explicit Start from the fixture before the first event
   loop turn. Pause the consumer for 2.75 seconds before reading the first
   relay output. With no input devices, the ARM relay queues INPUT_WAIT and
   exits with watchdog code 20. Observe cleanup from its close callback.
3. Repeat with a successful child (`/bin/true`) standing in for successful key
   release. Only then simulate replacement READY, an Active wake with Live TV
   in front and a short Home event from a video app. Also repeat both cases
   with the initial Start dispatched by the running Node timer loop.

| Two runs per variant and case | Before | With deferred cleanup |
| --- | --- | --- |
| Queued startup, real cleanup | libuv uv_close assertion and SIGABRT twice | Cleanup ran twice and returned 10 for absent input. Both retained the protective stop and controller exit 11. |
| Queued startup, success control | Same assertion and SIGABRT twice | Both recovered and requested CYTV on wake and on Home. |
| Running-loop startup, both cases | No assertion in four runs | No assertion in four runs. Both versions stopped for absent input and recovered with the success control. |

The initial scheduling matters. The first running-loop check expected the old
assertion and failed that expectation in all four baseline runs. The queued
case reproduced the fault without injecting a signal. Only the corrected
controller left the close callback before spawning in both schedules.

Run `node --test tests/controller-watchdog.cjs tests/controller-resume-home.cjs`
and `node tests/helper-compat.cjs` for the source and compiled regressions.
The original 2.5 s cleanup budget includes the deferred dispatch. Stop still
prevents recovery. Physical key release, first Home from VK Video, visible
wake routing and the cause on the reporting TV remain unverified.
