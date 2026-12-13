# Root Home test build for issue #440

This unpublished macOS Apple Silicon build includes [PR #1087](https://github.com/Razdva122/clean-your-tv-lg-webos/pull/1087).
The branch uses 1.34.440 to identify the build. The installer and Root component
versions remain at 0.28.0 and 0.30.0. The stable release is v1.34.0.

The change lets a verified standalone Root installation supply the normal boot
marker. Automatic Home routing still requires an eligible previous session,
confirmed stock Home, a supported shutdown check and a clear failsafe.

Opening this installer or checking TV status leaves the installed startup
code in place. Keep the current installation and saved connection while the
firmware checks in [#440](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/440)
are pending.
