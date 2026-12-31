# Prepare the two Homebrew repositories

The installer repository contains **CYTV Root Setup** and **CYTV No-root Setup**. Only the No-root wizard requests the second repository with **1. CYTV Home** and **2. CYTV Helper**. Publish the reviewed catalogs on the dedicated site.

- Installers — <https://cytv.click/get/apps.json>
- Components — <https://cytv.click/ipk/apps.json>

Check both direct URLs without redirects. Older Setup packages embed the original Pages address. Keep the approved base URL when reproducing those packages.

## Catalog previews

Awesome webOS reads the project README for the full description and up to
six images. Keep the two preview rows in display order. The shared short
description and package labels belong to [Awesome webOS PR #101](https://github.com/tolgakurtuluss/awesome-webos/pull/101).

For new CYTV installer feeds after v1.39.0, Homebrew Channel loads
[root.html](root.html) or [no-root.html](no-root.html) from the release tag.
Before promoting a feed, check both full description URLs and every image
from the published main branch. Check the list and scrolling detail views
on TV. Keep component cards focused on the installation sequence.

The YAML drafts include the same browser previews. They show the launcher
with simulated data. The separate setup and maintenance capture gate below
still applies to an upstream submission.

## Prepare offline

Keep the four independent versions in [versions.py](../versions.py). These
pins select local artifacts only. A matching version does not approve any
package. Preserve the existing release workflow and the unversioned development
default. After preparing the normal offline payload, package Root Setup with

```sh
.venv-cytv/bin/python homebrew/build.py --installer-payload build/homebrew-payload --candidate --output build/root-candidate
```

This rejects a forced C3 payload. When the originating project tag is selected,
generate the [Root manifest](../DEVELOPMENT.md#reproducible-candidate-preparation)
beside the IPK using the immutable download and icon URLs. Both Pages preparation
and verification compare all four package versions with the pins. Staging the
previously approved website remains independent of the next candidate.

Use the [normal Root candidate](../DEVELOPMENT.md#reproducible-candidate-preparation) with its exact IPK and serialized manifest in `build/root-candidate`. Never use the forced C3 fallback. Build the No-root packages with the permanent base below. Use new output directories.

```sh
.venv-cytv/bin/python -m homebrew.two_package --base-url "$(.venv-cytv/bin/python -c 'from homebrew.pages import BASE; print(BASE)')" --output build/no-root
.venv-cytv/bin/python -m homebrew.tests.setup_feed build/no-root
.venv-cytv/bin/python -m homebrew.tests.two_package build/no-root
.venv-cytv/bin/python -m homebrew.pages prepare --root build/root-candidate --feed build/no-root --output build/pages/homebrew > build/pages-approval.draft.json
```

Only the generated `build/pages/homebrew` tree describes the two public repositories. Never deploy the intermediate feed, private TV data, draft evidence, or a development manifest. The draft uses the Root URL from the supplied manifest. Use an actual approved release URL at freeze and regenerate if it changes. The card badges come from `node scripts/render-homebrew-icons.cjs` after running `npm install --prefix build/homebrew-icons --ignore-scripts sharp@0.35.5`.

Setup embeds the component repository URL and both card names, IDs and versions.
Preparation checks that list against the actual Home and Helper manifests.
Build the three IPKs together when updating a component and choose a new Setup
version for each published set. Replacing a file under an existing tag would
also change what older catalogs download.

### Standalone No-root permissions

The packaged Setup test checks for a web app with application query and launch
access and no service. Setup requests the component catalog by launching
Homebrew Channel. Homebrew handles the user's install confirmations.
The [pair test](../tests/two_package.py) checks the declared groups and service
IDs for Home, Helper and their two services. Review any changes to those lists.

The standalone Helper uses its own app ID and state directory. On a clean
installation [enrollment](../../native/app/tv-enrollment.js) requires LG
pairing for the app inventory. The shared Helper sources also contain the
managed installer’s local provider, selected by a stored `local-v1` marker.
Do not inject that marker or supply a pairing key to test standalone setup.
Metadata checks cannot establish runtime permissions or service access.

## Plan the first catalog checks

Record results in the selected release's verification ledger. Include the
exact packages, TV, firmware, Homebrew Channel, remote and initial product
state. Reuse matching observations. Keep the existing
[Root matrix and Home Chooser cases](../../docs/development/HOMEBREW-INSTALL-ACCEPTANCE.md#task-8-physical-matrix)
and record these additional scenarios separately.

| Case | Expected observation |
| --- | --- |
| HB-CAT-01 | Stock Homebrew displays both Setup cards with ROOT and NO ROOT badges. The second catalog displays only Home and Helper. Cancel adding it, reopen Setup and retry explicitly. |
| HB-CAT-02 | The normal Root installer offers the expected Home manager. Test the local No-root fallback separately if natural incompatibility is unavailable. Record any forced C3 build as a simulation and keep it out of the catalogs. |
| HB-CAT-03 | Start standalone setup with no managed CYTV installation. Confirm each installation in Homebrew. Check both orders, reopening after each step, the previous Helper stop check and the two installed cards. Compare versions in Homebrew. |
| HB-CAT-04 | Decline then approve fresh LG pairing. Confirm a populated app list, inputs, repeated physical Home over video, Ribbon and Back. Record network Home from Media Player separately. |
| HB-CAT-05 | Check idle on Home and in a supported external app, including loss of the active owner. Verify that dismissing the screensaver preserves Home. |
| HB-CAT-06 | From DTV and HDMI record the first visible surface, eventual foreground and first physical Home. Separate software restart, standby and cold boot. |
| HB-CAT-07 | Update through Homebrew, restart webOS after Helper replacement and check pairing, preferences and stopped state. Removing Setup alone must leave the pair usable. |
| HB-CAT-08 | Verify triple Home, explicit resume and a final stop. Confirm LG Home and withdrawal of the owned input before removing Helper and Home. |

On the rooted C3 leave Developer Mode off. Use the ordinary Homebrew UI for
the standalone installation and use SSH only for observation during that flow.
Record stock Developer Mode installation, service permissions on an unrooted
TV and session expiry or renewal as separate gaps. A rooted C3 run cannot
establish these results. For a first Pages launch based on C3 coverage,
record the maintainer's explicit disposition of those gaps with the hardware
evidence. Retain the gaps for follow-up from voluntary device reports. Keep
the scope of upstream testing claims limited to observed results.

## Promote after approval

1. Complete exact-artifact TV checks and human review. Follow the [catalog checks](#plan-the-first-catalog-checks) and record stock Developer Mode coverage separately. Resolve remaining HDMI and network routing findings or record the maintainer's explicit disposition. For Root, follow [protected publication](../DEVELOPMENT.md#acceptance-and-existing-release-gate), including both Home managers and built-in fallback. The fallback uses local services, unlike standalone pairing.
2. Publish the exact three accepted No-root IPKs under a separate versioned GitHub prerelease tag `homebrew-no-root-<Setup version>` without changing the project's latest release. Preserve the filenames and previous tags. Root uses its approved signed project release, not this prerelease. Check all public assets before catalog activation.
3. Copy the draft hash record to `homebrew/catalog/pages-approval.json` only with actual public evidence references in `hardware_acceptance` and `human_review`. Do not include private evidence. With the approved `homebrew/release.json` in place, run the following command. It checks the public IPKs and Root release checksums and writes only the reviewed catalog bytes.

```sh
.venv-cytv/bin/python -m homebrew.pages verify --root build/root-candidate --feed build/no-root --output build/verified/homebrew
```

4. Review the diff and commit the verified tree as `homebrew/catalog/published/` with the approval record in the same PR. Run `python -m homebrew.pages stage build/site` in a fresh directory. Review the resulting `get`, `ipk` and `homebrew` trees, then publish them together in [cytv-site](https://github.com/Razdva122/cytv-site). Update the [legacy Pages snapshot](../../.github/workflows/legacy-pages.yml) to the same reviewed revision. After publication check both Pages URLs, all four icons and manifests, IPK downloads and the actual Homebrew UI. Restore the previous reviewed tree and matching approval together for a catalog rollback.
5. For upstream review submit only the two installer YAML files, with real screenshots, license review and AI disclosure. Keep Home and Helper in the components repository. The Root and No-root webOS minimums must be confirmed on the selected builds.

## Listing and package identity

The [Root catalog YAML](io.github.razdva122.cytvinstaller.yml) describes the
development package. The manifest still requires Homebrew on an already-rooted
TV. The installer selects Root by default and offers No-root when Root is
positively ruled out and the on-TV No-root prerequisites pass. Verify both
flows on the selected artifact before submission. An inconclusive prerequisite
check or an interrupted operation cannot establish incompatibility.
[Edition-selection design](../../docs/superpowers/specs/2026-11-26-homebrew-edition-selection.md)

Copy the Root YAML and [No-root YAML](io.github.razdva122.cytvdesktopsetup.yml) under their original filenames to `packages/` in
`webosbrew/apps-repo`. Upstream derives the package ID from the filename and
checks it against the manifest. The IPK's appinfo must identify the same app.
The project is open source (`pool: main`), and `utility` is a catalog category.

The new ID uses the publisher's GitHub namespace. The linter uses the
lowercase GitHub login when suggesting a reverse-DNS package ID. Historical
development packages used `com.cleanyourtv.installer`; their manifests and
IPKs cannot be submitted under the new filename. See the
[upstream package review instructions](https://github.com/webosbrew/apps-repo/blob/bc55f62416e7c87e79edf5947c56400808bf7592/.github/instructions/packages.instructions.md)
and [namespace check](https://github.com/webosbrew/apps-repo/blob/bc55f62416e7c87e79edf5947c56400808bf7592/repogen/lintpkg.py#L184-L189).

## Catalog preflight

Use [the upstream submission rules](https://github.com/webosbrew/apps-repo#submit-your-application)
and [PR template](https://github.com/webosbrew/apps-repo/blob/main/.github/pull_request_template.md).
Keep the user-facing description in the YAML. Put AI-use disclosure and human
review evidence in the eventual PR. Put the exact artifact identity and
project acceptance results in the [acceptance record](../../docs/development/HOMEBREW-INSTALL-ACCEPTANCE.md).

- Verify the YAML against `content/schemas/packages/PackageInfo.json` and the
  generated manifest against `content/schemas/api/PackageManifest.json`.
  Check the filename against both the manifest ID and IPK appinfo.
- Check the public icon and open-source repository. For the project's screenshot
  gate, capture representative setup and maintenance views from the accepted
  TV build. Add public full-size HTTPS image URLs in the top-level `screenshots`
  list, in display order. Each item may have a `url` and a short `caption`
  for alt text. Upstream warns if screenshots are absent.
- Verify the final manifest at the YAML's stable latest-release URL. Its
  `ipkUrl` must still serve the accepted bytes from the original versioned
  release. Compare the public manifest and IPK against the frozen hashes
  and `SHA256SUMS`. Follow the [protected promotion procedure](../DEVELOPMENT.md#acceptance-and-existing-release-gate).
- From a current apps-repo checkout with its dependencies and Homebrew Toolbox
  installed, run the same steps as [upstream package CI](https://github.com/webosbrew/apps-repo/blob/main/.github/workflows/package-lint.yml).
  Use a temporary directory for the IPK:

  ```sh
  listing=packages/io.github.razdva122.cytvinstaller.yml
  package_file="$(mktemp -d)/installer.ipk"
  python -m repogen.lintpkg -f "$listing" --new
  python -m repogen.downloadipk -i "$listing" -o "$package_file"
  python -m repogen.check_compat -i "$listing" -p "$package_file"
  ```

### Offline catalog checks for the bundled setup on 2026-11-26

The local Installer 0.0.0 candidate for the bundled setup passed both official
schemas and all three catalog CI commands from apps-repo revision
`bc55f62416e7c87e79edf5947c56400808bf7592`.

| File or measurement | Bytes | SHA-256 |
| --- | ---: | --- |
| Installer IPK | 123,949,458 | `901190b81b3878b81a74a5c76882bb52775e138ab05c934a76c8eff9f0149a0f` |
| Serialized Homebrew manifest | 795 | `4ca78609360ffcbf8e3b2ffaf6194ade437845e17f4a824edb63093e8f8d02a1` |
| Installed file contents | 129,372,295 | — |

`repogen.lintpkg --new` returned zero using the local manifest. It warned
about missing screenshots and could not check the public icon or GitHub
licence metadata offline. `repogen.downloadipk` read a loopback HTTP copy
of the IPK and confirmed the app ID. The downloaded digest matched the
original manifest. Its `installedSize`, the IPK control field
`Installed-Size` and the sum of the regular file sizes in the data archive
agreed.

`repogen.check_compat` used Homebrew Toolbox 0.10.0 and returned zero. It
flagged the custom packager and found ES2017 features and bundled core-js.
The firmware profiles produced the following static compatibility results.

| webOS firmware profile | Chromium | ES2017 support |
| --- | ---: | --- |
| 5.3.1 | 68 | Pass |
| 6.4.0 | 79 | Pass |
| 7.4.0 | 87 | Pass |
| 8.3.0 | 94 | Pass |
| 9.2.0 | 108 | Pass |
| 10.2.0 | 120 | Pass |
| 11.2.0 | 132 | Pass |

### Previous bundled-setup preflight on 2026-11-26

Before the payload was corrected, the 123,947,008-byte IPK had SHA-256
`993be912c04dbede34ee2422e259c4fd332f87be2785e1d1a253554635652324`.
Its 795-byte manifest had SHA-256
`5465ae9f8199cabf56cda4298467eb1ac111467e136ea24d38c3efbc0ab9b1ed`.
The installed files totalled 129,365,107 bytes. Both schemas and the three
offline catalog commands passed, including the seven firmware profiles.
The linter warned about absent screenshots and offline icon and licence
checks. Toolbox flagged the custom packager. The corrected package is
identified in the newer preflight above.

### Previous artifact and public checks on 2026-11-26

These results apply to the previous Installer artifact, which still offered
component and migration choices. Fresh setup now includes both updaters and
imports compatible Home settings automatically. The offline checks for the changed package are recorded above.

The previous local Installer 0.0.0 candidate passed both upstream schemas at revision
`bc55f62416e7c87e79edf5947c56400808bf7592`. The IPK was 123,945,768 bytes,
SHA-256 `e0b87958e05660ece1773c5881194aa524185060453121b9f36e8f3e03f6d100`.
The serialized manifest SHA-256 was
`5446e40cc7a35d3dedafaa6a7a0788d7a05d94d8e5047a02c8286da16db26cea`.

| Upstream check | Observed result |
| --- | --- |
| `repogen.lintpkg --new` | Passed with the local manifest. The public source and icon resolved. The check warned about missing screenshots and requested manual license review. The [license file](../../LICENSE) contains the MIT terms and an Outfit font notice. |
| `repogen.downloadipk` | Passed using a local HTTP copy of the candidate. The downloaded SHA-256, appinfo and package ID matched. The IPK control field `Installed-Size` and manifest field `installedSize` both report 129,358,143 bytes. |
| `repogen.check_compat` | Passed with Homebrew Toolbox 0.10.0 for all seven firmware samples in the declared range (webOS 5.3.1 through 11.2.0). The verifier flagged the custom packager as a warning. |
| Live manifest URL | HTTP 404. Public delivery and real-TV acceptance remain pending. |

The catalog minimum of webOS 5.0 reflects the Node.js 8 prerequisite. LG lists
Node 8.12.0 for webOS 5.0 and Node 0.12.2 for webOS 4.x. On earlier releases,
use the computer or Android installer to check which editions are available.
[LG JavaScript service runtime table](https://webostv.developer.lge.com/develop/guides/js-service-basics#supported-nodejs-version)

The upstream IPK verifier scans JavaScript throughout the application tree.
Its unfiltered scan identified ES2017 in the embedded Node updater files,
which use async/await. All five scripts loaded by the Installer HTML parsed
as ES5. [Upstream web app analyzer](https://github.com/webosbrew/dev-toolbox-cli/blob/v20261017-2d5a7b6/common/webdetect/src/web.rs#L30-L47)

## Remaining submission gates

1. Complete the project installation, runtime, recovery, removal and physical
   Home/power cases for the selected artifact. Homebrew Channel
   [0.8.0](https://github.com/webosbrew/webos-homebrew-channel/releases/tag/v0.8.0)
   includes the access change for webOS 11. Use the current
   [verification ledger](../../docs/development/HOMEBREW-INSTALL-ACCEPTANCE.md#homebrew-080-verification-2026-11-25)
   to determine which cases still need evidence.
2. Obtain meaningful human development, testing and review. The upstream PR
   asks the submitter to attest to real-TV testing and compliance with its
   rules. Coding agents contributed to the application and this draft. Record
   the experienced developer's review and tests before making that declaration.
3. Freeze an independent Installer version and bind the approval to the exact
   IPK and serialized manifest. Development version `0.0.0` is ineligible.
   A successful candidate CI job alone cannot enable promotion.
4. After protected publication, verify the public files, complete the upstream
   checks above, and add the representative TV images. Submit the two installer
   entries for catalog maintainer review when authorized.

### First release evidence

`pending.json` records the first approved inputs. Run `python -m homebrew.promote`
in a clean workspace to reproduce that catalog from public assets. This step
does not publish files. Keep the original inputs and package hashes unchanged.
