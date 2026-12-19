# A1 Home Chooser removal and LS2 readback

## Report and scope

The [December report](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/997#issuecomment-7815236894)
and [preceding setup](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/997#issuecomment-7814394681)
cover an OLED48A19LA, firmware 03.53.45, webOS SDK 6.5.3, Magic Remote
and Windows Desktop [1.34.1128](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/49957071127)
with standard Root and Home Chooser. The installer reported cytv 0.28.0.
[Build metadata](https://github.com/Razdva122/clean-your-tv-lg-webos/blob/b6241373f9182507e8f6c78fc59fadb3abe8ee56/release-versions.json)
lists Root 0.30.0. Installed component versions were not read independently.
With LG Home selected,
uninstall should complete and keep LG Home. The recorder observed LS2 files
restored and scanned at uptime 700.6 s, controls restored at 706.4 s, a
second scan at 711.1 s and then submission of the preview removal. The
connection dropped around 711.6 s with the files still present at the last
sample. The owner reported a restart and an app removal event after boot.
Continuing removal reached `verified-clean`.

The [earlier 1.34.1095 failure](https://github.com/Razdva122/clean-your-tv-lg-webos/pull/1085#issuecomment-7717063168)
predates the additional Chooser check in #1109. The later trace does not
identify a crashing process. A second scan is redundant in the successful
rollback path. Eliminating it cannot establish a fix for the restart.

## Offline firmware check on December 19

Used [LG's OLED48A19LA image](https://www.lg.com/de/support/produkt-hilfe/cs-OLED48A19LA.AVS/)
and the [same ZIP digest and extraction pin as #830](2026-11-26-issue830-edition-transition.md).
`unzip -tq` passed. The EPK SHA-256 was
`ed3dcd87351dea265ef867db287905ebfceca3229ef9a62ab8da147f4f3e7399`.
Pinned epk2extract at `a0ccd8a4` reported successful header and segment
checks. Extracted build `03.53.45.01-HE_DTV_W21U_AFADATAA`.

| Factory file | SHA-256 |
| --- | --- |
| `/usr/sbin/ls-control` | `0c645806d10bf5255f766dc320c9c163cb66abf1593040b2cd6a68821ec52a30` |
| `/usr/sbin/ls-hubd` | `943d1c6c55aa723d00f288b019fd7424765f24a1e1a3f727937743da25bbb987` |
| `/usr/bin/luna-send` | `aa9b390478d1924f884a772eb6979f292dcc86d3e09aa331358c3fd932749244` |

Ran the factory shell, hub and client with QEMU ARM 7.2.22, the W21U
loader, libraries, configuration and factory manifests in an unprivileged,
network-disabled container. The factory tree was read-only. The client
emulator used the executable path expected by the stock role. Temporary
paths, process lookup and sleep were supplied by the harness. The real
subscription replies were retained in the guest for observation.

1. With no developer manifest, the named `c1AdapterStatus` request returned
   the exact missing-service response before and after two full scans.
2. In disposable developer storage, model the SDK service and use the
   1.34.1128 `provision.plan` output with `COMPOSITOR_CAPABILITIES`.
   Confirm all three lease methods with `queryServicePermissions`. Restore
   the original SDK fixture and run `ls-control scan-services` once. The
   subscription received `scan complete`. The hub no longer listed
   `c1AdapterStatus`, `c1Home` or `c1Lease`. A named request returned
   `errorCode: -1` with the exact missing-service text for the lease name.
   A second scan returned the same result. Both scans completed normally.
3. Separately model subscription success, denial and loss of the second
   reply with the same factory shell script. All exited zero. Only the
   success case observed completion. A scan exit alone cannot authorize
   package removal.

The app installer, live TV registry, physical remote, boot, standby and
hardware rollback were outside this guest. The experiment did not reproduce
the TV restart. The open question is whether a real registered preview can
finish removal on the affected firmware without restarting. No additional
owner action was requested.

## Coordinator regression

The `PartialDeviceRemoval` fixture exercises the actual cleanup coordinator,
with modeled files, registration replies and package operations. The exact
missing-service reply above led to two full scan requests before removal on
both `b6241373` and integration base `4669671d`. The path at `5a6e081d` requests
one scan after rollback. It checks the restored files on both sides of the
live probe. With a lost package reply, a new invocation scans again before
checking the alias, even at the controls-restored checkpoint. A changed
snapshot or a denied probe blocks removal. No scan flag is written to disk.

Run from the checkout root with the project's Python environment:

```sh
PYTHONPATH=root-edition:root-edition/runtime:root-edition/tests \
  .venv-cytv/bin/python -m unittest test_clean_removal test_simple_removal \
  test_root_provision test_install_home_chooser test_external_home \
  test_install_driver test_update_setup
```

## W21U restart and continuation

The earlier scan check did not cover removal of the restored registration.
For standard Root with Home Chooser, a compositor snapshot and the exact
factory hub digest above, the coordinator now pauses before package removal.
It saves the digest of the restored snapshot in the existing removal journal
and binds the restart to the session that completed rollback. The installer
uses its existing restart prompt. It does not reboot the TV automatically.

Continuing in the same session leaves the package in place. In a new session
the coordinator checks the snapshot digest, both file readbacks and the live
alias without issuing another full scan. A failed readback blocks removal
and allows another check without repeating the restart. No new permission or
network endpoint is needed. Other hub builds retain their previous scan path.

The offline check used two separate QEMU ARM 7.2.22 boots with Linux
6.1.0-58-armmp, the read-only LG filesystem above, private ARM Python
3.13.17 and the packaged Root Updater coordinator. In the first guest,
rollback restored the modeled SDK registration, the factory scan ran once
and the coordinator withheld removal on both attempts. The second guest
loaded the restored files at startup and resumed the first guest's journal.
The factory service acknowledged deregistration, the preview method was
absent on readback and the hub still answered a separate query.

The harness used the factory LS2 client for deregistration. It modeled
the app installer, catalogue, package terminal and unrelated TV services.
This verifies the registration step and the coordinator's restart handling.
The cause inside the firmware remains unknown. A complete removal through
the TV installer and the physical A1 restart behavior remain unverified.
