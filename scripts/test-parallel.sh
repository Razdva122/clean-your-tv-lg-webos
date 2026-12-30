#!/usr/bin/env bash
# Keep both workers in the job that owns the authenticated receipt.
set -euo pipefail

mode=${1:?Expected desktop or runtime}
shift
case "$mode" in
  desktop)
    mkdir -p "${1:?Expected timing output directory}"
    timings=$(cd "$1" && pwd)
    PYTHON=$("${PYTHON:-python}" -c 'import sys; print(sys.executable)')
    export PYTHON
    ;;
  runtime)
    shard=${1:?Expected shard}
    shift
    other=()
    installer=false
    for component in "$@"; do
      if [[ "$component" == installer ]]; then installer=true; else other+=("$component"); fi
    done
    # A focused run with just one group needs no second checkout.
    if [[ "$installer" == false || ${#other[@]} == 0 ]]; then
      (( $# > 0 )) || exit 2
      exec scripts/test.sh --shard "$shard" "$@"
    fi
    ;;
  *) exit 2 ;;
esac

# Firmware fixtures validate every ancestor. Keep the same trusted parents
# as the primary checkout, away from the world-writable system temp directory.
checkout=$(mktemp -d "$(dirname "$PWD")/.cytv-parallel.XXXXXXXX")
git worktree add --quiet --detach "$checkout" HEAD || { rmdir "$checkout"; exit 1; }
trap 'git worktree remove --force "$checkout"' EXIT
cp -R node_modules "$checkout/node_modules"
if [[ -d build/chinese-font-cache/sources ]]; then
  mkdir -p "$checkout/build/chinese-font-cache"
  cp -R build/chinese-font-cache/sources "$checkout/build/chinese-font-cache/"
fi

run_shard() {
  "$PYTHON" scripts/test-shard.py --shard "$1/2" -s tests/cytv -v \
    --timings "$timings/cytv-$1-of-2.json"
}

status=0
if [[ "$mode" == desktop ]]; then
  (cd "$checkout" && run_shard 1) &
  first=$!
  run_shard 2 || status=1
else
  (cd "$checkout" && scripts/test.sh --shard "$shard" installer) &
  first=$!
  scripts/test.sh --shard "$shard" "${other[@]}" || status=1
fi
wait "$first" || status=1
exit "$status"
