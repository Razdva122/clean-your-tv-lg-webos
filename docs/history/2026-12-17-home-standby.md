# Home after standby, 17 December 2026

This development review starts at `35da3db8` with the local app library
changes present. The replays use host code and simulated timing. No TV was
accessed and no release was produced.

## What the reports establish

Separate the first visible surface after wake, the result of a subsequent
physical Home press and whether Home control remains enabled. For example,
the [C1 follow-up in #741](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/741#issuecomment-7225978083)
describes LG Home on wake and working CYTV on physical Home. The
[G3 follow-up in #702](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/702#issuecomment-7418207336)
confirmed one inactivity standby path. Neither result verifies a new build.

| Report | Observed boundary and prior work | Evidence still missing |
| --- | --- | --- |
| [#923](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/923), OLED55C15LA, 03.51.15, webOS 6.5.0, Root 0.27.0, console | Schema 2 lost controller or broker supervision. [#928](https://github.com/Razdva122/clean-your-tv-lg-webos/pull/928) verified the signed O20N image's Quick Start+ flag handling and shipped a manifest change. | Physical Home after standby and the saved controller state on that C1. Cold boot has separate schema 2 recovery rules. |
| [#983](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/983), 43UR7800PSB, 33.31.75, SDK 10.3.2, IR, Root 0.28.2, Windows CLI | The reported supervisor failed with no shutdown proof. [#984](https://github.com/Razdva122/clean-your-tv-lg-webos/pull/984) and [#1015](https://github.com/Razdva122/clean-your-tv-lg-webos/pull/1015) covered negative sleep and heartbeat work. The latter records exact W23P archive hashes, extraction limits and QEMU checks. | Timing and event order on that TV, first Home and re-enable after emergency release. [#1030](https://github.com/Razdva122/clean-your-tv-lg-webos/pull/1030) added read-only power markers. |
| [#1036](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/1036), OLED48C16LA, 03.53.45, webOS 6.5.3, LG remote, No-root Helper 0.11.12 | Initial readiness passed. Physical Home already failed before standby. [#1040](https://github.com/Razdva122/clean-your-tv-lg-webos/pull/1040) inspected the W21O image for the separate HDMI issue. | No captured first physical press or matching controller and foreground events after wake. [The existing request](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/1036#issuecomment-7609559585) uses the dedicated recording scenario. |
| [#1136](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/1136), OLED55G64LW, 43.22.54, SDK 11.2.0, Magic Remote, No-root Helper 0.11.13, macOS | LG Home after short and overnight standby. The attached export used an alternative Helper. Its 33 processing and two state observations contain string lengths only. They cannot identify which power states occurred. | Original Helper lifecycle and window order on wake. The separate shortcut report describes launches behind a popup. [Helper attribution](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/1136#issuecomment-7801328121) is pending. |

The [LG G6 support listing](https://www.lg.com/uk/support/product-support/cs-OLED55G64LW.AEK)
checked here lists a different regional variant and software. No exact
43.22.54 image was verified. The [comparable W22O investigation](2026-12-05-issue970-ir-home.md)
establishes support for extended foreground replies. The C6 trace there
shows an LG card behind a CYTV popup. Neither image inspection nor a host
replay establishes event order, stacking or response time on a G6. The C1
and UR78 static evidence above was reused. No factory executable can supply
the missing live input and power timing from an owner's standby cycle.

The stale foreground history in [#686](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/686)
and monitor reconnect case in [#1084](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/1084)
are regression context. Automatic startup after a webOS restart, returning
from an app and waking the same controller are distinct paths. Per-issue
active minutes are unknown. This review involved no CI or owner waits.

## Reproduced failures and changes

| Path | Baseline failure | Development result |
| --- | --- | --- |
| No-root power | A rejected subscription could deliver a sleep frame. Standby and Power Off were absent from Helper's sleep states and the recorder. | Only a registered, accepted reply can arm a wake. Repeated sleep stages produce one wake after settled Active. The recorder keeps both fixed names and filters unknown values. |
| No-root app exit and Home | App teardown started Home during standby. A stale LG primary ID could cause extra launches above a popup or another app. A manual Home could leave automatic retries armed. | Wait through the transition. Check the visible windows over stable LG Home before opening or retrying. Fall back to a fresh primary ID on scalar-only TVs. A manual Home launch supersedes pending retries. |
| Root profile | In a modeled supervisor fault, Suspend erased the preceding shutdown evidence. Conversely, an Active Standby frame during power-on renewed it and could hide a live input failure. | Suspend preserves only the remaining lifetime of a proven shutdown. Power-on preparation revokes it. Processing frames cannot finish wake. An emergency exit still disables control. |
| Root compositor | Schema 2 optional lookups could occupy 2.03 seconds between pulses in a simulated slow-success case. An Active snapshot during power preparation allowed a return. A rejected launch during supervised input reconnection retired the controller. | Share the 400 ms lookup budget already used by schema 3. Skip transitional returns. Drop a refused return only for the matching active attempt and reconnecting guardian. Recheck health before the next pulse. |

The [recorded C3 power sequence](2026-11-03-root-standby-power-stages.md)
and [Quick Start+ observations](2026-11-25-release-1.28.0-rc-verification.md#checks-on-the-project-c3)
provide replay inputs. Injected supervisor errors, delayed reads and the
combination with stale foreground events are synthetic. The 2.03 seconds
model three 290 ms reads with 290 ms child cleanup each and one 290 ms
status read. The new budget bounds optional waits, not OS scheduling time.

### Replay against the reported versions

The host loaded the individual source modules with `git show`. The inputs
were identical across versions. The compositor fixture used an active schema 2
intent, a healthy guardian and matching empty foreground replies. The shutdown
fixture used a temporary transaction directory and a fixed session. The
Helper fixture fed one sleep state and one Active event at a time.

| Released source | Input | Released behavior | Working tree |
| --- | --- | --- | --- |
| v1.31.0 `5efec54c`, `c1_keyfilter.py` | 10 ms reads, 290 ms reads, then 10 ms reads during Request Active Standby in separate cases | Return allowed at 70 ms, 2,030 ms and 70 ms | Return allowed at 70 ms, skipped at 400 ms and skipped during preparation |
| v1.32.0 `02eecba4`, `shutdown_state.py` | Active → Active Standby → Suspend → Active | Evidence lost at Suspend, zero wakes | Original evidence retained at Suspend, one wake |
| Same Root source | Active → Active Standby → Active Standby with Prepare Power On → Active | Shutdown evidence still present during power-on | Evidence revoked before final Active, one wake |
| v1.33.1 `bd7ab747` and v1.34.0 `676869aa`, `power-policy.js` | Standby, Power Off, Active Standby and Suspend, each followed by Active | Two of four state names recognized | All four recognized |

These are component replays. The inputs do not identify which state names
or delays occurred on the reporting TVs.

No watchdog deadline, permission, persistent schema or network destination
changed. There is no automatic re-enable after a stop or expiry. Root adds
no wake launch. No-root retains the existing HDMI and Live TV preference.

## Verification

- [No-root controller](../../tests/controller-resume-home.cjs),
  [watchdog and SSAP](../../tests/controller-watchdog.cjs) and
  [window monitor](../../native/prototype/test-screen-watch.cjs) passed
  227 named tests together. The power policy fixture also passed. The
  compiled Helper passed on Node 0.10.15, 0.10.25, 0.12.2 and 23.11.0.
  The desktop Home diagnostic suite passed 18 tests.
- [Power](../../root-edition/tests/test_shutdown_state.py),
  [guarded recovery](../../root-edition/tests/test_wake_lifecycle.py) and
  [compositor](../../root-edition/tests/test_c1_keyfilter_runtime.py)
  regressions were exercised with host fixtures. Tests include repeated
  cycles, stale replies, explicit Off, escape, controller identity changes
  and rejected launch results.
- The runtime profile exposed a Ribbon test that discarded layout writes.
  Its canonical launcher fixture now reads back saved values. The generic
  popup still has empty storage and must launch HDMI from its snapshot.
  All three popup tests passed after the fixture change.
- The remaining `scripts/test.sh tv-runtime` commands ran from the next
  Ribbon test onward. The Root Python suite ran 1,791 tests with three skips
  and no failures. All 257 System Updater tests passed. The final window
  changes were checked with the focused controller and compiled Helper
  suites above. Changed JavaScript passed Prettier.

Actual first screen, physical Home, key release, audio, standby duration,
cold boot, OTA and rollback on the affected TVs remain unverified. Keep
the original reports open. Their previously requested observations are
still needed to attribute a specific field failure.
