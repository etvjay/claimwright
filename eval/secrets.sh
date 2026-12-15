#!/bin/sh
# secrets.sh — no credential-shaped literal in the tracked tree, counted rather than assumed.
set -eu
total=0
for pattern in 'sk-or-v1-' '-----BEGIN' 'PRIVATE KEY' 'MNEMONIC' 'password = "' ; do
  hits=$(git -C .. grep -lIE -- "$pattern" -- . | tr '\n' ' ' || true)
  if [ -n "$hits" ]; then
    echo "pattern [$pattern] appears in: $hits"
    total=$((total + 1))
  else
    echo "pattern [$pattern]: no tracked file"
  fi
done
echo "tracked files matching any credential shape: $total"
[ "$total" -eq 0 ]
