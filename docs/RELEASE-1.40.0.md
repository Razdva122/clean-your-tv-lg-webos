# Clean Your TV v1.40.0

## Home and the remote

- Open **Settings → Report a bug** to prepare a GitHub draft in the TV browser or scan the QR code on a phone. Check the suggested TV and app details before sending.
- After closing No-root Home with Back over LG Home, you can open a player and return to Home immediately. If Helper cannot inspect its Stop markers, the service reports their state as unknown. After rolling back to Home 1.29.6 and Helper 0.11.31, pressing Home soon after Back can still leave LG Home open. Wait a few seconds, reopen the player and press Home again.
- No-root keeps a pending Home request through more delayed replies and brief LG transitions. It checks sooner when LG Home appears during startup. First-press behavior still depends on the TV, input and firmware.
- Root handles Back from the startup cover, gives slow controller requests more time and retries a timed-out status check when opening the screensaver preview. Wake and cold start require separate checks.

## Installation and recovery

- Signed TV updates in this release cover the shared No-root pair and Homebrew Root. Desktop Root uses a different updater and recovery baseline. There is no signed Desktop Root TV update to 1.40.0. Keep the matching desktop installer for recovery. Do not install Homebrew Root over Desktop Root.
- On the tested C3, the No-root report showed an unknown Helper version. Check it before submitting a report.

- Desktop can estimate space for the shared Home and Helper packages. On TVs that reject code-cache cleanup, a separate confirmation offers ordinary cache cleanup only.
- Root checks complete removal receipts from before the package rename. If a deployment fails and the saved evidence matches, the installer can offer verified removal before a fresh attempt. Review the removal summary first. Do not edit receipts or delete files manually.
- Recovery preserves uncertain No-root shortcut cleanup and explains missing rollback evidence. An older Root Beta installation may still require its matching installer.

See [installation](INSTALL.md), [updates](UPDATES.md), [recovery](RECOVERY.md) and [verification scope](history/qa-1.40.0.md). The package identity change in [v1.39.0](RELEASE-1.39.0.md) still applies.

| Component | Previous | Candidate |
| --- | --- | --- |
| Desktop and console | 0.33.0 | 0.34.0 |
| Home | 1.29.6 | 1.30.0 |
| Helper | 0.11.31 | 0.11.32 |
| Root | 0.34.2 | 0.34.3 |
| Edition Updaters | 0.6.21 | 0.6.22 |
| Android | 0.30.0 (69) | 0.31.0 (70) |
