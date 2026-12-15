# Stock Home over content during Root removal

The public [#440 screen readings](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/440#issuecomment-7040820796)
show SAM retaining the content app while Surface Manager adds
`com.webos.app.home` with `_WEBOS_WINDOW_TYPE_HOME` above its CARD on display 0.
The owner [identified the content as YouTube](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/440#issuecomment-7041417886).
The probe hid its app ID, so test fixtures use a synthetic content ID.

The TV is LG 65NANO926PB, firmware 03.34.55, webOS 6.3.2, with a physical Home
button of unspecified remote model. The retained Root attempt used runtime
0.19.5. Explicit removal with the macOS ARM64 cytv 0.20.7 installer reached
`runtime-restore`, then `ui_release_failed / stock-foreground-unverified`.
The owner has preserved the pending removal. Successful cleanup and fresh Root
activation on this TV remain unverified.

## Offline investigation

The [LG support page](https://www.lg.com/fi/tuki/product/lg-65NANO926PB.AEU)
lists 03.34.55 in its history but currently links the newer 03.53.45 archive.
The exact 03.34.55 image was unavailable through that page. Earlier W21
03.53.45 investigations establish comparable factory components, but do not
establish this firmware's current foreground reply. No new firmware extraction
or execution is claimed. The owner's two bounded readings supply the live
response shapes replayed here.

## Correction and scope

Schema 3 webOS 6 removal after a failed UI-release acknowledgement can accept
exactly two surfaces: stock Home of type HOME and the CARD matching SAM's
content app. Home must be visible on the main display, with the existing
visibility defaults for omitted fields. CYTV apps, Helper, Live TV, screensaver,
additional surfaces and ambiguous display fields do not qualify for this path.
The existing webOS 5 Live TV path continues to use its factory-handler proof.

The new path requires a stock vendor filter chain, a second matching SAM reply,
fresh stopped native proof with the same token and an unchanged final chain.
The coordinator retains the original operation, ownership and package checks.
No additional TV file, endpoint, permission or setting is introduced.

Tests replay the reported surface shape through runtime restoration, including
the isolated child and compiled native guard. Negative cases cover hidden or
missing Home, wrong window type, extra surfaces, project apps, display ambiguity,
foreign filter chains, changed SAM/chain/native attempts and ordinary Restore.
The coordinator replay checks eventual verified cleanup after its modeled
restart and preserves the original failed request. TV bus replies and restart
are modeled, leaving original-device acceptance outstanding.

## Verification

- The new runtime replay failed at `stock-foreground-unverified` before the fix.
  All 64 compositor runtime tests pass with the correction.
- All 113 clean-removal tests pass, including the content/Home coordinator replay.
- All 52 native guardian tests pass. Their macOS fixture requires `ps` access;
  the sandboxed run failed because the sandbox denies that process read. The
  same suite passed when that host restriction was lifted.
- Independent review found no blocking findings. The late-chain-drift regression
  was corrected to mutate during the second SAM observation and passes.
- `git diff --check` passes. The exact firmware and owner TV were not executed.

## Follow-up on 2026-12-13

The [owner's v1.34.0 result](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/440#issuecomment-7671614935)
confirms completion of the pending removal on the second attempt. After a
restart, fresh Root setup completed and physical Home opened Clean Your TV.
After another restart, physical Home opened LG Home and the report showed
`explicit_off`. The report covers the same 65NANO926PB on 03.34.55, SDK 6.3.2,
with macOS ARM64 cytv 0.28.0 and Root 0.30.0. The restart method and remote
model are unknown.

The schema 3 compositor package installs without Root Updater. Its private
startup guard looked for the updater's package record and accepted standalone
proof only after a legacy Beta migration. Both fresh installation paths
therefore failed to write the normal boot marker. Without that marker, even a
previously authorized session falls back to LG Home. The native restore path
can record `explicit_off` during that fallback.

The host regression reproduces the missing marker and checks that a verified
install supplies it to the next session even with a reused kernel boot ID.
The cleanup regression uses the coordinator's actual completion record and
the generated compositor package. The marker alone cannot enable Home.
The independent settings, shutdown, failsafe and stop checks still apply.

The exact image remains unavailable as described above. The comparable
[W21 investigation](2026-12-08-issue1031-root-home-readback.md) cannot establish
the live Home setting or shutdown support on this TV. Those checks are
[requested separately](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/440#issuecomment-7673594228).
Reboot routing with the change, standby, sound, updates and rollback remain
untested on the reported device.

## Settings readback on 2026-12-15

The [owner's read-only result](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/440#issuecomment-7735354400)
shows no normal boot marker, no failsafe, a recognized systemd shutdown
probe and a resume-capable guardian. Both Settings queries returned
`settings-rejected`. The released classifier maps every negative reply to
that category. The earlier reports confirm an absent System Profile service
but do not contain the underlying Settings error. The missing marker fix in
[#1087](https://github.com/Razdva122/clean-your-tv-lg-webos/pull/1087) cannot
grant continuation if Enable dropped the session before reboot.

The [LG API reference](https://webostv.developer.lge.com/develop/references/settings-service)
documents an error for undefined keys. A [webOS 6 device in #830](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/830#issuecomment-7238527466)
reported the exact missing-key reply. Replaying that reply for the two
selectors yielded the two reported categories on v1.34.0. On the integration
base, Enable worked but left the active intent without a session.

### Factory comparison

The [LG support page for 65NANO926PB](https://www.lg.com/fi/tuki/product/lg-65NANO926PB.AEU)
listed 03.34.55 in its history. Its [available LM21U archive](https://gscs-b2c.lge.com/downloadFile?fileId=vipfhd61EEP00cPD66MWw)
contained 03.60.96.01-HE_DTV_W21U_AFADATAA, SDK 6.6.0. ZIP integrity
passed. The ZIP SHA-256 was
`70781b32f15ae9a551da5d98f934b172096c56d2b651de15d9063e09a6ddbc96`
and the EPK SHA-256 was
`2d140e676fa655005f7f9f7f5832be2ef1e8a30be9b06242d1aafb9cc640cc8c`.
The [pinned epk2extract build](https://github.com/openlgtv/epk2extract/tree/a0ccd8a4b4f48d05675a4cddd233f8780ee36767)
ran offline with signature checks enabled and logged 202 successful
verification messages.

The factory default settings file contains no `defaultApps` key. The LM21U
device layer does not override the 15 base key filters. The system-key
script SHA-256 was
`3e6a31ecb65cac7a55adb38ae5c6ceed96675a13d2ae18212a825ccebc0d5743`,
matching the [W21A replay](2026-12-04-issue954-no-root-focus.md).
With simulated Qt globals in an unprivileged offline Node container, the
actual factory handler requested `com.webos.app.home` with `activateType=home`
and `launchType=homeKey` on short Home release from content and Live TV.
At LG Home there was no additional launch. The other accepted handler is
the [03.53.45 W21A replay](2026-11-24-issue687-ir-home.md).

### Scope and limits

Schema 3 webOS 6 can use a verified factory route only on two exact
undefined-key replies. The protected base list, live chain and recognized
script must agree. The session receipt pins the native Home digest, ordered
filters and script to the activation. A changed route, missing receipt,
failed read, safety stop or missing startup proof cannot rearm Home.

Host replay with the extracted base, native digest and handler passed
Enable, two boot transitions, Off and another boot. Settings replies,
volatile sessions, input and guardian retirement were modeled. The live
database error and handler on 03.34.55 remain unknown. No installation,
physical restart, standby, update or rollback of this patch was performed
on the owner's TV. The earlier #1087 feedback archive lacks this change.
