#!/bin/sh
# secrets.sh — no credential-shaped literal in the tracked tree, counted rather than assumed.
#
# The patterns are the key and private-key shapes themselves, so a file that merely names the
# shape (this scanner) does not match. That file is excluded rather than special-cased.
set -eu
REPO=$(cd "$(dirname "$0")/.." && pwd)
total=0
for pattern in 'sk-or-v1-[0-9a-f]{64}' '-----BEGIN[A-Z ]*PRIVATE KEY-----'; do
  hits=$(git -C "$REPO" grep -lIE -- "$pattern" -- . ':!eval/secrets.sh' | tr '\n' ' ' || true)
  if [ -n "$hits" ]; then
    echo "pattern [$pattern] appears in: $hits"
    total=$((total + 1))
  else
    echo "pattern [$pattern]: no tracked file"
  fi
done
echo "tracked files matching a credential shape (scanner excluded): $total"
[ "$total" -eq 0 ]
