# C1 cold boot and G6 streaming shortcuts, 17 December 2026

Local development on `35da3db8` with the [standby changes](2026-12-17-home-standby.md)
already present. No TV access, publication, or release acceptance. Active
analysis, coding and verification minutes per issue are unknown. No CI or
owner waits were part of the checks.

## C1 Root recovery after a cold start

[Issue #923](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/923)
reports an OLED55C15LA, firmware 03.51.15, webOS 6.5.0, v1.31.0,
Root 0.27.0, console installation. The host OS, installer component
version and remote model are unknown. The owner expected the next physical
Home press to open CYTV after boot. LG Home remained active. Quick Start+
was tested both ways. A manual Enable at startup was temporary and a later
lease expiry disabled routing again.

The [original factory-filter replay](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/923#issuecomment-7335685033)
and [signed O20N inspection](https://github.com/Razdva122/clean-your-tv-lg-webos/pull/928)
cover the reported firmware. The old code at `5efec54c` selected schema 2
on C1 and required schema 3 for boot continuation. The missing updater
record also prevented a normal boot marker. Quick Start+ retention shipped
separately. A cold start recreates the controller.

[LG's OLED55C15LA listing](https://www.lg.com/no/support/product/lg-OLED55C15LA.AEU)
includes 03.51.15 in its history and offered 03.53.45 for download.
The exact older image and extraction tools were unavailable locally.
The [comparable W21O 03.53.45 inspection](2026-12-08-issue1031-root-home-readback.md)
records the signed segments, hashes, stock chain and direct LG Home handler.
It cannot establish the exact older handler digest or input enumeration
time. The new tests use a synthetic factory digest. Production digest checks
are unchanged.

Fresh C1 setup already uses capability-based admission and the verified
standalone deployment path can mark a normal boot without Root Updater.
The [startup guard test](../../root-edition/tests/test_startup_guard.py)
now follows direct C1 deployment through selection and marker creation.
An unfinished deployment, a stale session or failsafe cannot grant rearm.

On schema 3 the first input probe could fail before the native guardian
had a chance to wait for the remote. The [runtime tests](../../root-edition/tests/test_c1_keyfilter_runtime.py)
reproduced this failure. A normal boot can now wait up to eight seconds for
an absent or disappearing remote outside the operation lock. The ordinary
admission and stock-route checks then run again. A simulated CLI Enable
followed by two boot callbacks with late input produced one rotation and
one filter write. Off, session replacement, a missing normal marker, ambiguous
input, permission errors and timeout prevented reactivation. Input timing
on the reported TV remains unknown.

Schema 2 keeps its persistent filter recovery rules. With exactly the owned
filter entry ahead of a structurally valid LG chain and its file present,
the installer now explains how to restore LG Home before reinstalling.
It never removes a filter based on that hint or bypasses verification.
The [reinstallation procedure](../MAINTENANCE.md#root-reinstallation-through-the-installer)
requires confirmation and clears CYTV preferences. After fresh setup the
selected backend and authorized session still determine boot eligibility.
The first visible input and the result of a physical Home press are
independent. No automatic launch over HDMI was added.

## G6 No-root foreground handoff

[Issue #1136](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/1136)
reports an OLED55G64LW.DEUQLJP, firmware 43.22.54, SDK 11.2.0, 2026 Magic
Remote, No-root Home 1.25.0 and installer 0.28.0 on Apple Silicon macOS.
The original Helper 0.11.13 and TheoGal 1.2.2 were tried separately.
The [follow-up](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/1136#issuecomment-7800775709)
reports that Back revealed the last streaming app, while opening YouTube
from its tile dismissed Home immediately. The attached report used the
alternative Helper. It does not identify the active Helper for the shortcut
observation or give the corresponding window sequence.

The [available LG listing](https://www.lg.com/uk/support/product-support/cs-OLED55G64LW.AEK)
covers a different regional variant. No exact 43.22.54 image was verified.
The [comparable W22O inspection and SDK 11.2 C6 trace](2026-12-05-issue970-ir-home.md)
show why a primary app ID can be insufficient. They cannot establish G6
subscription permissions or the actual window order. The host replay loaded
the v1.34.0 controller from `676869aa` with the existing controller fixture.
After a Home press and popup context, synthetic YouTube, Netflix and Amazon
foreground changes produced no handoff. The original window relied on its
own launch callback or dismissal.

The development Helper observes a change to YouTube, Netflix or Prime Video
through its existing SSAP connection. The candidate requires an extended
subscription and matching one-shot reads of a single visible card under
the same CYTV popup. The first confirmed card only sets the baseline.
The timestamp starts at the confirming request. A delayed scalar notification
cannot establish the change. Missing popup generation on physical Home,
an unavailable read or an ambiguous layout leaves Back available. Test IDs
include [Amazon's common ID](https://driverstore.rticontrol.com/driver/lg-ip)
and [a regional Prime Video ID](https://community.openhab.org/t/lg-webos-binding-list-of-apps/61092).
The prior player, an ambiguous layout and other apps cannot trigger the
shortcut handoff. The [Home service](../../renewal-service/service.js)
accepts only the canonical Home caller. A checked, replaceable channel
record carries the session, generation and event time. The visible window
rejects mismatches, replay and events older than 1.5 seconds. A tile launch
keeps its own acknowledgement path. A failure renews the observation.
There is no new key binding, pairing flow or network destination.

## Checks and outstanding evidence

- 114 compositor tests and 189 additional setup, installer, translation,
  startup and recovery tests passed. The reinstall hint fit the Qt wizard
  at 900 × 680 in all 13 languages.
- 247 controller, watcher, storage, policy and related tests passed. Two
  preload regressions initially treated every subscription as a context
  request. The fixture now distinguishes the calls and verifies a subsequent
  streaming handoff through the same window. The separate window suite
  passed 24 cases. The service jail and real directory watcher tests passed.
- 14 Chromium scenarios passed against a local 1080p generation 2 Home
  package with simulated webOS events, including transparency after an
  external launch. After adding service cancellation, a package comparison
  showed that only the renewal service entry changed. All browser inputs
  were byte-identical. The final development IPK SHA-256 was
  `55c67eca4276f99b585c6eee32c4ea496e468592d4a7f35d919e5cebace4f091`.
- The compiled Helper and Home service ran on Node 0.10.15, 0.10.25,
  0.12.2 and 23.11.0. The final IPK service delivered an atomic file update
  through a simulated LS2 subscriber on all four runtimes. Changed JavaScript
  passed Prettier.

Both reports remain open. The [requested C1 post-wake observation](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/923#issuecomment-7335685033)
and [G6 Helper attribution](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/1136#issuecomment-7801328121)
are outstanding. Device acceptance still needs a fresh C1 cold start and
physical Home with a verified resumable installation, and all three physical
shortcuts on G6 with the matching Home and original Helper builds. A shortcut
that produces no observable foreground change cannot be inferred. No claims
are made about third-party Helpers, startup delay, audio, OTA or rollback.
