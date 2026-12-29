# v1.38.2 RC1 verification

Handoff 2026-12-29 07:18:39 UTC. [Candidate PR](https://github.com/Razdva122/clean-your-tv-lg-webos/pull/1293).
Shipping and device acceptance are pending. Record the source, trusted run,
attempt and artifact hashes before accepting a build.

## Scope and preflight

- #1287, #1294 and #1295 passed their PR checks. The integrated Git tree at
  21fb6087420450c8826ff8c5bffd8b2d72437751 matched the combined local test tree.
  Six Homebrew Pages tests and four README tests passed. The validator from
  main accepted the candidate README. No linked issues in the collected plan.
- The previous signed v1.38.1 Engine and the candidate installer Engine
  1.2.30 matched SHA-256
  3b0931d0992894a4fcc8b54f353549fb7d045556b7978b2dbbe30b1c6c58696f.
  Helper and its public baseline are unchanged. No new Homebrew promotion.
- Review covered README, release notes, Homebrew setup, recovery and the
  localized guide links. The dock correction changes no controls, privileges,
  prerequisites or recovery steps. The separate site needs its own catalog refresh.

## Selected verification

| ID | Evidence needed | State |
| --- | --- | --- |
| RC1-01 | Trusted full candidate and platform artifacts for the frozen source | Pending |
| RC1-02 | Scroll through dock rows, verify title clearance and restore header in both editions | PR browser checks passed, candidate validation pending |
| RC1-03 | Root and No-root summaries, matching YAML, package identity and catalog hashes | Combined Pages tests passed, package verification tracked on PR |
| RC1-04 | Legacy page paths, queries, fragments and direct JSON | Five browser routes and catalog checks on #1295, deployment outside RC |
| RC1-05 | Verify packaged launcher versions and unchanged Helper and Engine against signed baselines | Pending build |
| RC1-06 | C3 Root dock scroll and network Home on the selected authenticated build | Pending artifact and device window |

## Separate unresolved work

No migration code is included. On the C3, T1 through T5 passed. T6 was
denied on both attempts. The source retained settings and Home. T7 and the
target Stop part of T8 need a verified receipt. Independent recovery passed.
See [#1296](https://github.com/Razdva122/clean-your-tv-lg-webos/pull/1296).
The W17M change in [#1292](https://github.com/Razdva122/clean-your-tv-lg-webos/pull/1292)
needs exact-head checks and target hardware evidence. No C3 result substitutes
for W17M registration, boot recovery or persistence after cold boot.
