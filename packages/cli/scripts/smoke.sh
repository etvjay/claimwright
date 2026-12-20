#!/bin/sh
set -eu

package=$(CDPATH='' cd -- "$(dirname -- "$0")/.." && pwd)
scratch=$(mktemp -d)
trap 'rm -r -- "$scratch"' EXIT
mkdir "$scratch/install" "$scratch/tmp"
export TMPDIR="$scratch/tmp"
export npm_config_cache="$scratch/npm-cache"

cd "$package"
npm pack --json --pack-destination "$scratch" > "$scratch/pack.json"
filename=$(python3 - "$scratch/pack.json" <<'PY'
import json
from pathlib import Path
import sys

pack, = json.loads(Path(sys.argv[1]).read_text())
files = {entry["path"] for entry in pack["files"]}
assert {"bin/claimwright.mjs", "runtime/setup.py", "runtime/realm/cli.py",
        "runtime/docker/broker.Dockerfile", "runtime/realm/templates/agreement/capsule.json"} <= files
assert not any({".git", ".realm", ".env", "node_modules", "__pycache__"} & set(path.split("/"))
               for path in files)
print(pack["filename"])
PY
)
tarball="$scratch/$filename"
cd "$scratch/install"
npm init -y >/dev/null
empty="$scratch/empty-realm-home"
REALM_HOME="$empty" npx --yes --package "$tarball" -- claimwright patterns > "$scratch/patterns"
grep -q 'review-workflow' "$scratch/patterns"
test ! -e "$empty"
test ! -e node_modules
npm install --no-audit --no-fund "$tarball"

cli="$PWD/node_modules/.bin/claimwright"
# The published command must name itself, not the historical `realm` entry point.
"$cli" --version | grep -qx 'claimwright 0\.1\.0'
"$cli" --help 2>&1 | grep -q '^usage: claimwright'
REALM_HOME="$empty" "$cli" patterns show agreement > "$scratch/starter"
test ! -e "$empty"
code=0
REALM_HOME="$empty" "$cli" init "$scratch/blocked" > "$scratch/blocked.log" 2>&1 || code=$?
test "$code" -eq 3
test ! -e "$empty"
test ! -e "$scratch/blocked"
grep -q 'toolchain is not provisioned' "$scratch/blocked.log"

"$cli" init "$scratch/agreement" --pattern agreement > "$scratch/init"
cd "$scratch/agreement"
"$cli" doctor > "$scratch/doctor"
head -1 "$scratch/doctor" | grep -qx 'claimwright 0\.1\.0 doctor'
"$cli" test --json > "$scratch/gates.json"
"$cli" verify --capsule ./capsule.json > "$scratch/verify.json"
"$cli" deploy --network onyx --json > "$scratch/plan.json"

printf '\nthis is not valid Gno\n' >> agreement.gno
code=0
"$cli" test --json > "$scratch/failure.json" || code=$?
test "$code" -eq 1
"$cli" replay last > "$scratch/replay.json"

python3 - "$scratch" <<'PY'
import json
from pathlib import Path
import sys

root = Path(sys.argv[1])
load = lambda name: json.loads((root / f"{name}.json").read_text())
gates = load("gates")
assert gates["ok"] and gates["gates"] == "4/4", gates
cases = {case["name"]: case for step in gates["steps"] for case in step["cases"]}
for name in ("acceptance", "rejection"):
    assert cases[name]["ok"], cases[name]
assert "unauthorized fulfiller" in str(cases["rejection"]), cases["rejection"]
verify = load("verify")
assert verify["ok"] and verify["digests"]["manifest"].startswith("sha256:")
plan = load("plan")
assert plan["chainid"] == "onyx-1" and not plan["broadcast"]
assert len(plan["steps"]) == 6 and plan["transactions"] == []
assert load("replay")["reproduced"]
print("Packed CLI: catalogue, unprovisioned refusal, GATES 4/4, acceptance, "
      "unauthorized fulfiller refusal, digest, six-step unsigned plan, and replay verified")
PY
