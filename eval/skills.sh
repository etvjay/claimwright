#!/bin/sh
# skills.sh — run every skill's examples and hold the skill's own quotes to what the run printed.
#
# A working example must exit 0, a failing example must exit 1, and neither may be silent. The
# quoted blocks in SKILL.md are then checked line by line against the output of that skill's
# examples, so a skill cannot describe a read it did not get. Elision lines ("…") are skipped.
set -eu
REPO=$(cd "$(dirname "$0")/.." && pwd)
# Every skill's examples assume the CLI is on PATH, which is what the skills tell a reader to do.
PATH="$REPO/bin:$PATH"
export PATH
total=0
failed=0

for dir in "$REPO"/skills/*/; do
  name=$(basename "$dir")
  skill="$dir/SKILL.md"
  [ -f "$skill" ] || continue
  scripts=$(ls "$dir"/examples/*.sh 2>/dev/null || true)
  [ -n "$scripts" ] || { echo "$name: no example scripts"; continue; }

  combined=$(mktemp)
  ok=1
  for script in $scripts; do
    label="$name/$(basename "$script")"
    expect=$(sed -n 's/^# expect: *\([0-9]\).*/\1/p' "$script" | head -1)
    [ -n "$expect" ] || { echo "$label: no '# expect: N' line, so its verdict is unknown"; ok=0; continue; }
    set +e
    out=$(sh "$script" 2>&1)
    code=$?
    set -e
    printf '%s\n' "$out" >> "$combined"
    if [ "$code" -ne "$expect" ]; then
      echo "$label: exit $code, expected $expect"
      printf '%s\n' "$out" | tail -6
      ok=0
      continue
    fi
    if [ -z "$(printf '%s' "$out" | tr -d '[:space:]')" ]; then
      echo "$label: printed nothing, so a pass has no evidence"
      ok=0
      continue
    fi
    echo "$label: exit $code as expected"
  done

  # Every quoted line in the skill must be a line the run printed.
  missing=$(python3 - "$skill" "$combined" <<'PY'
import re, sys, pathlib
skill = pathlib.Path(sys.argv[1]).read_text()
seen = pathlib.Path(sys.argv[2]).read_text()
blocks = re.findall(r"```text\n(.*?)```", skill, re.S)
absent = []
for block in blocks:
    for line in block.splitlines():
        line = line.rstrip()
        if not line.strip() or "…" in line:
            continue
        if line not in seen:
            absent.append(line)
print("\n".join(absent))
PY
)
  if [ -n "$missing" ]; then
    echo "$name: quoted lines the examples did not print:"
    printf '%s\n' "$missing" | sed 's/^/    /'
    ok=0
  fi
  rm -f "$combined"
  total=$((total + 1))
  if [ "$ok" -eq 1 ]; then
    echo "$name: examples and quotes agree"
  else
    failed=$((failed + 1))
  fi
done

echo "SKILLS $((total - failed))/$total"
[ "$failed" -eq 0 ]
