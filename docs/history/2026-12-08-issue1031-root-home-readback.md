# Root removal Home readback on OLED55C16LA

The public [#1031 report](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/1031)
records Windows AMD64, cytv 0.27.1, Root removal, and an LG OLED55C16LA on
firmware 03.53.45 with Node 8.12.0. The installed Root component versions and
remote model are unknown. SSH passed. Removal remained at
`original-writers-fenced` during `recover` with `ValueError` in `home-readback`.
The owner reported that physical Home opens LG Home and the arrows work. No
original-device access, removal retry, standby, reboot or rollback was run.

## Offline reproduction

The official [LG archive](https://www.lg.com/uk/support/product-support/cs-OLED55C16LA.AEK/)
passed ZIP integrity testing. ZIP SHA-256 is
`48f40bcf67dbd4fcf2d15963c62ffe0d627b18618015e79a054a55c394259398`.
The EPK SHA-256 is
`a015e1686121e59c0bed3a5aa76e6e17ffca274bd1afcca21ef4940ea8a71391`.
Pinned epk2extract
[`a0ccd8a4`](https://github.com/openlgtv/epk2extract/tree/a0ccd8a4b4f48d05675a4cddd233f8780ee36767)
reported 248 verified segments for `03.53.45.01-HE_DTV_W21O_AFABATAA` in a
container with networking disabled. RootFS supplied the native LG Home
executable and manifest. The shipped 15-entry filter chain passed CYTV's
stock-chain validator. Executing the factory key handler with modeled Qt globals
produced an explicit LG Home launch with `activateType: home` and
`launchType: homeKey`. The factory settings file contains no `defaultApps` key.
The replay does not query the live settings database or retained removal state.

Released v1.33.1 source (`bd7ab74`) reproduces the same generic report with
modeled missing settings and an ineligible retained operation, malformed
`defaultApps`, or a CYTV profile destination. Explicit stock settings and stock
profiles pass the same check. The new coordinator report distinguishes the
refusals without accepting a new route or changing ownership checks. The
worker regression fails against the old reporting path and passes with the new
reason. The host test checks the reason in the exported report and the removal
of raw fields.

Which live check refused the reporter's pending operation remains unknown.
The readback needs the current `defaultApps` and system profile outcomes and,
if the settings are absent, the retained operation's eligibility for the
alternate stock proof. No source-level removal fix or device acceptance is
claimed. The webOS 5 ribbon path in [#1027](https://github.com/Razdva122/clean-your-tv-lg-webos/pull/1027)
applies to a different release item.
