# EF950V icon acquisition and navigation replay — 2026-11-29

Related issue: [#902](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/902),
split from the [owner's successful install/Home/removal report in #152](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/152#issuecomment-7256862864).
Source base: `5aa0eae1` (`release/next`). No TV was contacted or modified.

## Available evidence and fixture limits

The owner used No-root on 55EF950V-ZA, firmware 04.26.35, SDK 2.2.0,
Node 0.10.25, Windows 11, release v1.31.0 / cytv 0.26.0 / Home 1.23.1 /
Helper 0.11.8. Installation, physical Home from Live TV and removal succeeded.
App icons were still missing except Live TV, and each direction press reportedly
took 2–3 seconds to change selection.

The existing installation export contains aggregate icon counts: 23 apps,
0 embedded, 23 fallback, 0 missing URI, 32 rejected URI candidates, 82 failed
fetch attempts, 0 invalid images. It contains neither the actual icon URIs nor
individual fetch exceptions. These numbers alone cannot establish the cause.

Earlier #152 firmware work used stock ARM Node 0.10.25 from EF950V 04.26.35;
its scope and limitations are retained in
[the earlier replay record](2026-11-18-issue152-profile-reconciliation.md).
That process fixture does not reproduce the factory TLS server or TV renderer.
This investigation uses a real loopback TLS server and compiled Home in Chromium,
not a booted firmware image or an EF950V GPU emulator. App IDs/URIs, absent
plaintext resources and UI defaults in these fixtures are modeled. The owner's
active theme, actual artwork paths and rendering cost remain unknown.

## Reproduced defect and correction

SSAP already retries an SSL handshake with the two RSA/AES-GCM suites accepted
by some older LG endpoints. `fetch_icon` always used the default cipher policy.
Pairing could therefore work while HTTPS resource downloads still failed.

The new HTTPS regression serves icon bytes on loopback, once with the default
TLS policy and once per RSA-only TLS 1.2 cipher. A 23-icon inventory succeeds
under the default policy before the fix, but selects fallback on RSA-only
servers. Both RSA cases failed against the original loader; the second-error
propagation regression also failed because there was no retry. With the fix,
all 23 synthetic resource URIs produce embedded artwork under each policy,
with no fallback or failed candidate. This reproduces a concrete loader defect,
not the owner's exact 32/82 candidate counts or confirmed live-device cause.

The correction reuses `tv_context(compatible=True)` for one retry of the same
HTTPS URL, only for an SSL error wrapped by urllib. It retains the TLS minimum,
security level, host/URI admission, no-proxy/no-redirect policy and read limit.
HTTP errors, timeout/refusal and established-response read errors do not trigger
this retry. On-TV refresh code is unchanged. The fix is not yet released.

## Navigation result

`tests/ef950-navigation.cjs` supplies 23 synthetic apps with the actual CYTV
fallback PNG, 1920×1080 viewport, five columns and no input devices. It executes
40 alternating direction presses in each of two profiles: current APIs and
missing `inset` / `Array.findIndex` / `Object.assign`. All external HTTP requests
are aborted. Chromium's CPU is throttled 6×; animations remain enabled.

Every press changes the selected tile synchronously. The initial run measured
maximum handlers of 8.0 / 6.2 ms and two-animation-frame intervals of 32.5 /
32.1 ms respectively, with no script errors. Timing is host-specific and is
reported rather than asserted as a hardware performance threshold. The existing
legacy UI test also passed the prefixed-only WebKit model. The existing render
cost test passed for both editions.

The reported 2–3 second navigation delay was **not reproduced**. No speculative
navigation or animation changes are included. Icon collection runs during
inventory acquisition; this replay does not establish a shared cause for key
latency. Actual TV rendering and the selected theme need separate evidence.

## Reproduction and checks

Run in the project's populated Python environment and npm checkout:

```sh
python -m unittest discover -s tests/cytv -p 'test_tv*.py'
python scripts/tv_web_build.py --input launcher --output build/legacy-ui
TV_WEB_DIR=build/legacy-ui node tests/ef950-navigation.cjs
TV_WEB_DIR=build/legacy-ui npm run test:legacy-ui
node tests/themes/render-cost-ui.cjs
```

The focused Python run passed 53 tests, including real loopback TLS/HTTPS.
The browser commands passed. Loopback socket binding and browser startup needed
host sandbox permission; no TV credentials, discovery or device operations were
used. This work does not establish post-fix physical acceptance, a confirmed
navigation fix or general EF950V compatibility. The existing request in #902
remains useful for distinguishing remaining local-file/resource-path problems.
