# Root developer references

For normal use, start with the [Root guide](README.md).

## Recovery startup diagnostics (1.3.0, issue #55)

Version 1.3.0 preloads `service/startup-diagnostics.js` before the firmware's
Node bootstrap. The runner still execs Node with the same PID and bootstrap
arguments; registration formats and recovery behavior do not change. A private,
root-owned mode-0600 `recovery-service.json` under `/var/lib/clean-your-tv-root`
records the current startup and terminal exit code. On Node 12.17+/13.7+,
`uncaughtExceptionMonitor` also records a bounded exception name/code/stack
without handling the exception or preventing its normal fatal exit. Node 8 still
records exit codes but cannot capture the exception through that monitor.

The file is replaced on each start and remains below 32 KiB; the exception stack
is limited to 4096 characters. Unsafe paths, symlinks/hard links and diagnostic
I/O failures cannot redirect writes or stop the service. This is exception/exit
instrumentation, not an unbounded stderr log. SIGKILL, default signal termination,
native aborts and failures before the preload runs may leave only an incomplete
startup record or no record. No exit code is invented in those cases.

If `finalize` fails, `recovery-failure.json` retains the failed phase, bounded
numeric Luna/client codes, recognized service/method/permission categories and
safe startup observations. A previous unchanged startup record is marked stale.

The optional `startup_milestone` records startup progress.
`status-registered` means the local handler registration returned,
`status-requested` means the callback was entered, and
`status-response-returned` means the local response call returned. The field
is exported only for a fresh process record or a milestone that advanced during
finalization. It may be absent on older builds, a previously active service or
failed diagnostic I/O. A local response call does not prove delivery to Luna's
client or authorise recovery. No request payloads or response contents are saved.

Luna stdout and stderr are drained with a combined 64-KiB limit; raw RPC text is
not exported. No readiness proof, Home activation or automatic retry is added.

The cytv installer reads this data after a definite failed Root install and adds
allowlisted `root_recovery` fields to that failed attempt's saved diagnostic
report. A per-install `CYTV_ROOT_INSTALL_ATTEMPT` token must match the retained
report; earlier failures cannot be attached to a later attempt. The token is not
exported. Failed/malformed diagnostic reads preserve the original install error.
The manual SSH bundle retains the two private files on the TV; its nonzero exit
alone is not a diagnosis. Review private exception text locally before sharing;
never publish the full file without redaction. Preserve deployment journals,
LS2 snapshots and retained drivers; do not overwrite an older installed driver
to retrofit these diagnostics or rerun provisioning merely to collect a log.

The OLED Flex 42LX3Q9LA / webOS 11.2.0 startup failure is still unresolved. The
firmware bootstrap argument contract and effective LS2 registrations need device
evidence; this change does not implement the report's unconfirmed manifests.d
hypothesis. No hardware, standby or cold-boot acceptance is claimed.

Packaging at freeze: bump/rebuild Root and cytv, synchronize metadata and rebuild
all desktop/console/Android payloads. The new private service file also changes
the generated Root infrastructure and System Updater inventory. Version/rebuild
the supervisor/bootstrap and validate its migration or explicit computer
rebootstrap before shipping; an old pinned inventory cannot accept the new path.
Existing failed installations and rollback baselines must remain recoverable.
Component versions and the release candidate inventory are unchanged here.


## Current source delivery

