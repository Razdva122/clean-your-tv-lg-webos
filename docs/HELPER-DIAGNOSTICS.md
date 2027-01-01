# Home Helper diagnostics

## User workflow

In the desktop installer, open **Maintenance → Advanced**, select **Home button
diagnostics** and choose **Run selected maintenance action**.
On Android, open **Maintenance → Home button diagnostics**.
Choose the TV and No-root connection using the existing connection flow.

1. Open an app on the TV and continue when ready to record.
2. When prompted, press physical Home once, then leave the remote untouched.
   Keep the installer open until it asks what appeared, usually about a minute.
3. Select **Save report** (desktop: **Save diagnostic report…**) and attach the
   resulting single JSON file to the issue. Say which app stayed visible.

If the desktop installer cannot confirm the start of recording, leave the
remote untouched. Choose **Save diagnostic report…** on that result screen.
The installer may show that Helper was stopped when checked. A saved exit
can belong to an earlier session. Keep the current setup while the report
is reviewed.

No terminal commands, manual log collection or separate C5 Helper are required.

### Capture a problem after waking the TV

Keep Home Helper enabled. Start recording and wait for the prompt to press Home.
For a wake test, use Power to turn the TV off and back on while the installer
stays open. Reproduce the problem as soon as Home appears. The installer can
reconnect to the same TV and continue collecting the original session after
Helper restarts. Keep the installer open until it offers the report. A wake
capture can take just over three minutes. If the capture remains incomplete,
save the report and note what appeared on screen.

This workflow requires both the installer and Helper containing the bounded
restart recording protocol. Updating the installer alone cannot preserve a
request that an older Helper clears at startup.

## Release handoff

