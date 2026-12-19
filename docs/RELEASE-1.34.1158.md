# Clean Your TV 1.34.1158 for A1 feedback

This optional Windows desktop test uses installer 0.28.158 from the
[PR #1158 integration](https://github.com/Razdva122/clean-your-tv-lg-webos/commit/08ffbf9defa88400cc2af902d8030c3eed1242e0).
The [stable version](RELEASE-1.34.0.md) and update feeds are unchanged.

When removing standard Root with Home Chooser on the affected LG A1 firmware,
the installer asks for one full restart. After the TV starts, continue the
same removal. Standby leaves the current session active.

The service check passed in QEMU. Full removal on a physical A1 remains
unverified. A TV that is already clean needs no action.
