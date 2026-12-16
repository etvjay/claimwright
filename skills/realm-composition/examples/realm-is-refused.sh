#!/bin/sh
# expect: 1
# The same entry point, called from a code realm instead of a user. The gateway's guard reads
# cur.Previous().IsUserCall(), which is false here, so the call is refused. The exit code is 1
# because the thing being demonstrated is the refusal; the script exits 2 if the refusal did not
# happen, so a broken guard cannot pass as a working example.
set -eu
REPO=$(cd "$(dirname "$0")/../../.." && pwd)
TOOLCHAIN=${REALM_HOME:-$HOME/.realm}/toolchain
GNO=$(ls "$TOOLCHAIN"/gno-*/gno_linux_amd64 2>/dev/null | head -1 || true)
if [ -z "$GNO" ] || [ ! -x "$GNO" ]; then
  echo "no pinned toolchain; run: realm doctor --provision" >&2
  exit 2
fi
SRC=$(dirname "$GNO")/gno-src

scratch=$(mktemp -d "${TMPDIR:-/tmp}/realm-compose-skill-XXXXXX")
trap 'rm -rf "$scratch"' EXIT INT TERM
: > "$scratch/gnowork.toml"
mkdir -p "$scratch/gateway" "$scratch/caller"
cp "$REPO/gateway/gateway.gno" "$REPO/gateway/gnomod.toml" "$scratch/gateway/"
echo "gateway bytes: $(sha256sum "$REPO/gateway/gateway.gno" | cut -d' ' -f1)"

printf 'module = "gno.land/r/realm-ai-lab-skill/caller"\ngno = "0.9"\n' > "$scratch/caller/gnomod.toml"
cat > "$scratch/caller/caller.gno" <<'GNO'
package caller

import gw "gno.land/r/realm-ai-lab/gateway"

func Open(cur realm, worker string) int {
	return gw.Request(cross(cur), worker)
}
GNO
cat > "$scratch/caller/caller_test.gno" <<'GNO'
package caller

import "testing"

func TestRealmOpensAJob(cur realm, t *testing.T) {
	Open(cross(cur), "g1jg8mtutu9khhfwc4nxmuhcpftf0pajdhfvsqf5")
	t.Fatal("a code realm was accepted where only a user call is allowed")
}
GNO

set +e
out=$(cd "$scratch" && GNOROOT="$SRC" "$GNO" test -root-dir "$SRC" -v ./caller 2>&1)
code=$?
set -e
if [ "$code" -eq 0 ]; then
  echo "a code realm opened a job: the user-only guard did not fire" >&2
  exit 2
fi
if ! printf '%s' "$out" | grep -qF 'caller must be the transaction signer'; then
  echo "the call failed, but not with the user-only guard:" >&2
  printf '%s\n' "$out" | head -12 >&2
  exit 2
fi
echo "refused: caller must be the transaction signer"
echo "the previous realm was the caller package, not a user; the panic aborted the call"
exit 1