[v1.1.0 stable](https://github.com/Razdva122/clean-your-tv-lg-webos/releases/tag/v1.1.0) contains Helper 0.6.19 and cytv 0.3.0 with this diagnostic workflow. Download the stable installer for new feedback. Helper 0.6.19 still needs physical-TV acceptance; diagnostic capture alone does not establish that C5 or another model is fixed. The earlier v1.0.3 diagnostic baseline was Helper 0.6.18 / cytv 0.2.16.

Send the reply below only after a normal release candidate contains both the
updated Helper and installer. Published Helper 0.6.17 does not contain this mode.
The normal release process selects a new Helper version and builds it from source;
the build deliberately reuses the immutable published IPK for pinned 0.6.17.
Do not overwrite or relabel that baseline. Check the actual RC export on a TV
before sending the reply and link that RC in the comment.

## Implementation and report meaning

The ordinary Helper starts with an opt-in 60-second observation window. It adds no
launches, retries, input grabs or extra SSAP connection. The existing control
channel handles `diagnostics-start` and `diagnostics-stop`; the installer handles
these automatically. A random session ID separates each capture from old logs.
A new installer requests a three-minute lifetime. Helper converts it to an
expiry using the TV clock and persists it before acknowledging recording.
This avoids depending on the computer and TV clocks matching.
Helper preserves only a valid, unexpired diagnostic request during control
initialization and resumes it before startup launch requests. The same-process
standby path retains recording until wake, followed by a fresh observation
window within the original three-minute limit. If the first Home arrives
near the end of an active window, Helper keeps recording for up to 15 seconds
after the press to capture late window samples and renderer replies. The
original expiry still applies. Later presses do not extend the window.
Requests without an expiry
retain the legacy one-minute behavior. Expired requests and unrelated commands
are cleared during startup as before. Completing a capture removes its saved
request so a later Helper restart does not resume it.

Records include recognized Home presses, correlated launch requests and replies,
foreground observations, periodic samples, monitor status, and routing state.
Restarted controllers emit `resumed` with the same capture nonce and include
their process ID in each diagnostic record. Power events identify the observed
state. The export also includes successful SSH read and reconnect attempt
counts plus elapsed capture time. These fields distinguish a disconnected
collector from a readable log whose diagnostic session stopped producing data.
The controller start record advertises `diagnosticsSchema: 1`.

For No-root Home, `presentation-context` records show when Helper read a
window request (`requested`) and whether it wrote a session grant (`replied`),
rejected an obsolete read (`superseded`), had no grant (`unavailable`) or
failed to write the response (`write-failed`). Both records carry the latest
`launchSequence` at read time, which can be zero during preload. A sequence
can include background checks. For a guarded webOS 5 fullscreen request,
`generationMatched` compares its generation with the tracked Home launch at
read time. A mismatch can indicate a late request. An absent field leaves
the association unknown. A written reply alone cannot establish that the
window received it or became visible.

While a capture is active, Helper also requests `extraInfo` on the existing
paired SSAP connection. A `foreground-windows` record includes the TV timestamp
and a bounded list of app IDs and window types. The list can show a Home
surface over an app, but an absent surface may be missing from the TV's
reported state. Older reports or unsupported firmware may lack these records.
The normal foreground subscription still drives routing.

During a physical Home recording, match records by controller PID,
Home sequence and launch sequence.

- `home-window` samples the existing SSAP connection about 0.8, 2.2 and
  4.2 seconds after dispatch, even if the foreground card never changes.
  `overlay` and `listed` identify a reported CYTV overlay or another CYTV window.
  `hidden` includes obscured windows. `not-listed` means a nonempty window
  list omitted CYTV. `unavailable` means there was no usable list.
- `presentation-outcome` reports the renderer's choice of `full` or
  `overlay`, or why it dismissed a pending lookup (`timeout`, `busy`,
  `superseded`, `late` or `invalid`). This is best effort. A closing
  window can lose its final message. The same-package renewal service
  overwrites one private channel record, `presentation-outcome.json`,
  with a per-launch random identifier and the fixed outcome only. Helper
  checks for a match through about 6.2 seconds after dispatch. If the result
  is still missing, it checks the local record once more at about 10 seconds.
  This allows for a late renderer decision without another window request.
  The observation time is when Helper read the result. The identifier stays
  out of the export. New presses or launches retire pending observations.
- `presentation-dismissed` means Helper accepted a dismissal for the
  active generation. A failed lookup can close before a generation is granted.

Neither a renderer decision nor a window listing proves visible pixels.
Keep the owner's observation separate. Earlier builds, including the
1.34.1084 test installer, lack these observations.

For #1167, updated Home, Helper and installer builds also report
`presentation-progress`. Match the controller PID and launch sequence as
above. Read the last snapshot for that launch. The window sends each snapshot
without waiting for a reply, including before the renderer is installed.

| Last observation | Interpretation |
| --- | --- |
| `windowStage=unobserved` | Helper saw no matching progress by its last check at about 10 seconds. An undelivered launch, lost telemetry or an older Home can look the same. |
| `received`, `rendererReady=false`, `cancelledBy=blur` | The pending launch lost focus before rendering. |
| `received`, `rendererReady=false`, `cancelledBy=hidden` | The document became hidden before rendering. A page exit is recorded separately as `pagehide`. |
| `context`, `contextTimeouts=2` | Both context lookups timed out in the window. This can survive loss of the final `presentation-outcome`. |

`launchEntry` distinguishes initial launch parameters (`initial`) from
`webOSLaunch` (`launch`) and `webOSRelaunch` (`relaunch`). `status` marks the
cold readiness check on applicable TVs. `context` marks the attempt to call
the service. Check `presentation-context` separately for receipt by Helper.
The count includes only context bridge timeouts. A single observed timeout
does not establish the result of the retry. A cancellation during a lookup
retains its stage and the renderer readiness at that stage.

The Home-only `presentationProgress` service method replaces a single private
`presentation-progress.json` record (up to 256 bytes) outside the control
queues. It uses the same per-launch token as the outcome, with a separate
file so neither replaces the other. The token stays out of diagnostic events
and exports. Helper reads changes on its existing outcome checks. Fast
transitions can coalesce. A new press, a new launch or a stopped capture
can end observation early. The progress and outcome paths share the TV
message bus and can both fail. Ordinary launches without a trace send no
progress messages.

Foreground samples use the existing subscription cache and carry its age; they
are not new queries. A blank app ID is a transition, while null means unknown.
A successful launch reply is only an acknowledgement. Unavailable monitoring is
reported explicitly. Neither an old observation nor a successful launch reply
proves which app became visible after Home.

The installer waits for confirmation that recording started, stops on cancellation,
and requests a stop after collection. Helper also expires the window independently.
It exports only allowlisted fields from the matching session into one private
JSON file. No credentials, addresses, full app inventory, raw logs or arbitrary
error text are copied. The report does include the observed application IDs and
timing. `complete` means the window expired, not that Home worked; check for an
actual Home event and usable foreground observations before drawing conclusions.
The desktop installer reports a missing start acknowledgement as unconfirmed.
It reports an inactive Helper only when a failed or stopped state agrees
with an explicit indication that the controller was not running.

## Draft reply for #12 — send only after the RC is available

Thanks for the logs. They show Home events reaching the Helper and successful
launch acknowledgements. We need to see which app actually becomes visible next.

The linked release or release candidate includes a simple diagnostic tool in the normal
installer. Please update both the installer and TV components using the RC linked
in this reply, then:

1. Open **Tools → Home button diagnostics** in the Android app (on a computer:
   **Maintenance → Home button diagnostics**), connect to your TV, and follow the
   prompts to start recording.
2. When prompted, press **Home once**, then leave the remote untouched and keep
   the installer open until the result prompt. Note what stays on screen.
3. Tap **Save report** and attach that single JSON file here. Tell us whether you
   saw Clean Your TV, LG Home, the original app, or a black screen.

No terminal commands or manual log collection are needed. The report contains
app IDs and timing, but no pairing keys or private connection details.

<a id="watchdog-recovery-unpublished-candidate-155"></a>

## Watchdog recovery (Helper 0.6.20, #155)

No-root Helper 0.6.20 distinguishes transient watchdog timeouts from an
emergency stop. Relay timeout 20 writes `state/watchdog`; the controller writes
the same latch before killing an unresponsive relay. Either this latch or
`state/blocked` prevents a new automatic controller/boot launch. A dead controller
therefore cannot cause an unattended restart loop. Explicit **Start Helper**
clears both latches, as the deliberate recovery action.

A surviving controller can recover timeout 20 or its own confirmed watchdog
SIGKILL. Recovery waits for the old process and its stdio to close, runs the
exclusive relay cleanup with a 2.5-second deadline, then waits 1.5 seconds before
starting a new relay. At most five attempts are allowed in a rolling ten-minute
window, measured with the controller's monotonic clock. The watchdog latch stays
until the replacement reports READY. Cleanup failure/timeout, exhausted attempts,
Stop, triple Home and other relay failures persistently stop recovery. No
automatic path deletes `blocked`. Stop is checked during cleanup, before retry,
and before accepting READY. Routing preferences are re-applied to the new relay;
late events from the previous relay cannot launch Home or affect its replacement.

Private controller events `worker-watchdog`, `worker-restart` (with attempt),
`worker-restart-limit`, `worker-start`, `cleanup` and relay READY/EXIT distinguish
these stages. They are not new exported diagnostic-schema fields. Review/redact
logs before sharing them. The only new persistent state is the watchdog latch;
there are no new permissions or network endpoints. Component versions are selected
at release freeze; a reporter's locally labelled Helper 0.6.20 is not a published
or accepted build of this change. Rebuild both the native relay and Helper JS;
ship matching app/service bytes and rebuild embedded installer payloads.

Host regressions run the actual source and compiled controller with a virtual
clock and synthetic TV/Luna boundaries. The C regression executes the actual
relay against synthetic evdev and checks that watchdog, Stop and triple Home
release held keys before ungrabbing. These checks do not establish physical-TV
compatibility. Candidate acceptance is still required on the reported NANO80T:
separate standby/wake from cold boot, check Home and arrows/OK/Back/volume/pointer,
confirm triple Home and manual resume, and record exact build hashes/versions.
No new TV install or standby, cold boot, audio, OTA or rollback result is claimed.
The different arrow-key symptom in #96 remains unresolved.

<a id="candidate-panel-caller-diagnostics-207"></a>

## Panel caller diagnostics (#207)

In 1.6.0, the Home Helper panel offers **Show diagnostics / Hide diagnostics**.
It displays a bounded snapshot of its actual existing Helper-status and, when
already eligible, Home-status requests. Viewing the snapshot issues no RPC and
starts no controller. Error text, identities, addresses and raw replies are not
exported. Unknown/malformed/timeout states remain distinct; success does not prove
physical Home interception. Share the small JSON only when requested, after
reviewing it; a full screenshot or raw log is unnecessary.

This is separate from the opt-in Home event recording that requires a running
Helper. [Caller outcomes and 720p boundaries](development/HOME-GRAPHICS-RESOLUTION.md),
[passive IR preparation](development/PASSIVE-REMOTE-DIAGNOSTICS.md). No new physical
acceptance is claimed, and no extra owner-device operation is authorized here.


## Automatic startup foreground check

Before its automatic startup launch, Helper requests the current foreground
through the paired local screen connection. It opens Home over LG Home or the
startup cover. An already visible Clean Your TV Home remains in place. An app
such as YouTube keeps the foreground while Helper starts its input handling.

webOS can run the boot activity while the TV is still suspended and reject the
Home launch with `cannot launch in suspend mode`. After a confirmed rejection,
Helper waits while the TV is asleep (`startup-wait-power`) and tries again
1.5 seconds after the first settled `Active` observation. Going back to sleep
cancels the timer. If the TV is already active or the power state is unknown,
Helper waits three seconds before retrying. Losing the screen connection
discards the last power observation. Helper makes at most four retries
(`startup-launch-retry`). If all fail, or a launch times out with an unknown
outcome, Helper stops and writes `blocked`. Stop ends the wait, and an existing
`blocked` or `watchdog` marker still prevents automatic startup.

The query is separate from the foreground subscription, which can retain an old
Home observation on some firmware. A newer app observation during the request
also prevents a late startup launch. If the connection has not become ready,
Helper retries for up to twelve seconds. If the foreground remains unknown,
the startup launch is skipped and the Home button remains available.
An explicit manual start keeps its requested Home opening.

A diagnostic capture records `startup-foreground` with the query result in
`id`. The usual `foreground` field still describes the subscription cache.
An empty foreground between the boot cover and LG Home can leave the
startup check pending. A fresh player reply still preserves that player.
If the latest observation is empty, Helper rechecks before launching.

## Physical Home while a launch is pending

The development Helper keeps one pending press for up to 2.5 seconds
while the application manager replies. A new press can proceed if the
old activation was superseded before the press and the manager either
accepted or explicitly refused it. A refusal of the current physical
launch still releases the relay. A refused automatic launch can yield
to a fresh press on the same screen. A repeat on the same live activation keeps
the current request and its file watch. Back, a window change, loss of
input, Stop and an unknown launch outcome discard the pending press.
See the [webOS 5.6.2 replay](history/2026-12-26-issue1179-home.md).

## Returning after an app exits

For **Back when exiting an app**, distinguish a foreground change from a
successful launch. In the development Helper, a watched app can return to
Clean Your TV during the seven seconds after overlay dismissal only if Helper
observes the app after dismissal and receives a short Back tap in it. The tap
can precede LG Home by up to 2.5 seconds. If LG Home appears while Back is
still down, Helper waits for the release to distinguish a tap from a hold.
An explicit LG Home visit retains its own protection.

On the scalar foreground stream, if the app remains current for 250 ms after
the last tap, Helper can request one window snapshot on its paired connection.
Only a single visible LG Home CARD or Full Home HOME window can fill a missing
exit event. A newer foreground observation, Home or Back invalidates the pending
read. The read expires after one second. A silent response, an overlay over LG
Home or an app in front of resident Full Home cannot confirm the exit.
Normal app navigation and exit dialogs remain with webOS.

## Wake from standby

When the TV wakes from standby with Home control on, Helper checks the current
foreground and waits through the startup cover and transient LG Home. If webOS
already restored Clean Your TV Home, Helper retains its window
(`resume-already-foreground`).
The opt-in **Settings → Home button → Stay on HDMI or Live TV when the TV wakes** switch,
off by default, also keeps an input source the TV woke on: an HDMI port, Live
TV or an external analog input. The controller log then records
`resume-preserved-source` with the foreground app ID instead of
`resume-launch`. Otherwise Helper opens Home over a confirmed foreground,
including settled LG Home. If the foreground cannot be confirmed within the
wake window, Helper logs
`resume-foreground-unavailable` and skips the automatic launch. The Home
button and triple-Home emergency release are unchanged.

In the development build, closing an app while the TV is going to sleep
cannot trigger an automatic return between a confirmed power-off indication
and settled Active. A rejected power subscription cannot start a cycle.
The recorder also accepts the fixed state names `Standby` and `Power Off`.

LG Home can remain the primary app underneath a visible Clean Your TV overlay.
After a stable LG Home observation, Helper checks the windows before opening
Home on wake and before a delayed retry. A visible overlay keeps its place.
An app in front of LG Home cancels the retry. On firmware without window
information, Helper uses a fresh foreground read. An inconclusive retry waits
for another LG Home observation. A manual Home launch cancels outstanding
automatic retries. See the [standby replay](history/2026-12-17-home-standby.md).
When CYTV came to the foreground after a wake launch and LG Home took
over again, the first retry can use the 1.5-second stability check.
An unconfirmed launch still gets five seconds to start.

The switch is stored as `keepSource: true` in the existing Home preference
record (`home-control.json`) only while it is on. Turning it off restores the
original record. Changing it logs `keep-source`. Home settings show the switch
only when the running Helper reports the value, so an older Helper keeps its
previous wake behavior. Root Edition has no late wake launch and does not use
this setting.

## LG panels while Home is visible

The development No-root Helper forwards Magic Remote Settings and Input
events unchanged. After a successful key-down write, the relay can send
the current controller a panel timestamp. The controller accepts an event
only after the current overlay requested a handoff and for at most 1.5 seconds.
It uses the same session and generation checks as the streaming handoff.
LG still handles short and long presses. Helper sends no synthetic key.

A separate window observation can confirm Quick Input Picker, Quick Settings
or Settings above the original card. That path still requires a matching
window read and, for physical Home, a matching overlay generation. A missing
generation alone never authorizes dismissal. During an opt-in recording,
`published` means Helper wrote the handoff request. Only the TV can show
whether the LG panel opened and accepted input.

For Live TV, correlate `home`, `launch-request`, foreground changes and
the presentation outcome. A brief transition cover can precede the relay
event or follow LG Home. The controller preserves one pending launch within
the original 2.5 seconds. A cover alone cannot generate a Home press.
See the [G6 comparison and remaining checks](history/2026-12-25-issue1182-g6-remote.md).

## Streaming shortcuts while Home is visible

In the development build, the No-root window subscribes to
`presentationHandoff` on its own renewal service. Helper watches the
foreground on its existing SSAP connection. Each overlay gets a separate
window subscription. A matching one-shot window read within 400 ms confirms
the initial card. A later change requires another matching read on the same
display. Physical Home also requires the overlay generation in both observations.
A primary app ID alone cannot dismiss Home. No shortcut key is intercepted.

The checked Home channel carries a single replaceable
`presentation-handoff.json` record with a session, generation and timestamp.
It contains no app ID. The service watches the channel directory while
subscribed and rechecks the record on changes. A different session, a stale
event, an unchanged player or a hidden window cannot dismiss Home. A paired
development Home and Helper are required. If the event cannot be confirmed,
Back remains available. See the [G6 replay and limits](history/2026-12-17-c1-boot-g6-shortcuts.md).

### No-root overlay handoff evidence (#1136)

The [G6 retest](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/1136#issuecomment-7834905701)
used 1.34.1143 on Apple Silicon (Desktop 0.28.143, original Helper 0.11.13,
Home 1.25.0). The owner verified installed files. With only the original
Helper active, Home opened over Stremio and stayed above YouTube until Back.
The [factory Disney+ button](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/1136#issuecomment-7835378309)
also launched a covered app. The reports do not identify the actual SSAP
window fields or the failing step. Disney+ is outside the current player list.
The [LG 43.22.54 listing](https://www.lg.com/fi/tuki/product/lg-OLED55G64LW.AEU)
includes OLED55G64LW. The archive header names O26 Qilian 3526 but does
not establish the DEUQLJP variant or runtime replies on SDK 11.2.0.

Existing foreground-windows records describe a separate subscription.
They cannot prove that the overlay observer confirmed the same card twice.
With matching Helper and desktop diagnostics, an observer armed during a
recording emits each overlay-handoff state at most once per activation.
Correlate handoffState with launchSequence and the existing window timeline.

- subscribing means the subscription was sent. unavailable or rejected
  indicates that observation could not start or was refused.
- layout-unconfirmed means the subscription did not identify a usable
  overlay/card pair. retired ends observation after the overlay leaves the layout.
- read-replaced, read-timeout, read-failed, read-invalid and read-mismatch
  describe the separate confirmation request.
- missing-generation and wrong-generation cannot identify this opening.
  missing-generation-card-changed records at most once when the physical
  overlay observer confirms a non-player-list card and then a listed player,
  both without a generation on the default display (zero or unspecified).
  Each observation requires a matching read. Neither a Settings overlay nor
  the shared foreground stream can set this flag. Other transitions can go
  unreported. The flag cannot identify the opening, establish a baseline
  or authorize dismissal.
  baseline establishes the initial card. unchanged, pair-changed and
  unsupported-player cannot trigger dismissal.
- published confirms only a successful channel write. It does not prove
  receipt, dismissal or visible pixels. write-failed means the write failed.

Absence of an event is inconclusive. These records contain no application
identity, raw window parameters or overlay grant. The existing window records
still contain observed application IDs. No extra foreground request is sent.

## When Helper becomes unavailable after Home

In the development installer, choose **Home from Live TV** and leave the
remote untouched after the first press. Compare the launch result with the
window and renderer records. A successful launch reply does not establish
that input handling continued after the tuner went quiet.

- During an active recording, the development Helper emits `relay-exit`
  when the tracked input process closes. `relayCode` is the numeric exit
  status if available. For a confirmed exit 27, `release` can distinguish
  `triple-home` from `sync-dropped`. `retry` describes the watchdog decision.
  It cannot establish successful recovery. A controller that disappears
  abruptly may never record this event.
- If recording started but never expired and SSH is still available, the
  installer reads the existing Helper status once before asking what opened.
  `after_recording` describes that read. A saved failure may belong to a
  previous session. Compare it with the timestamped events before drawing
  conclusions. No restart is attempted.
- During installation, `setup_outcome.activation_guard` explains a deferred
  start. `expanded-storage` means the installer could deliver files but
  could not use the packaged state directory to authorize automatic startup.
  `start-not-authorized` means the pre-launch Stop or generation checks did
  not permit activation. `generation-changed` means a later check invalidated
  the original generation. None of these describes a subsequent manual start.
