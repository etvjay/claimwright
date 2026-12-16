#!/bin/sh
# expect: 0
# A user opens a job through the shipped gateway. The scratch workspace holds the gateway bytes
# copied from this repository, so the call reaches the code that ships, not a stand-in for it.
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
mkdir -p "$scratch/gateway" "$scratch/user"
cp "$REPO/gateway/gateway.gno" "$REPO/gateway/gnomod.toml" "$scratch/gateway/"
echo "gateway bytes: $(sha256sum "$REPO/gateway/gateway.gno" | cut -d' ' -f1)"

printf 'module = "gno.land/r/realm-ai-lab-skill/user"\ngno = "0.9"\n' > "$scratch/user/gnomod.toml"
cat > "$scratch/user/user_test.gno" <<'GNO'
package user

import (
	"testing"

	"chain"

	gw "gno.land/r/realm-ai-lab/gateway"
)

func TestUserOpensAJob(cur realm, t *testing.T) {
	testing.SetRealm(testing.NewUserRealm(chain.PackageAddress("gno.land/r/realm-ai-lab-skill/user")))
	id := gw.Request(cross(cur), "g1jg8mtutu9khhfwc4nxmuhcpftf0pajdhfvsqf5")
	t.Log("id:", id)
}
GNO

cd "$scratch"
GNOROOT="$SRC" "$GNO" test -root-dir "$SRC" -v ./user
