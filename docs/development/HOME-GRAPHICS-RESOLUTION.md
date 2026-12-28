# Home graphics resolution (candidate)

Issue #207 separates graphics layout, standard-remote routing and Helper status.
These changes add a 720p layout/build path; they do not establish physical TV or
IR compatibility. The installed Home source is never patched by the new code.

LG's [app resolution specification](https://webostv.developer.lge.com/develop/specifications/app-resolution)
distinguishes 1280×720 app graphics on FHD models from 1920×1080 graphics on UHD
models. App resolution is reported by `window.innerWidth/innerHeight`; video
screen dimensions are not a substitute. `appinfo.json` supports one graphics
resolution per package, not an automatic list of both.

## Runtime layout

Both Home editions retain the same 1920×1080 logical scene. `viewport.js` fits
only `#homeSurface` to the actual viewport, with no enlargement above logical
size. Inputs and upward shortcut navigation convert DOM rectangles back into
scene coordinates. Native browser hit-testing handles the transformed cards.
No routing, saved layout, theme package, input key or recovery state is changed.

Standard Settings, confirmation and recovery panels remain outside this scene
and use the physical viewport and their existing responsive CSS. Scaling the
whole body would shrink their `vh`/`vw` constraints twice. Do not reintroduce the
old installed-body scaling workaround on top of this implementation.

## Explicit HD source builds

Existing default source/release manifests remain 1920×1080. Builders now admit
only the two documented resolutions and leave original source manifests intact.
A compiled Home HD staging directory can be prepared without contacting a TV:

```sh
python3 scripts/tv_web_build.py --input launcher --output build/home-hd --resolution 1280x720
```

The full manual No-root package build accepts the same explicit selection:

```sh
CYTV_GRAPHICS_RESOLUTION=1280x720 scripts/build.sh
```

Root's isolated builder accepts `--resolution 1280x720`; for example:

```sh
python3 root-edition/build.py --output work/root-hd-candidate --version 0.0.1 --resolution 1280x720
```

These are build commands, not installation instructions. Keep the output paired
with its exact manifest/hash and coherent component set. Never patch a signed
payload, substitute equal-version bytes or bypass a baseline/rollback refusal.

## Automatic selection and OTA

