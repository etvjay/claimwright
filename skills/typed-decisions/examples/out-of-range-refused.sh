#!/bin/sh
# expect: 1
# An input outside the declared range is refused, not scored. The scratch package is the shipped
# inference.gno plus one test that calls it with 8193, so the refusal comes from the same bytes a
# realm would run.
set -eu
REPO=$(cd "$(dirname "$0")/../../.." && pwd)
TOOLCHAIN=${REALM_HOME:-$HOME/.realm}/toolchain
GNO=$(ls "$TOOLCHAIN"/gno-*/gno_linux_amd64 2>/dev/null | head -1 || true)
if [ -z "$GNO" ] || [ ! -x "$GNO" ]; then
  echo "no pinned toolchain; run: realm doctor --provision" >&2
  exit 2
fi
SRC=$(dirname "$GNO")/gno-src

scratch=$(mktemp -d "${TMPDIR:-/tmp}/realm-typed-skill-XXXXXX")
trap 'rm -rf "$scratch"' EXIT INT TERM
cp "$REPO/inference/inference.gno" "$REPO/inference/gnomod.toml" "$scratch/"
echo "inference bytes: $(sha256sum "$REPO/inference/inference.gno" | cut -d' ' -f1)"

cat > "$scratch/refusal_test.gno" <<'GNO'
package inference

import "testing"

func TestOutOfRangeIsRefused(t *testing.T) {
	defer func() {
		if r := recover(); r == nil {
			t.Fatal("an out-of-range input was scored instead of refused")
		} else {
			t.Log("refused:", r)
		}
	}()
	Score([8]int64{8193})
}
GNO

cd "$scratch"
if ! out=$(GNOROOT="$SRC" "$GNO" test -root-dir "$SRC" -v -run TestOutOfRangeIsRefused . 2>&1); then
  printf '%s\n' "$out"
  echo "the refusal test failed, so the refusal was not observed" >&2
  exit 2
fi
printf '%s\n' "$out" | grep -E '^(refused:|--- PASS)'
echo "no class and no score were produced for 8193; the caller got a refusal"
exit 1
