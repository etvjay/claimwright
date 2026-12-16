#!/bin/sh
# secrets.sh — no credential-shaped literal in the tracked tree, counted rather than assumed.
#
# The pattern matches where a real key lives, not where the shape is discussed:
#
#   -----BEGIN[A-Z ]*PRIVATE KEY-----($|[A-Za-z0-9+/]{20,})
#
# A PEM header occupies its own line, or is followed by key bytes on the same line. A file
# that mentions the header inside quotes — a detector, a test fixture, this scanner — is not
# a key, and the first version of this check flagged exactly that: `realm/envelope.py` refuses
# private key material, so it necessarily names the shape, and the scan failed the repository
# for containing its own detector. Requiring the header to stand alone or carry a body keeps
# every real key caught (`test_toolkit.py::test_the_credential_scan_still_catches_a_planted_key`
# plants one and expects a non-zero scan) while no longer matching a quoted mention.
#
# REALM_SECRETS_REPO points the scan at another tree, which is how that test plants a key
# without writing one into this repository.
set -eu
REPO=${REALM_SECRETS_REPO:-$(cd "$(dirname "$0")/.." && pwd)}
total=0
for pattern in 'sk-or-v1-[0-9a-f]{64}' '-----BEGIN[A-Z ]*PRIVATE KEY-----($|[A-Za-z0-9+/]{20,})'; do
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