The candidate desktop/console and Android installers embed both Home packages
and both complete Root bundles. Before pairing/provisioning/install effects on a
fresh installation, query `getSystemInfo` with `keys: ["UHD"]` on
`com.webos.service.tv.systemproperty`. LG documents this property since webOS 1.2:
[TV Device Information](https://webostv.developer.lge.com/develop/references/tv-device-information).
A successful reply with boolean true or exact string `true` selects 1920×1080;
false or exact `false` defaults to 1280×720. Missing, denied or malformed capability
stops the operation without guessing. Status and retained recovery remain available
without a new capability query.

### No-root popup coverage

On a verified non-UHD **Developer Mode** install, read the current graphics
output before choosing the Home and Ribbon pair. The native popup can keep its
source dimensions even when a regular card is scaled to fill the display.
Fitting the browser content alone cannot enlarge that surface. See the
[W22L investigation and acceptance gaps](../history/2026-12-15-issue1096-popup.md).

The installer sends a bounded Node program through the existing SSH session.
It connects to the local Wayland socket `/tmp/xdg/wayland-0`, enumerates at
most four outputs and reads [wl_output v2](https://wayland.freedesktop.org/docs/html/apa.html#protocol-spec-wl_output)
events. It creates no surfaces, requests no input and changes no settings.
The socket deadline is one second and the SSH command deadline is four seconds.

Only an unambiguous current 1920×1080 landscape output at the origin with
normal orientation and unit scale changes the selection to the existing
1080p pair. A portrait auxiliary output is allowed. A 720p output, missing
access, unsupported protocol, incomplete result or ambiguous layout keeps
the default 720p pair. Model, SDK, firmware and panel dimensions play no role.
See `tv.popup_output` and `tv.graphics_resolution` in the installation report.
The observation cannot confirm how WAM sized the new window.

Root, No-root over Root SSH, signed update feeds and retained recovery keep
their existing selection rules. No package is rewritten to change its size.

### IR Home context

The first IR launch also disappeared from the window list after about two
seconds. Home normally allows two 1.9-second context lookups. If the
first bridge times out and the service still reports a busy channel, both
Magic Remote and IR requests can wait for the service’s five-second request
deadline plus one 120 ms poll. Busy replies start no read. The first free
slot gets at most 1.9 seconds for a fresh lookup. This keeps the original
window pending without another launch. Each reply still needs a current
generation, session and fresh observation.
Back, blur, a newer activation and page hiding invalidate the pending show.
The recording does not identify which service timed out, if any.

### Package integrity and updates

Selection is from a fixed, hashed payload catalogue; the selected package must
have the expected ID, version and `appinfo.json` resolution before personalization.
Root selection uses a complete coherent bundle, not an IPK swap inside an existing
bundle. Personalization preserves the selected resolution and rehashes its data.
Android uses this shared installer logic and verifies the same payload entries.

New OTA clients select independent signed schema-1 HD feeds:
`system-update-root-720p.json`, `system-update-no-root-720p.json` and
`root-update-720p.json`. Existing default feed names retain FHD and their original
schema for published clients. HD public packages have `_720p_all.ipk` names;
this does not change application identity or package architecture. The client
checks the selected signed launcher URL and actual package resolution, so a valid
FHD signature cannot substitute for an HD offer. URL/hash/proof fields are never
rewritten after verification.

The first HD release must increase Home and Root component versions relative to
the published FHD baseline. An HD legacy Home feed (`update-720p.json`) is emitted
only after a genuinely published compatible prior HD rollback package exists;
until then this legacy updater refuses the unavailable feed. The complete System
Updater can use its authenticated actual installed baseline for exact rollback.
Recovery/resume/rollback retain original bytes and proofs, even when those bytes
are FHD; they do not reselect a preferred variant during recovery. Existing
same-version, downgrade, signature, Helper and baseline restrictions stay intact.

Existing independently provisioned Root/System updater code does not acquire the
selector through application OTA. Fresh eligible 1.6.0 setup can provision
System 1.2.0. The explicit replacement path admits only verified 1.1.0/1.1.1;
installed 1.1.2 remains pinned and has no general replacement/migration path in
this candidate. Those clients keep their old channel behavior. Do not delete
state, edit retained code/keys or reinstall to force migration. Keep recovery
and original rollback baselines; any future migration needs a separately
reviewed implementation and exact-package acceptance. See [System updates](../UPDATES.md).
No migration or TV test was performed here.

Actual 720p graphics/package behavior on the reported LJ550T remains pending a
separately agreed owner session. Browser geometry is implementation evidence,
not confirmation of package installation, Home routing, sound, power or OTA.

## Helper status and remote evidence

In the candidate Home Helper panel, **Show diagnostics** displays only the
results of that panel's existing status calls. It does not start Helper, issue
another request or clear an emergency stop. A rejected public SSH request and a
panel request have different caller contexts; neither proves the other result.

The JSON exposes fixed outcomes (`pending`, `success`, `rejected`, `timeout`,
`invalid-json`, `invalid-response`, `transport-error`), a bounded numeric error
code and typed status booleans. `success` means an object reply with boolean
`returnValue: true`, not verified Home interception. Unknown values remain null;
error text, private IDs, logs and request contents are excluded. Share only this
small JSON when requested, with model/firmware, and review it first.

The [passive remote probe](PASSIVE-REMOTE-DIAGNOSTICS.md) is a separate preparation
for a future owner-agreed observation. It cannot validate an IR mapping or repair
routing. Current M-RCU relay selection, key-up, watchdog and triple-Home behavior
are unchanged. Do not enable an arbitrary IR device from a guessed name/code.
