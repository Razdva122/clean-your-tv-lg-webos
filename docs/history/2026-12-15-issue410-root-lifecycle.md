# Interrupted Root Beta installation and removal on embedded Home

This is offline engineering evidence for [issue 410](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/410).
The public [latest removal report](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/410#issuecomment-7709809501)
is from Linux x86-64 CLI 0.28.4, retained runtime 0.30.0, LG 60UJ6050-UA,
06.10.55, SDK 3.9.0, Node 0.12.2. The remote is unknown. No TV was accessed.
The owner's installed files and service registrations remain unknown.

## What the reports establish

| Step | Evidence and replay boundary |
| --- | --- |
| Initial setup | Traditional Home interfaces were unavailable. No-root installation succeeded separately. Use the [embedded Home adapter evidence](2026-11-20-embedded-home-adapter.md) for the factory compositor and controller failure test. |
| Staging and first cancellation | The [ramfs budget](2026-11-23-issue410-root-ramfs-storage.md), [QML packaging](2026-11-25-issue410-qml-packaging.md) and [Helper shutdown](2026-11-28-issue410-helper-stop-order.md) affected earlier attempts. The owner [confirmed removal](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/410#issuecomment-7462167470) on December 6. The storage and prepared-install tests cover these boundaries. |
| Second attempt | After the storage constraint cleared, [CLI 0.28.0](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/410#issuecomment-7611320176) reached direct Root package submission. [Passive status](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/410#issuecomment-7631828006) retained an unresolved request and untrusted manifest read. The install receipt never authorized activation or replay. |
| Explicit removal | The synchronous installer prepares its Home descriptor before submitting an IPK. A failure at submission can leave a registered package without a provision snapshot. The final close reply meant no running instance. The absence-only path could not account for a registered app. |
| Downstream checks | The previous positive fixture supplied working third-party Home settings. The actual embedded backend has no standalone Home binary and requires a distinct QML readback in both Python and the independent Node tail. |

## Firmware experiment

Reused the [documented LG image and extraction pins](2026-11-20-embedded-home-adapter.md).
Checked ZIP and EPK SHA-256 before extraction and verified the extracted W17M
compositor and [appinstalld digest](2026-11-23-issue410-root-ramfs-storage.md).
LG signature authenticity was not independently established.

Used the [isolated ARM system VM procedure](../development/TV-DEVELOPMENT.md#w17p-root-beta-package-completion)
with the W17M ATSC partitions mounted read-only, no network, volatile developer
storage and the factory hub, SAM, appinstalld and luna-send. Built the local
development Root Beta IPK with the ARM guardian and Zig 0.14.1. No previous
owner files or credentials were used.

1. Subscribe to installer status when idle and submit the development IPK
   through the normal developer install method. The monitor reported 37 and
   30 for the correct package ID and staged path with no caller field.
   The catalogue included the preview. Keep the original result unknown.
   Refuse fresh Beta setup and reinstall before cleanup for this measured
   installer binary, as for the previously measured W17P daemon.
2. With the app never launched, SAM reported an empty running list and
   returned the exact no-code `app is not running` reply. The live lease
   alias probe returned the expected missing-service reply.
3. The first guest lacked a responding Web App Manager. Start the factory
   WebAppMgr job with the BSP libraries in `/mnt/bsppart/bsp/usr/lib` available,
   an offscreen Qt platform and no remote debugging port. Despite the absence
   of a Mali display, the real `listRunningApps` method with `includeSysApps`
   returned `{"returnValue":true,"running":[]}` before and after package work.
   The registered app still produced the same close reply.
4. In a separate same-boot service experiment submit `dev/remove` on the
   disposable package. With SAM and WAM running the monitor reached status 44,
   removing data. All three package paths were absent while the installer
   still reported busy and the catalogue retained the app. This is a veto.
   The initial 80-second observation saw no successful removal terminal.
   Repeating the check with the factory DB8 seed and Activity Manager also
   showed 44 after 30 seconds. Neither result establishes the owner's state.
5. Ran the compiled cleanup tail in the guest on factory Node 0.12.2 with
   the real compositor bytes. Test journals, process metadata, job status,
   paths and RPCs were modeled. The final state was `verified-clean`.

## Regression checks

From the checkout root with the documented Python environment and npm dependencies:

```sh
PYTHONPATH=root-edition/tests:root-edition:. python -m unittest -k embedded test_clean_removal
PYTHONPATH=root-edition/tests:root-edition:. python -m unittest test_cleanup_tail.CleanupTail.test_restored_schema4_tail_requires_current_stock_qml_and_bound_compositor
PYTHONPATH=tests/cytv:. python -m unittest test_root_runtime test_root_staging test_storage test_diagnostic_context
```

The lifecycle test uses the real installation coordinator, event matcher,
deployment journal, compiled host guardian, removal coordinator and final Python
readback. It models package services, controller and transport, the boot change
and stock compositor. The separate Node fixture exercises the final handoff.
The old code stopped at `original-writers-fenced` and independently rejected
the final stock QML proof.

The new `preview_removal` checkpoint stores only the boot identity and
registered or residual state inside the existing private removal receipt.
The old absence-only checkpoint remains observation-only. The cleanup path
requires explicit uninstall, the fenced pre-provision request, unchanged
descriptor, retired guardian, a new session, idle installer, SAM and WAM
readbacks, stopped processes and live LS2 retirement. A registered app uses
LG removal. Residue cleanup is confined to verified project slots. After a
lost terminal, a fresh complete absence proof permits progress without another
remove request. A confirmed terminal is saved before clearing residual slots.
A retry checks the live inventory again and never sends a second removal for
that terminal. No install or removal terminal is synthesized.

Remaining device-only questions include the actual WAM inventory, package and
registration state, restart, final removal and physical Home response. No
standby, OTA, audio, physical remote or successful new Root installation is
claimed.
