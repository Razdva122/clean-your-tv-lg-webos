# Clean Your TV 1.34.1144 feedback build

This unpublished build includes #1144 and uses desktop installer 0.28.144.
The stable release remains [1.34.0](RELEASE-1.34.0.md). TV component labels
are unchanged. Identify this build by its source commit and artifact ID.

The original No-root Helper now checks the visible window before dismissing
Home for a streaming shortcut. A delayed app ID or first window snapshot
leaves Home open. Back remains available if the TV cannot confirm the change.
Physical LG G6 behavior remains unverified.

Opening the installer alone leaves the TV unchanged. Do not force a package
replacement or reinstall for this test. No public updater feed points to it.
