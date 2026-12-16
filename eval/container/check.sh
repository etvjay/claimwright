#!/bin/sh
# check.sh — the offline half of the container gate.
#
# A container read is earned once and then cited. This checks that it is still
# about the toolkit in this tree: the archive names a commit that exists here,
# still exits 0, carries every line the gate requires, and the toolkit files have
# not changed since that commit. Moving realm/, bin/, or setup.py invalidates it
# until reproduce.sh is run again.
set -eu
HERE=$(cd "$(dirname "$0")" && pwd)
REPO=$(cd "$HERE/../.." && pwd)
READ="$REPO/eval/reads/container-gate.txt"

[ -f "$READ" ] || { echo "no container-gate read: run sh eval/container/reproduce.sh"; exit 1; }

commit=$(sed -n 's/^# commit: //p' "$READ" | head -1)
code=$(sed -n 's/^# exit: //p' "$READ" | head -1)
[ -n "$commit" ] || { echo "the container-gate read names no commit"; exit 1; }
git -C "$REPO" cat-file -e "$commit^{commit}" 2>/dev/null || {
  echo "the archived commit $commit is not in this repository"; exit 1; }
[ "$code" = "0" ] || { echo "the archived container gate exited $code"; exit 1; }

drift=$(git -C "$REPO" diff --name-only "$commit" HEAD -- realm bin setup.py)
if [ -n "$drift" ]; then
  echo "the toolkit changed after the archived container gate ($commit):"
  echo "$drift"
  echo "re-run sh eval/container/reproduce.sh"
  exit 1
fi

missing=0
require() {
  if ! grep -qF -- "$1" "$READ"; then
    echo "the archived read is missing: $1"
    missing=1
  fi
}
require "container: yes"
require "toolchain in clone: absent"
require "realm home before provision: absent"
require "doctor-before exit: 3"
require "provision exit: 1"
require "agreement test exit: 0"
require "service-agreement test exit: 0"
require "agreement doctor exit: 0"
require "service-agreement doctor exit: 0"
require "CONTAINER GATE PASS"
[ "$missing" -eq 0 ] || exit 1

[ "$(grep -cx 'GATES 4/4' "$READ")" -eq 2 ] || {
  echo "the read does not carry exactly two GATES 4/4 lines"; exit 1; }
grep -qE '^case acceptance PASS: .*"state": "accepted"' "$READ" || {
  echo "the archive carries no accepted fulfillment"; exit 1; }
grep -qE '^case rejection PASS: .*unauthorized fulfiller' "$READ" || {
  echo "the archive carries no named rejection"; exit 1; }

echo "container gate current at $commit: two projects at GATES 4/4, one acceptance and one named rejection, toolkit unchanged since"
