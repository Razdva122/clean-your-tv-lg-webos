# Clean Your TV v1.38.1

This release adds CYTV Root Setup for Homebrew Channel and prepares two
Homebrew catalogs. The computer and Android installation paths keep their
existing component versions and update feeds. See the [installation guide](https://github.com/Razdva122/clean-your-tv-lg-webos#install-with-homebrew-channel)
for catalog availability and setup.

## Clean installation on the tested C3 configuration

- On the rooted LG OLED55C3RLA with firmware 43.21.71, Homebrew Channel 0.8.0,
  Home Chooser 0.3.0 and working Python, select LG Home before Root Setup.
  Wait for Setup to finish, then choose Clean Your TV Home in Home Chooser.
  Wait for the check mark and Done before leaving. If Home still opens LG,
  reopen Home Chooser and confirm the selection.
- For standalone No-root, install Home and Helper through No-root Setup and
  approve LG pairing. The test used the rooted C3 with Developer Mode off.
  Installation on an unrooted Developer Mode TV and session renewal remain
  unverified.
- **Existing installation from a computer** — keep the original installer
  for maintenance and recovery. The older multi-tile installation denied
  access to Recovery from the TV Setup app. A clean transition can remove
  settings and starts a new rollback history.

The C3 run covered installation, network Home, software restart, standalone
emergency release and Root removal and reinstallation. Other Home managers,
automatic fallback, missing Python, signed single-tile upgrades and rollback,
HDMI and physical power cycles, interrupted operations and separate component
deletion remain outside this first release's tested scope.
[Detailed checks and limitations](https://github.com/Razdva122/clean-your-tv-lg-webos/blob/v1.38.1/docs/history/2026-12-28-candidate-1267-verification.md#v1381-homebrew-verification-2026-12-28-utc).
