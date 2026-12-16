#!/bin/sh
# Run the Phase 2 gate inside a clean container and rewrite eval/reads/container-gate.txt.
#
# This is the expensive half: it builds the image, downloads the pinned toolchain,
# and runs two projects' four gates. It needs docker and network once. The scored
# half is check.sh, which is offline and fails as soon as the toolkit moves.
set -eu
HERE=$(cd "$(dirname "$0")" && pwd)
REPO=$(cd "$HERE/../.." && pwd)
READS="$REPO/eval/reads"

command -v docker >/dev/null 2>&1 || {
  echo "docker is required to run the container gate" >&2
  exit 1
}

dirty=$(git -C "$REPO" status --porcelain -- realm bin setup.py)
if [ -n "$dirty" ]; then
  echo "the toolkit paths are not clean; commit them first, because the archive names a commit:" >&2
  echo "$dirty" >&2
  exit 1
fi

commit=$(git -C "$REPO" rev-parse HEAD)
image="realm-gate:$commit"
docker build -q -t "$image" "$HERE" >/dev/null

out=$(mktemp -d "${TMPDIR:-/tmp}/realm-container-XXXXXX")
trap 'rm -rf "$out"' EXIT

started=$(date +%s)
if docker run --rm \
    -v "$REPO":/src:ro \
    -v "$HERE":/harness:ro \
    "$image" sh /harness/run-inside.sh > "$out/body.txt" 2>&1; then
  code=0
else
  code=$?
fi
seconds=$(( $(date +%s) - started ))
image_id=$(docker image inspect --format '{{.Id}}' "$image")

mkdir -p "$READS"
{
  echo "# command: sh eval/container/reproduce.sh"
  echo "# commit: $commit"
  echo "# exit: $code"
  echo "# seconds: $seconds"
  echo "# image: $image_id"
  cat "$out/body.txt"
} > "$READS/container-gate.txt"
tail -2 "$READS/container-gate.txt"
exit "$code"
