# v1.31.0

- Home adds apps from the first confirmed TV catalog when creating a layout. Updates keep saved layouts, including an intentionally empty layout. Home Helper can ask for pairing on the TV and start Home control after the first eligible approval. Pairing again respects a previous Stop. On supported IR remotes, Helper waits for LG Home to open before handing off to Clean Your TV from Live TV (#880, #889).
- LG's screensaver waits while the screensaver inside Clean Your TV Home is visible. The TV's idle policy resumes after the inline screensaver closes (#865).
- Debloat adds optional controls for LG debug and fault log uploads. On Root, it can block selected LG advertising and tracking domains and restore the original hosts file. Available settings depend on the TV. See [privacy and DNS](PRIVACY-DNS.md) (#873, #874, #879).
- The CLI shows the removal command when an install is blocked by pending removal. No-root removal rechecks package receipts in its first attempt after a verified restart. Root cleanup reports the failed readback step, and the cleanup worker avoids a subprocess crash reproduced on factory webOS 6 Node (#861, #881, #885, #886, #888).
- Root can resume a supported retained Root 0.23.0 setup through the repair command. Recovery from an older input observer is limited to the route it owned. The reported G3 inactivity failure still needs investigation (#884, #887).
- The compatibility guide includes reported checks on specific LG C1 and C2 models. The separate Homebrew Installer and single-package pilot remain unpublished (#862, #867, #882).

On the project LG C3, first on-TV pairing and Home from Live TV passed with the available remote. The IR-specific transition still needs device confirmation. Root domain blocking refused an existing externally managed hosts mount as expected. Enabling and disabling it on a TV with a clean hosts setup remains unverified.

| Component | v1.30.0 | v1.31.0 |
| --- | --- | --- |
| cytv installer | 0.25.0 | 0.26.0 |
| Home FHD/HD | 1.23.0 | 1.23.1 |
| Home Helper | 0.11.1 | 0.11.8 |
| Root edition | 0.26.0 | 0.27.0 |
| Both edition Updaters | 0.6.9 | 0.6.10 |
| Android installer / versionCode | 0.23.4 / 57 | 0.24.0 / 58 |
| System Updater Engine | 1.2.18 | 1.2.19 |

See the [release record](https://github.com/Razdva122/clean-your-tv-lg-webos/pull/877) for hardware results and open cases.
