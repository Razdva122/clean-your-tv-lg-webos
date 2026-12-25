# Candidate #1223 verification ledger

## Release timings (UTC, 2026-12-25)

- 17:12 handoff (minute precision). The maintainer requested both outstanding merges and a full build without waiting for PR macOS jobs.
- 17:13–17:18 integration and preflight preparation. #1254 and #1250 complete the [23-change inventory](../../release-plan.json). No Homebrew catalog promotion selected.
- Engine 1.2.27 changed with shared code. Signed v1.36.0 baseline SHA-256 `432a996c8e395152cc258562c1553ec98e1ad56f2fd7f268d89043a33d71ceaa`. The candidate installer Engine 1.2.28 passed the transition check with SHA-256 `6d27ac4e070bfee23a61c8d7352f371e0d021056531ac1c706f6f1833e055136`.

## RC1223-PAIR preflight plan

The approval for 0.11.15 does not cover the new Helper. Test the actual published FHD Home with the new Helper on the project OLED55C3RLA, firmware 43.21.71, SDK 11.2.0, Magic Remote available. macOS ARM64, No-root packages over the existing Root SSH connection. No uninstall, reset or new pairing. Both profiles had no pending operation. Original Homebrew Home 1.27.8 and Helper 0.11.21 matched 288 static files. Legacy IDs held 1.27.6 and stopped 0.11.19.

| Case | Expected result |
| --- | --- |
| P00-A | Authenticate v1.36.0 packages. Stop standalone Helper. Install published Home 1.27.0 and candidate Helper 0.11.22 in place under legacy IDs and check static files. |
| P00-B | Start candidate Helper. One network Home from Media Player must show the CYTV popup for at least one second. Inspect the surface separately. |
| P00-C | Stop candidate Helper and check stable LG Home from Media Player with network Home. |
| P00-D | Restore original legacy packages stopped, restore active Homebrew pair and verify routing, retained settings and pending state. Run the transition verifier. |

Scope is the pre-dispatch transition only. No final candidate acceptance, physical key, standby, cold boot, HD device or OTA claim.

## Results (UTC, 2026-12-25)

- 17:14–17:19 (about 5 min). Verified signed v1.36.0 Root, No-root FHD and HD catalogs and package digests. The release ZIP matched its GitHub digest. Exact Home and Helper hashes and the new canonical archive are in the [transition record](../../native/helper-rollback-compatibility.json). Both Updaters move to 0.6.19 because the generated update UI changed. Both README validators passed after the bump, as did 10 input and 4 README tests. Guardian inputs match main.
- 17:19–17:22 (about 3 min), P00-A pass. The Home routing preference alone left a worker running, so the preference was restored and the project Stop adapter used. The maintainer allowed replacement of legacy packages only. Exact request/response wait unmeasured. The project observed IPK installer confirmed both terminal events. All 196 Home and 90 Helper static files matched. No uninstall or data reset was needed.
- 17:22–17:24 (about 2 min), P00-B pass. A pre-start status check was inconclusive. Explicit Start reached READY using retained pairing. Closed both prior popups. From Media Player, network Home produced the expected published Home popup above LG Home across five compositor reads from 1.137 to 5.636 seconds. The SSAP card assertion timed out because it only saw LG Home underneath.
- 17:24 (about 10 s), P00-C pass. Stop dismissed the popup. One network Home from Media Player reached LG Home at 351 ms and remained there at 1602 ms. No CYTV popup on five reads.
- 17:24–17:26 (about 2 min), P00-D pass. Reinstalled both original legacy IPKs in place, 285/285 static files matched and old Helper stayed disabled. Resumed the original standalone Helper using the on-screen Start action. Working packages still matched 288/288 files, pairing retained, routing enabled, one startup input registered, no pending operation. The last active input changed from HDMI 3 to CYTV during testing. Network Home from Media Player showed the standalone Home popup at 1.122–5.498 seconds over the underlying LG Home card. No preference reset or re-pairing. The actual Helper transition verifier passed.
- Exit for the four preflight cases above: 4 observed passes, 0 failures, 0 reused, 0 blocked, 0 deferred, 0 independent untested. This is not a final candidate QA pass. Active time per issue was not measured.
