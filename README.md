![Clean Your TV — for LG webOS](assets/brand/readme-logo.png#gh-light-mode-only)
![Clean Your TV — for LG webOS](assets/brand/readme-logo-dark.png#gh-dark-mode-only)

<a id="clean-your-tv--lg-webos"></a><a id="what-it-does"></a><a id="how-it-works"></a>

# Clean Your TV

Choose what you see when you press Home on your LG webOS TV.
Pin favorite apps to the dock, move tiles, hide apps you rarely use and switch
between themes. Clean Your TV runs on the TV after setup. Its home screen has
no sponsored rows. It doesn't root your TV or block ads elsewhere.

For a new installation through [Homebrew Channel](#install-with-homebrew-channel),
choose **Root Setup** on an already rooted TV (webOS 5+) or **No-root Setup**
with active LG Developer Mode (webOS 4+). Install only one.

<a id="browser-preview"></a>

[Project website](https://cytv.click/) · **[Try the browser demo](https://cytv.click/demo/)** · [Check requirements](docs/COMPATIBILITY.md#tv-requirements)

<a id="languages"></a>

## Installation guide in your language

[English](docs/i18n/en.md) · [Deutsch](docs/i18n/de.md) · [Español](docs/i18n/es.md) ·
[Português (Brasil)](docs/i18n/pt-BR.md) · [Français](docs/i18n/fr.md) · [Italiano](docs/i18n/it.md) ·
[한국어](docs/i18n/ko.md) · [हिन्दी](docs/i18n/hi.md) · [Polski](docs/i18n/pl.md) ·
[Čeština](docs/i18n/cs.md) · [Русский](docs/i18n/ru.md) · [简体中文](docs/i18n/zh-Hans.md) · [繁體中文](docs/i18n/zh-Hant.md).

## Themes

| Liquid Glass | Classic | Ribbon |
| --- | --- | --- |
| <img src="docs/launcher-liquid-glass.jpg" alt="Liquid Glass with HDMI inputs above the app dock" width="280"> | <img src="docs/launcher-classic.jpg" alt="Classic with a row of pinned apps" width="280"> | <img src="docs/launcher-ribbon.jpg" alt="Ribbon over the Black Hole video by Xecutioner" width="280"> |

| Choose a theme | Move an app | Adjust the grid |
| --- | --- | --- |
| <img src="docs/launcher-themes.jpg" alt="Compare installed themes in Home settings" width="280"> | <img src="docs/launcher-reorder.jpg" alt="Move a selected tile or hide it from Home" width="280"> | <img src="docs/launcher-appearance.jpg" alt="Change the column count and sort apps by use" width="280"> |

Browser previews with simulated TV data. [Browse and install themes](docs/THEMES.md) · Ribbon video by **Xecutioner** (non-commercial use with attribution).

<a id="install-with-cytv"></a><a id="get-started"></a>

## Download and install

<!-- release:downloads -->
Current stable release: **[v1.40.0](https://github.com/Razdva122/clean-your-tv-lg-webos/releases/tag/v1.40.0)** — [release notes](docs/RELEASE-1.40.0.md).
<!-- /release:downloads -->

[![Download Windows x64 graphical installer — GUI ZIP](assets/brand/downloads/windows.svg)](https://github.com/Razdva122/clean-your-tv-lg-webos/releases/latest/download/cytv-windows-x64-desktop.zip)
[![Download macOS Apple Silicon graphical installer — ZIP](assets/brand/downloads/macos-arm64.svg)](https://github.com/Razdva122/clean-your-tv-lg-webos/releases/latest/download/cytv-macos-arm64.zip)
[![Download macOS Intel graphical installer — ZIP](assets/brand/downloads/macos-x64.svg)](https://github.com/Razdva122/clean-your-tv-lg-webos/releases/latest/download/cytv-macos-x64.zip)
[![Download Linux x64 graphical installer — DEB](assets/brand/downloads/linux.svg)](https://github.com/Razdva122/clean-your-tv-lg-webos/releases/latest/download/cytv-linux-x64.deb)
[![Download Android ARM64 installer — APK](assets/brand/downloads/android.svg)](https://github.com/Razdva122/clean-your-tv-lg-webos/releases/latest/download/cytv-android-arm64.apk)

[Installation guide](docs/INSTALL.md) · [Windows, macOS and Linux](docs/DESKTOP_INSTALL.md) · [Android](android/README.md)

<a id="before-you-rely-on-it"></a><a id="what-you-need"></a><a id="candidate-install-root-from-the-tv"></a><a id="developer-mode-auto-renewal--beta"></a>

## Choose your edition

| Your TV setup | Edition |
| --- | --- |
| LG Developer Mode, without root | **No-root** — Home and the on-TV Home Helper. Keep Developer Mode active. |
| Existing root access and trusted root SSH | **Root** — native Home routing and independent recovery. Do not enable Developer Mode over root. |

[Check your TV model and Home button test results](docs/COMPATIBILITY.md#user-reported-working-tvs)

## Install with Homebrew Channel

On your TV, open **Homebrew Channel → Settings → Add repository** and enter <https://cytv.click/get/apps.json>.

Choose **CYTV No-root Setup** for Developer Mode (webOS 4.0+) or **CYTV Root Setup** for a rooted TV.
For a fresh No-root installation, follow Setup’s list. Install **Home**, **Overlay** if listed, then **Helper**.
If you already use the two-component setup, keep Home and Helper together. Do not add Overlay manually.

[Homebrew installation and troubleshooting](homebrew/README.md)

<a id="remote-control-guide"></a><a id="resume-after-an-emergency-exit"></a>

## Everyday use

- **Home** opens your launcher while Home control is enabled.
- **Hold OK** on a tile to move or hide it; **+ / Add app** adds an installed app to the grid.
- **Press Home three times within two seconds** to stop Home control and return to LG Home. This does not erase settings.

[Remote controls](docs/CONTROLS.md) · [Resume or recover](docs/RECOVERY.md#return-to-lg-home) · [Update or remove](docs/MAINTENANCE.md)

<a id="software-updates"></a><a id="no-root-source-installation"></a><a id="run-locally"></a><a id="project-layout"></a><a id="current-components-and-hardware-evidence"></a>

## Guides and help

[Documentation](docs/README.md) · [Component versions](docs/COMPONENTS.md) · [Report a problem or a successful installation](docs/FEEDBACK.md)

<a id="also-for-lg-webos"></a>

Also for LG webOS: [PlxNative](https://github.com/GLinnik21/plx-native), an unofficial Plex client.

<details>
<summary>Component versions in this source tree</summary>

<!-- release:components -->
| Component | Stable version |
| --- | --- |
| cytv installer | 0.34.0 |
| Home | 1.30.0 |
| Home Helper | 0.11.32 |
| Root edition | 0.34.3 |
| Both edition Updaters | 0.6.22 |
| Android installer / versionCode | 0.31.0 / 70 |
<!-- /release:components -->

</details>

<a id="credits"></a>

## Credits and license

Built on [OmkarK97/webos-vibehack](https://github.com/OmkarK97/webos-vibehack)
and [Gathin23/cleanyourtv](https://github.com/Gathin23/cleanyourtv).
Not affiliated with LG. [MIT license](LICENSE) · [Third-party notices](THIRD_PARTY_NOTICES.md).
