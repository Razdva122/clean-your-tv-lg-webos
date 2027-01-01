#!/usr/bin/env bash
# Exercise the trusted checkout layout before spending a full platform matrix.
# Only committed source and ephemeral fixture keys. No release credentials.
set -euo pipefail
revision=$(git rev-parse HEAD)
workspace=$(mktemp -d)
workspace=$(cd "$workspace" && pwd -P)
cleanup() {
  local tree
  for tree in "$workspace/pair-tools" "$workspace/qa-tools"; do
    if [[ -f "$tree/.git" ]]; then git worktree remove --force "$tree"; fi
  done
  rmdir "$workspace"
}
trap cleanup EXIT
git worktree add --quiet --detach "$workspace/qa-tools" "$revision"
(
  cd "$workspace/qa-tools"
  export GITHUB_WORKSPACE="$workspace" GITHUB_SHA="$revision"
  "${PYTHON:-python}" -m homebrew.transition.qa "$GITHUB_WORKSPACE/pair-tools" "$GITHUB_SHA"
  test -f ../pair-tools/scripts/sign-system-candidate.cjs
  node ../pair-tools/tests/system_updates/candidate-signing.cjs --single-tile
)
(
  cd "$workspace/qa-tools"
  "${PYTHON:-python}" scripts/no-root-replay.py
  PYTHONPATH="$PWD:$PWD/tests/cytv" "${PYTHON:-python}" -B -m unittest test_system_updates.SystemBootstrapTests
  # Use the product build's identity projection only in this disposable copy.
  "${PYTHON:-python}" -c 'from pathlib import Path; from homebrew.transition.components import bind_sources; bind_sources(Path.cwd())'
  PYTHONPATH="$PWD" "${PYTHON:-python}" tests/system_updates/release_transitions.py
)
