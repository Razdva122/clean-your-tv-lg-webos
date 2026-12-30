# Clean Your TV v1.39.0

- New TV installations use `click.cytv.*` package IDs. Finish pending operations and remove the previous installation with its matching installer before switching. Plan to set up Home and pair again. Existing settings and pairing do not transfer across package IDs.
- No-root handles a fresh Home press after a delayed refusal and keeps a late popup available on webOS 6. The AirPlay handoff now distinguishes LG Home plus a tuner from a real playback origin. Tuner audio still needs a listening check.
- Home retries the first Helper status check when the service is busy. The update center keeps a pending action while it checks status and discards confirmations when the transaction changes.
- Root gives slow Home and settings replies more time, tolerates an optional remote reader disappearing, and releases the screensaver preview button after a failed launch. It retries busy recovery checks and retains the reason for an update rejection.
- The installer distinguishes a deliberate Off from startup recovery, reports more detail about held buttons and migration, and lets you review interrupted C3 setup across builds. Desktop checks the verified removal record before reinstalling Root. It recognizes an empty LG Home selection when both system profiles and Home Chooser confirm the stock route. Windows retries brief profile read errors. No-root Restore keeps uncertain Home input removal visible. Older Root installations have additional recovery safeguards.
- Desktop and Homebrew No-root use the same Home and Helper packages. System Updater updates and rolls back both packages together. Desktop Root and Homebrew Root have different recovery baselines. Use the installer that created your installation.
- Homebrew Setup packages use LG packaging. Removing only Root Setup leaves Home and updates installed. Use the installer for full removal. Standalone No-root targets webOS 4 and later for field testing. Without Keymanager3 it can store a pairing credential unencrypted in an owner-only file. Catalog publication and hardware coverage are separate decisions.

## Known limitation on Root

On the LG C3, pressing Back immediately after wake or a cold start can leave the Clean Your TV Home loading screen visible. Press Home once to reopen Clean Your TV. The fix is planned for the next release. [Verification scope and remaining device checks](history/2026-12-29-candidate-1304-verification.md#rc5-release-decision).

See [installation and recovery](INSTALL.md). Model-specific changes need confirmation on the affected firmware.

| Component | v1.38.3 | v1.39.0 |
| --- | --- | --- |
| Installer | 0.32.0 | 0.33.0 |
| Home FHD/HD | 1.29.1 | 1.29.6 |
| Helper | 0.11.23 | 0.11.31 |
| Root | 0.34.1 | 0.34.2 |
| Edition Updater | 0.6.20 | 0.6.21 |
| Desktop Root System Engine | 1.2.30 | 1.2.31 |
| Shared No-root and Homebrew Root System Engine | — | 2.0.3 |
| Homebrew Root Installer (click.cytv.installer) | — | 1.0.6 |
| Homebrew No-root Setup (click.cytv.setup) | — | 1.0.8 |
| Android | 0.29.0 (68) | 0.30.0 (69) |
