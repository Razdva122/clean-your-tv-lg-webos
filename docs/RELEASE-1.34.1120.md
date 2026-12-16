# Root Home on webOS 6 • Test build 1.34.1120

This unpublished build for [#440](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/440)
includes the standalone Root boot marker from [#1087](https://github.com/Razdva122/clean-your-tv-lg-webos/pull/1087)
and the factory Home check from [#1120](https://github.com/Razdva122/clean-your-tv-lg-webos/pull/1120).
The second change allows Root Home to resume when webOS 6 reports a missing
defaultApps key and the original LG Home route can be verified. Other
rejections still limit the change to the current session.

The installer and Root versions remain 0.28.0 and 0.30.0. Firmware 03.34.55
on the 65NANO926PB still needs device confirmation. Opening the installer
or checking status leaves the installed startup code unchanged.
