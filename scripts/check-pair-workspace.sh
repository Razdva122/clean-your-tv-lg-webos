#!/usr/bin/env bash
# Exercise the trusted checkout layout before spending a full platform matrix.
# Only committed source is used. No candidate archive, key or publication access.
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
)
