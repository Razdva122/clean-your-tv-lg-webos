# Clean Your TV 1.34.1176 test build

This unpublished build uses cytv 0.28.176 and Android 0.25.0-preview (versionCode 65). The stable release remains [1.34.0](RELEASE-1.34.0.md).

Based on release/next at 0ab18b840f66595fd5f1f30a07755d62bce5e355 (#1176). Root Home now handles app tile launches, visible app catalog refreshes and input polling through the shared launcher. No-root behavior is unchanged.

Offline package tests used simulated webOS services. No physical TV verification. This Desktop artifact does not authorize replacing modified Root files or overriding integrity or version checks. Existing Root installations require a supported update path and signed System packages.
