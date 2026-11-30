# Issue 410: stop Helper before prepared Root cleanup admission

The [public removal diagnostic](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/410#issuecomment-7242201468)
and subsequent terminal excerpt show that the owner selected CLI uninstall.
Installer cytv 0.24.3 reached `original-writers-fenced`, then failed at
`runtime-restore` with `root-worker-busy`. The three attempts are the installer's
bounded retries, not evidence of three concurrent operations.

The retained first failure identifies LG 60UJ6050-UA, firmware 06.10.55,
webOS SDK 3.9.0, Node 0.12.2 and Root Beta. The installer runs on Linux x86_64.
Earlier public evidence confirmed working No-root Home 1.20.5 / Helper 0.9.3.
The new report does not identify the blocking PID or prove which process was
running. Remote type is unknown. Root installation, Home input, sound, standby,
cold boot, OTA and rollback remain unverified on this TV.

## Reproduction and correction

The prepared-native-payload cleanup branch introduced for the earlier QML
packaging failure required all project processes to be absent before reaching
the existing No-root service disable and trusted Stop request. A working
No-root controller therefore prevented its own orderly shutdown. Replaying the
retained prepared payload with a simulated `/proc` entry for Helper's
`native.js` reproduces the report's stage, exception and cleanup code.

This is a project cleanup ordering failure, independent of model/version gates.
The existing W17M firmware investigations remain linked from the
[QML packaging record](2026-11-25-issue410-qml-packaging.md). The reproduction
executes the actual cleanup coordinator against filesystem/process fixtures;
another firmware extraction cannot establish the unidentified live PID. No new
QEMU or physical-TV result is claimed.

After the unchanged retained-payload, routing, Root-package and registration
checks, this branch now invokes the existing Helper service disable contract
and the current hash-verified shared Stop program. It waits up to five seconds
for the unchanged all-process guard to observe absence, allowing an idle LS2
host to exit. It never exempts Helper, service hosts or Root processes from the
guard and never kills a PID based on a name. Still-running processes preserve
the payload and block package deletion.

Service disable response validation is shared with the existing later startup
cleanup. A rejected/unconfirmed legacy disable retains the existing unavailable
startup and verified-restart fallback; it is not converted to permanent failure.
Already recorded unavailable services are not reactivated after verified boot.
Trusted Stop errors still fail closed. No retained source is executed, no
recovery record is discarded, and no permission, endpoint, state format or
model/firmware allowlist is added. The confirmed full-removal controls and
localized practical guides need no new owner action.

## Focused verification

- New ordering regression failed before correction and passed afterward.
  Seven modeled cases cover successful Stop, a live Root runtime, Helper staying
  alive, a false Stop readback, delayed/persistent LS2 service hosts and rejected
  disable with verified-boot continuation. Package deletion is forbidden in the
  blocked cases.
- Prepared-payload recovery: 7 tests passed, including the real Beta inventory
  and conflicting retained-evidence cases.
- Existing removal suite: 131 tests passed in the suite run; two additional
  runtime-dependent cases passed after correcting the standalone runner's
  `PYTHONPATH`. Initial missing-module runner errors are not device failures.
- Simple Root removal: 28 cases, one optional skip, no failures.
- Shared Node Stop contract: 4 tests passed, including key-release-before-file
  removal, unresponsive controller refusal, firmware-expanded Stop and retained
  generation/latch behavior.
- Existing unconfirmed/unavailable startup restart cases passed after the final
  change. Independent review found no remaining P1/P2 findings.

These host checks verify the ordering and refusal behavior with modeled SSH,
LS2 and process boundaries. The actual blocking process and end-to-end removal
on the reporter's TV remain unconfirmed. The original issue stays open.
