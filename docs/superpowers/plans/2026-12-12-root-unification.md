# Unified Root Implementation Plan

> **For agentic workers:** Use `executing-plans` to implement this plan task by task. Steps use checkbox (`- [ ]`) syntax for tracking. Use subagents only when explicitly authorized.

**Goal:** Users choose Root once. The installer selects a compatible build, explains any limits and preserves a verified way back to LG Home.

**Architecture:** Keep one Root lifecycle with independent decisions for the Node build, Home adapter and permitted operations. Keep two authenticated build outputs while the TV runtimes differ. Promote each tested combination separately.

**Tech stack:** Python installer and TV services, Babel/core-js, Node.js, native ARM32 guards, Qt/QML, LS2, desktop and Android.

**Spec:** The decision table below proposes a change to the [legacy selection design](../specs/2026-11-07-legacy-root-beta-design.md). Preserve its consent, identity, recovery and package integrity requirements.

## Implementation status

The first integration groups runtime selection, retained-profile compatibility, UI and package checks. The code uses the existing Home selector and operation records. The examples below describe the initial design. `may_check_updates` takes the serialized variant, and the installer passes the selected backend separately. No new persisted plan type is needed.

The compatibility build still requires explicit confirmation. [Offline signature and recovery checks](../../history/2026-12-12-root-firmware-parity.md#signed-update-checks-on-three-firmware-runtimes) cover both resolutions and a simulated 1080p upgrade and rollback. Signed product delivery and a settings-preserving upgrade and rollback on a real TV remain open. The startup migration only changes private startup support. Keep the hardware checklist below in the release ledger when those cases are selected.

## Global constraints

- Baseline [release/next at ac7b8cae](https://github.com/Razdva122/clean-your-tv-lg-webos/tree/ac7b8cae622885cc3a55e6b0f9bc6f099f192e59). No change to a frozen candidate. Target focused PRs at `release/next` when open for integration.
- Keep system Node unchanged. Retain Python 3.9+, vendor bootstrap and module checks, ARM32 input, storage, Homebrew, package ownership and recovery requirements. Model and SDK are diagnostic context.
- Preserve triple Home, watchdog, key-up, unrelated keys, explicit Off and emergency latches. Never infer consent from `--yes`, a stored variant or the availability of another edition.
- Consult the [verification ledger](../../RELEASE-FLOW.md#verification-ledger-and-repeat-rules) before each check. Record the changed input or missing evidence. Use the project virtual environment and run `npm ci` before development checks. Commands below identify focused coverage for changed inputs.

---

## What actually needs to converge

Both installations already use `edition=root` and share the operation identity. Today `cytv/cli.py` catches an ordinary Node preflight failure, calls `cytv/root_runtime.py:offer`, changes the profile and repeats preflight. Both variants already call `cytv/root_capabilities.py:verify` to select Home. Replace the failed-first attempt and scattered policy decisions. Keep the existing backend implementations.

The [Node compatibility build](../../development/ROOT-NODE-PROTOTYPE.md) also changes service startup, deployment checks and both updaters. Deleting the marker would break compatibility with installed TVs and could expose an incompatible update. Keep `node012-beta` as a serialized identifier. It need not be a product name.

### Proposed decisions for a fresh installation

| Observed state | Installer action | User experience |
| --- | --- | --- |
| Pending work, conflicting ownership or retained Root | Resolve the original operation or inspect the installation first | Recovery or explicit reinstall review, no automatic switch |
| Node 8+ and verified System Profile | Standard Root build | Existing behavior and update prerequisites |
| Exactly Node 0.12.2 and verified System Profile | Compatibility build after vendor and package checks | Root with explicit experimental consent until accepted, ordinary updates disabled |
| Either eligible runtime, System Profile explicitly absent | Require the matching verified KeyFilters, embedded Home or ribbon adapter (schema 3, 4 or 5) | Fresh installation only, disclose experimental limits, no ordinary OTA |
| Known unsupported Node or confirmed unsupported Home | Offer No-root over existing root SSH only if independent Helper and conflict checks pass | Explicit choice or cancel |
| Unknown Node, contradictory probes, ambiguous Home or invalid package | Stop with a specific diagnostic | No guessed build or automatic fallback |
| Measured W17P installer without request attribution | Block new affected deployment before submission and before reinstall cleanup | Preserve existing recovery access |

**First release boundary.** Deliver one Root entry point and one decision path. Preserve the existing standard path. For experimental combinations, show limitations and require explicit opt-in with cancel as default until accepted. A supported combination may ship with a documented, verified computer maintenance path and no OTA. Universal OTA and a single binary are separate decisions.

## PR 1 — Isolate selection without changing production behavior

**Files:** Create `cytv/root_policy.py` and `tests/cytv/test_root_policy.py`. Use existing observations from `cytv/diagnostic_context.py`, `cytv/root_runtime.py` and `cytv/root_capabilities.py`.

- [ ] Start with a pure classifier test using the normalized version string from `collect_node_version`. Run the new module before implementing it and confirm the missing import.

```python
import unittest
from cytv.root_policy import runtime_for

class RuntimePolicy(unittest.TestCase):
    def test_exact_runtime(self):
        for value, expected in [
            ("8.0.0", "modern"), ("18.2.1", "modern"),
            ("0.12.2", "legacy"), ("0.12.3", "unsupported"),
            ("7.9.0", "unsupported"), ("0.10.25", "unsupported"),
            ("0.12.2-rc", "unknown"), ("08.0.0", "unknown"), (None, "unknown")
        ]:
            with self.subTest(value=value):
                self.assertEqual(runtime_for(value), expected)
```

- [ ] Implement the classifier. Its result selects a candidate for verification and cannot authorize a write.

```python
import re

def runtime_for(version):
    part = r"(?:0|[1-9][0-9]{0,4})"
    if not isinstance(version, str) or not re.fullmatch(rf"{part}\.{part}\.{part}", version):
        return "unknown"
    if version == "0.12.2":
        return "legacy"
    return "modern" if int(version.split(".")[0]) >= 8 else "unsupported"
```

- [ ] Add table tests crossing both eligible runtimes with System Profile and schemas 3/4/5. Encode the current upper bound on updates separately from hardware acceptance. Unknown combinations must stop.

```python
def may_check_updates(runtime, backend, schema):
    return (runtime, backend, schema) == ("modern", "system-profile", None)

assert may_check_updates("modern", "system-profile", None)
assert not may_check_updates("legacy", "system-profile", None)
for runtime in ("legacy", "modern"):
    for schema in (3, 4, 5, None):
        assert not may_check_updates(runtime, "c1-native-gate", schema)
```

- [ ] Return one immutable decision for fresh Root setup after the existing probes pass. Only the policy maps runtime to a stored identifier. The caller must handle unknown or unsupported results before requesting a decision. A future promotion changes the tested combinations here without implicitly enabling OTA.

```python
from typing import NamedTuple, Optional

class RootPlan(NamedTuple):
    variant: Optional[str]
    backend: str
    schema: Optional[int]
    experimental: bool
    updates_permitted: bool

def fresh_plan(runtime, backend, schema):
    profile = backend == "system-profile" and schema is None
    compositor = (backend == "c1-native-gate" and type(schema) is int
                  and schema in (3, 4, 5))
    if runtime not in ("modern", "legacy") or not (profile or compositor):
        raise ValueError("Unverified Root combination")
    return RootPlan("node012-beta" if runtime == "legacy" else None,
                    backend, schema, runtime == "legacy" or compositor,
                    may_check_updates(runtime, backend, schema))

assert fresh_plan("modern", "c1-native-gate", 4).experimental
assert fresh_plan("legacy", "system-profile", None).variant == "node012-beta"
```

- [ ] Run `.venv-cytv/bin/python -m unittest tests.cytv.test_root_policy tests.cytv.test_root_runtime tests.cytv.test_root_capabilities`. Commit when the table passes and existing choices are unchanged.

## PR 2 — Prove existing installations survive the transition

**Files:** `cytv/state.py`, `cytv/recovery.py`, `cytv/root_passive.py`, `cytv/beta_startup_migration.py`, `cytv/operations.py`, `root-edition/beta_startup_migration.py`. Prefer regression fixtures over changes to working recovery protocols.

- [ ] Extend `test_beta_choice_keeps_root_operation_identity` in `tests/cytv/test_root_runtime.py` with pre-change ordinary and Beta profiles. Assert the same identity after reopening the test store.

```python
beta = state.target(**normal, root_variant="node012-beta")
store = state.Store(tmp)
self.assertEqual(store.device_path(normal), store.device_path(beta))
self.assertIsNotNone(store.pending(beta))
self.assertEqual(store.pending(normal), store.pending(beta))
```

- [ ] Exercise status, repair, resume, rollback and removal against old receipts and interrupted stages. Bind continuation to the original connection, host key, operation and package proofs. On mismatch preserve records and stop. A changed Node version cannot authorize converting an installed package. Keep the existing Node-specific cleanup support for ordinary profiles.
- [ ] Preserve `--root-variant node012-beta`, `migrate-root-beta` and `--rollback-beta-startup`. Test the [retained B9 migration](../../history/2026-11-20-issue160-beta-startup-migration.md) with Change Home off, interruption and inverse. It replaces private startup support only. Opening a saved profile must never trigger migration, reinstall, preference deletion or reactivation.
- [ ] Run `.venv-cytv/bin/python -m unittest tests.cytv.test_root_runtime tests.cytv.test_root_install_recovery tests.cytv.test_beta_startup_migration tests.cytv.test_root_reinstallation tests.cytv.test_simple_root_removal`. Commit the compatibility baseline before changing selection.

## PR 3 — Route all frontends through one Root setup

**Files:** `cytv/cli.py`, `cytv/root_runtime.py`, `cytv/operations.py`, `cytv/checks.py`, `cytv/root_gate.py`, `cytv/gui.py`, `cytv/desktop.py`, `cytv/translations.py`, `cytv/diagnostics.py`, `android/app/src/main/python/android_bridge.py`, `android/app/src/main/assets/ui/app.js` and `android/app/src/main/java/com/cleanyourtv/android/MainActivity.kt`.

- [ ] Add failing CLI and GUI cases for a fresh 0.12.2 TV. Assert one Root flow, no initial Node 8+ error, no separate edition choice for the runtime, explicit consent while experimental, and zero profile changes or TV writes on cancel. Verify Android round-trips the same saved identity.
- [ ] Split read-only selection from provisioning. Check original operations across editions and retained state first. For fresh setup use `runtime_for` only with a successful version read. Recheck the executable Node probe, vendor modules, W17P guard, payload, capacity, Home and input before applicable writes. Keep separate confirmation for optional Python. Recheck critical evidence immediately before cleanup or submission.
- [ ] Resolve the candidate in memory. Use the existing verified payload selector, invalidate graphics selection on a variant change, then select 720p or 1080p. Call `fresh_plan` with the verified runtime, `home_backend` and `home_backend_schema`. Reject disagreement with the selected manifest's `runtime_variant`. After consent persist the chosen identity before submission. Preserve device-side admission. Distinguish cancellation, failed checks and unknown submission results. Never retry a submission via another backend.
- [ ] Keep `offer` for explicitly verified No-root alternatives. Keep Root and No-root prompts separate. Render the same decision in CLI, desktop and Android. Show specific limits such as “Automatic updates are unavailable on this TV.” Keep runtime, backend, schema and refusal reason in allowlisted diagnostics.
- [ ] Update `docs/INSTALL.md`, `docs/CLI.md`, `docs/DESKTOP_INSTALL.md`, `docs/COMPATIBILITY.md`, `docs/RECOVERY.md`, `android/README.md` and relevant `docs/i18n/` guides with the shipped controls. Preserve anchors and historical reports. Explain that refusal precedes removal on affected TVs.
- [ ] Run `.venv-cytv/bin/python -m unittest tests.cytv.test_cli tests.cytv.test_gui tests.cytv.test_root_preflight tests.cytv.test_root_gate tests.cytv.test_root_runtime tests.cytv.test_root_beta_diagnostics` and `scripts/test.sh android`. Commit after cancellation, refusal, retained profiles and successful selection agree across frontends.

## PR 4 — Verify delivery and maintenance before stable promotion

**Files:** `scripts/build-cytv.py`, `scripts/root_node_build.py`, `root-edition/build.py`, `root-edition/deploy.py`, `root-edition/provision.py`, `cytv/operations.py`, `cytv/root_pc_update.py`, `root-edition/ui/root-updates.js`, `root-edition/updater/cli.py`, `system-updater/setup.py` and `system-updater/cli.py`.

- [ ] Test cross-build rejection for both resolutions and both backend families, including mixed or tampered outer and nested manifests. Preserve build-time Node policy, authenticated runtime markers and unmodified QML assets. No system Node replacement or runtime override.
- [ ] Use `may_check_updates` as an upper bound on host offers. Keep all existing supervisor, transaction and device checks. Separate recovery readiness from update eligibility in the displayed outcome. Preserve the existing activation journal meaning of `updates_ready`. Test that both legacy updater entry points refuse new checks and installs before network or transaction work while recovery remains reachable.
- [ ] Establish a supported upgrade route from a previous installation for each combination proposed as stable. Currently `update-root` excludes Beta and compositor setup is fresh-only. Demonstrate an authenticated upgrade preserving settings and a working inverse, or keep the combination experimental. A destructive reinstall and the B9 startup migration do not satisfy this test.
- [ ] For any new upgrade route, first test version and variant binding, insufficient storage, interruption before and after submission, lost reply, same-operation resume and rollback. Require a verified backup and stock Home recovery before replacement. Treat an unresolved transaction as pending. Scope this work to the combinations being promoted.
- [ ] With `NODE012` pointing to exact Node 0.12.2, run `.venv-cytv/bin/python tests/root-node-compat.py --beta` and `.venv-cytv/bin/python -m unittest tests.cytv.test_legacy_beta_build tests.setup.test_root_c1_payload tests.cytv.test_root_pc_update tests.system_updates.test_legacy_root_contract`. Record skips as gaps. Commit verified policy and package tests. Keep OTA disabled for unqualified combinations.

## Device acceptance and rollout

Use the [TV development workflow](../../development/TV-DEVELOPMENT.md) and [release flow](../../RELEASE-FLOW.md). Start with a modern System Profile control and one available legacy combination. Record runtime, adapter/schema, model, firmware, remote, installer, resolution and artifact hashes for every proposed promotion. Each additional adapter needs its own evidence.

- [ ] **RU-01** Replay [W17P](../../development/TV-DEVELOPMENT.md#w17p-root-beta-package-completion) refusal before upload and destructive cleanup. Use [B9](../../history/2026-11-20-issue160-beta-startup-migration.md), [embedded Home](../../history/2026-11-20-embedded-home-adapter.md) and [factory ribbon](../../history/2026-12-05-issue964-root-home.md) offline fixtures for affected adapters. Keep their physical limits explicit.
- [ ] **RU-02** Verify fresh install, LS2 recovery integrity, explicit activation, network Home from Media Player and physical Magic Remote Home. Check Back, key-up, volume, pointer, sound and the target surface.
- [ ] **RU-03** Verify triple Home and watchdog recovery, stock Home readback and preserved emergency stop after restart. Confirm explicit Off remains off.
- [ ] **RU-04** Check software restart, short and long standby, and AC cold boot independently. Verify routing, controller health, startup behavior and audio after each.
- [ ] **RU-05** Upgrade a retained installation, verify settings, interrupt and resume the supported transaction, then verify rollback and LG Home restoration. Confirm blocked OTA remains blocked. Test real OTA only where offered.
- [ ] **RU-06** After all independent cases requiring the installed state, verify removal and stock Home from Media Player, including the stock ribbon where applicable. Verify clean state and an explicitly authorized reinstall when affected.

Copy selected cases with stable IDs per combination into the existing release ledger. Reuse matching evidence. Record passes, failures, reused results, concrete blockers, approved deferrals and remaining independent cases before fixes or rollback. Pin the final candidate and complete affected acceptance on its artifacts. Hardware gaps keep that combination experimental. Loss of control, audio, data, emergency exit, update integrity or recovery blocks delivery of the affected change.

**Promotion and fallback.** Remove the experimental prompt only for accepted combinations with enforceable capability checks. If tested and untested implementations cannot be distinguished reliably, keep consent for the whole affected group. On regression, withdraw new eligibility while preserving installed identities, status, repair, rollback and removal. Never silently reroute an existing installation. Revisit shared OTA only after variant-specific signed delivery, interrupted update recovery and rollback pass on the target runtime.
