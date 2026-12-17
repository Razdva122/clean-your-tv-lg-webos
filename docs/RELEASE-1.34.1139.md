# Clean Your TV 1.34.1139 diagnostic build

This unpublished build includes cytv 0.28.139 and the explicit Root Beta
startup task check from [#1139](https://github.com/Razdva122/clean-your-tv-lg-webos/pull/1139).
The public version remains 1.34.0. The installation issue in #410 is still open.

The check uses the original saved profile and a single Activity Manager
inventory read. It reports only whether the task currently matches, is
absent, differs or cannot be verified. The result cannot authorize recovery
or determine who created the task. The check leaves the installation,
Home and recovery records unchanged.

See [the diagnostic contract](development/INSTALLER-DIAGNOSTICS.md#inspect-the-current-root-beta-startup-task-410).
