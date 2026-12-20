# Clean Your TV 1.34.1160 diagnostic build

This unpublished Linux feedback build for [#410](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/410)
uses cytv 0.28.160. The public release remains 1.34.0.

The Root Beta installer refuses to report recovery readiness when the same
activity is already completing, cancelling or stopping. This change cannot
repair a previously interrupted installation.

Use only the [read-only startup check](development/INSTALLER-DIAGNOSTICS.md#inspect-the-current-root-beta-startup-task-410)
with the existing profile. It reports the current boot condition and a local
hook receipt if the expected task is missing. It cannot prove a previous
callback, establish readiness or authorize another attempt.
