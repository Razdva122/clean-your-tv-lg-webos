# W17M recovery activity callback, 28 December 2026

## Report and scope

The owner of the LG 60UJ6050-UA (firmware 06.10.55, webOS 3.9.3, SDK 3.9.0,
Node 0.12.2, remote unknown) in [#410](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/410)
granted SSH access for a read-only inspection and bounded probes. The TV
retained Root Beta 0.30.0 from the Linux x64 CLI 0.28.0 installation. The
deployment record stopped at `provision-finalize-starting`; the private
failure record names phase `register`, reason `failed`, `Activity readback
mismatch`. Startup state was `starting` with milestone
`status-response-returned`.

## Observations

All probes used the factory `luna-send`, `ls-control` and the hub's
`isCallAllowed` oracle. No factory role was edited. The one temporary
change to the package's own developer API file was restored byte for byte
and verified by checksum.

| Check | Observation |
| --- | --- |
| Creator | `activitymanager/create` with the caller name `com.palm.lunasend` returned an activity ID. The anonymous caller received error 13. |
| Callback permission | `com.palm.activitymanager` is a legacy-role client (`roles/prv`, outbound `*`) without a client-permissions entry. The oracle allowed it to reach `lease/c1Lease` and `bootManager/getBootStatus` but denied `service/boot` and `service/status`. The package publishes `boot` only through `activities.callbacks` and `recovery-check`, which this Activity Manager does not hold. |
| Activity lifetime | After each create, `bootd` recorded the Activity Manager's `getBootStatus` subscription, the hub launched the recovery service, and the activity disappeared from `list` within seconds. The legacy Activity Manager treats a permission-denied callback as a permanent failure and cancels the activity, so the installer's readback finds nothing. |
| Service permissions | The recovery service was denied `activitymanager/adopt`, `complete`, `create`, `list` and `cancel`. The stock `webos-service` library adopts `$activity` before emitting a request and drops the request when adoption fails. |
| Callback with `boot` in `private` | With `service/boot` temporarily added to the package's own `private` group, the oracle allowed the callback and the hub launched the service for the activity. The handler still never ran because adoption was denied; the service idled out and the Activity Manager relaunched it in a loop until the probe activity was cancelled. |

## Changes

- The W17M (Palm recovery) plan publishes `service/boot` in the `private`
  group that the legacy-role Activity Manager can reach, as the lease
  methods already do.
- Only the primary service's non-subscription `/boot` request from
  `com.palm.activitymanager` can use local tracking. Check root, the private
  Palm registration, callback parameters, positive safe integer ID and
  activity name when supplied. The ID is local to the delivery. As in
  [registration](../../root-edition/activity.py), never pin it across boots.
- Each matching dispatch uses its own local activity under the existing
  `--disable-activity-creation` option. The vendor response releases that
  local activity. Other requests and the compositor retain the shared
  manager unchanged.

## Offline follow-up, 29 December 2026

The pinned LG download returned HTTP 403 to the archive probe. A comparable
W21P 03.53.46 factory `webos-service` replay used the actual dispatch,
`Message.respond`, activity bookkeeping and idle timer with synthetic LS2
messages on macOS. Three pairs of overlapping deliveries reused one numeric
ID, including the continuous path. Each pair retained one local activity
after the first reply and restarted the idle timer after the second. All
six replies completed without a bus-side adoption or completion. The replay
also passed with the compiled hook on Darwin x64 Node 0.12.2 under Rosetta.
This checks the request lifetime on that library. The W17M dispatcher,
sender identity and local creation behavior still require confirmation.

## Limits

The combined change has not run on the TV. The register phase, boot
recovery and persistence of the activity across a cold boot remain owner
acceptance cases. The probe-triggered launches rewrote only the service's
own pid records. No physical Home, standby, OTA or rollback case was run.
