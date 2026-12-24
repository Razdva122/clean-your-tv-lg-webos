# IR Home handoff from an app, 2026-12-16

## Device evidence

On the reported LG 32LQ631C0ZA (firmware 04.60.92, webOS SDK 7.6.0,
standard IR remote, No-root Developer Mode, macOS arm64), one short Home
press should show CYTV promptly and leave it usable.
The [new reply](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/1084#issuecomment-7768798367)
reports LG Home for 7–9 seconds, then stable, fullscreen CYTV. CYTV
was also fullscreen at power-on. Standby and cold boot cannot be distinguished.
The [requested build](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/1084#issuecomment-7724526318)
was 1.34.1115 (cytv 0.28.7, Home 1.25.0, Helper 0.11.13 test payload).
The reply did not independently identify the installed versions. This build
predates [automatic popup selection](2026-12-15-issue1096-popup.md).

The [earlier single press](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/1084#issuecomment-7676147267)
on v1.34.0 reached LG Home before the first launch at +380 ms. SAM accepted
at +566 ms. The popup was listed at +807 ms, absent at +2880 ms and listed
again at +6899 ms after a second request at +6725 ms. The first launch
in this recording precedes the 700 ms fallback. A late LG transition cannot
explain that particular ordering. The old recording lacks context outcomes.

The [factory Home handler replay](2026-11-24-issue687-ir-home.md) established
a competing LG launch on a comparable platform. The [W22L investigation](2026-12-15-issue1096-popup.md)
could verify popup geometry on the same software revision. Neither provides
live foreground subscription timing for the owner's TV. A [single recording
on the existing setup](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/1084#issuecomment-7769667890)
can distinguish one slow launch from a retry and relate it to the first
context request. The [UT report](https://github.com/Razdva122/clean-your-tv-lg-webos/pull/1127)
shares a symptom only.

## Reproduction and change

When LG's subscription update arrived after the IR fallback had dispatched
Home, Helper treated it as navigation away. It invalidated the generation
already sent to WAM. The renderer rejected the first context and hid.
Recovery could then wait for the six-second cold retry.

Keep the generation only for the same pending IR launch from the same
source, within its existing 2.5 s opening interval. Consume the pending
player intent on arrival of LG Home. The renderer still needs a fresh
validated reply. No changes to press handling, timers, popup sizing or
retry limits. Rebuild Helper from source for device testing.

Run `node --test tests/controller-resume-home.cjs`. The late cases failed
on the [feedback source](https://github.com/Razdva122/clean-your-tv-lg-webos/commit/9ce6d4a63362ae49a6db4c2271ac56e81f07e297)
and on `f2679cab`. Checks include LG Home before or after SAM acknowledgement,
an in-flight foreground read, an empty transition, cancellation and expiry.

In a separate virtual replay the real controller, renewal broker and
No-root window ran with simulated I/O, a 1 ms clock and immediate foreground
reads. Use the first and second launch-to-acknowledgement offsets of 186
and 47 ms, and assume WAM delivers the requests at the popup listing
offsets of 427 and 174 ms. Model the popup as visible after activation.

| LG subscription after press | 1.34.1115 activation | Patched activation |
| --- | --- | --- |
| 380 ms | 1207 ms | 1207 ms |
| 699 ms | 1201 ms | 1201 ms |
| 701, 740, 780, 820, 860, 900, 940, 980, 1020, 1060, 1100, 1126 ms | Hide at 1202 ms, retry at 6800 ms, activate at 7024 ms | Activate at 1202 ms, no retry |

These measure calls to `activate()` under simulated timing. They cannot
establish TV paint time or the cause of the latest delay. The 229 controller,
watchdog and renderer tests passed, as did 18 Home report tests and the
compiled Helper runtime on Node 23.11.0. Combining the diagnostic changes from
[#1124](https://github.com/Razdva122/clean-your-tv-lg-webos/pull/1124) at `0a83abde`
in an isolated copy passed 231 controller, watchdog and renderer tests.

No TV was accessed. Physical acceptance, audio, standby, cold boot, OTA
and rollback remain unverified. Active minutes per phase were not separately
measured. The request for a recording remains open.