The paragraph above retains its original 1.3.0 implementation/freeze context.
Current component versions are in [1.4.0 release notes](../docs/RELEASE-1.4.0.md);
use the [release flow](../docs/RELEASE-FLOW.md) for packaging.
See [current runtime contract](runtime/README.md), [source bundles](package/README.md),
[original-supervisor OTA compatibility](../docs/development/ROOT-OTA-13-COMPATIBILITY.md)
and [Homebrew private DATA authority](../docs/development/HOMEBREW-INSTALL-ACCEPTANCE.md#cold-boot-data-authority-correction).


## Home Chooser mode (#997)

Optional Root mode in which the separate Homebrew app Home Chooser
(`org.webosbrew.homechooser`) owns the Home button. Root installs as usual, but
Change Home is never enabled: no Home guardian, broker lease or CYTV key filter.
Root Home already declares `appCategory: ["home"]`, so Home Chooser can list it.

Paths:

- Desktop/console/Android: interactive fresh Root installs always offer the
  mode (default yes only when Home Chooser is installed); `--home-manager
  home-chooser` selects it without a prompt. If Home Chooser is missing, the
  installer asks to install it from Homebrew Channel and open it once (Home
  Chooser elevates its service on first open; this is not detected) and rechecks;
  non-interactive runs stop before installation. Legacy and C1 native-gate installs skip `activate_root` and record the
  mode instead (`cytv/home_chooser.py`).
- Homebrew tile: **Install for Home Chooser** is always shown on the review
  screen. Without Home Chooser, or while another launcher is selected, it shows
  what to do first and only rechecks. Otherwise it submits
  `install_driver.py install --home-chooser` (never with
  `--activate-after-install`). The worker records the mode after a complete
  install, also after an explicit resume.
- Admission and removal are unchanged. Only in this mode, installation reads
  Home Chooser state first (installed app directory, choice file
  `/var/lib/webosbrew/homechooser/home`, bind mount over
  `/usr/bin/com.webos.app.home`) and stops while another launcher is selected.
  It never changes or removes Home Chooser.
- Physical Home check: after a console/desktop install the installer first asks
  the owner to select Clean Your TV Home in Home Chooser, then runs the normal
  physical Home press check (`cytv/outcomes.py`); failure hints point to the
  Home Chooser selection instead of Change Home. Non-interactive runs only print
  the selection hint.
- Removal: unchanged and sends no extra TV command. The Root removal
  confirmation of `cytv uninstall` always shows a static reminder to select LG
  Home in Home Chooser first. The Homebrew tile shows a reminder on its removal
  confirmation screen while its earlier read-only inspection saw another
  launcher selected.

New persistent state:

- TV: `/var/lib/clean-your-tv-root/external-home.json` (`0600`, root,
  `{"schema":1,"manager":"home-chooser"}`), written by
  `runtime/cli.py external-home home-chooser` only while routing is off and
  recovery integrity is verified. It lives in the Root state directory and is
  removed with it by normal removal.
- Host: the pending install receipt carries `home_manager`, so a resumed setup
  records the mode instead of activating. The Homebrew submission and request
  records carry the same field.

Runtime enforcement (defense in depth): while the record exists, `enable`,
`setup-enable`, `intent-trial`, `confirm`, `trial` and `emergency-trial` are
refused before any routing change; `boot`, `restore` and `status` still work.
An unreadable or unsafe record fails closed. `status` reports `external_home`
and `persistent_enable_available: false` only while the record exists; without
it the status reply is unchanged.

Root Home: **Open LG Home** becomes **LG Home via Home Chooser** with the hint
"Select LG Home in Home Chooser."; it launches Home Chooser, where the owner
selects LG Home. Back does not exit to LG Home because the CYTV key filter is
not installed. Change Home stays focusable with the hint "Home button is
managed by Home Chooser" and cannot be switched on.

> [!IMPORTANT]
> **Maintainer review requested: removal while Clean Your TV Home is selected.**
> The plan in #997 says "Admission and removal stay unchanged", so removal only
> shows a reminder and the owner can still remove
> Clean Your TV while it is the selected launcher. Home Chooser documents that
> its watcher puts LG Home back when the chosen app is missing (the stored
> choice is kept), and its Home gate falls back to stock Home on the next Home
> press. This is not device-tested, so removal only reminds, as agreed. If you
> prefer, removal could instead read Home Chooser state and stop until LG Home
> is selected (a small change in the Root removal confirmation in `cytv/cli.py`
> and the tile's removal screen).

> [!IMPORTANT]
> **Maintainer review requested.** In Home Chooser mode the startup choices
> (**Open Clean Your TV first**) are hidden. The plan agreed in #997 does not
> cover them. Normally, with Change Home off they stay visible but disabled
> ("Available when Change Home is on."). In this mode Change Home can never be
> turned on, so that hint would point to a way to enable them that does not
> exist. Please confirm hiding them, or ask for the disabled-with-explanation
> variant instead.

Verification: host tests only (`tests/cytv/test_home_chooser.py`,
`root-edition/tests/test_external_home.py`,
`root-edition/tests/test_install_home_chooser.py`,
`root-edition/ui/test-settings-home-chooser.cjs`, Homebrew `bridge.cjs`/`ui.cjs`).
Not device-tested; physical Home, standby/wake and cold boot with Home Chooser
are unverified.
