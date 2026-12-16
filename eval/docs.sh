#!/bin/sh
# docs.sh — each round leaves a report and a handoff behind, and the newest handoff closes with
# the three required sections. These files sit outside the repository artefact, so the read is
# each file's size and the newest handoff's headings.
#
# The list is a glob, not a fixed set: a check that names yesterday's files goes on passing while
# the record it is supposed to guard stops being read. The newest handoff is the one with the
# latest date prefix; among several from the same day it is the one written last, because the
# YYYY-MM-DD-topic convention orders by day and the topic does not. Name order alone silently
# chose the alphabetically last topic of the newest day, which is not the newest handoff.
set -eu
status=0

# This criterion grades the lab's process, not the product: the reports and handoffs it reads are
# deliberately outside the repository. A checkout that does not have them beside it cannot observe
# the thing being graded, so it is blocked rather than failed — the code is not what is missing.
if ! ls ../../reports/*.md >/dev/null 2>&1 || ! ls ../../handoffs/*.md >/dev/null 2>&1; then
  echo "blocked: this checkout has no lab record beside it"
  echo "  looked for: ../../reports/*.md and ../../handoffs/*.md"
  echo "  a clone of the repository alone cannot read this criterion; it does not fail it"
  exit 3
fi

for file in ../../reports/*.md ../../handoffs/*.md; do
  if [ -s "$file" ]; then
    echo "ok: $(basename "$file") $(wc -c < "$file" | tr -d ' ') bytes"
  else
    echo "missing or empty: $file"
    status=1
  fi
done

newest_date=$(for file in ../../handoffs/*.md; do basename "$file" | cut -c1-10; done | sort -u | tail -1)
newest=$(ls -t ../../handoffs/"$newest_date"-*.md | head -1)
echo "newest handoff: $(basename "$newest")"

for section in "## State" "## Next action" "## Open owner decisions"; do
  if grep -qxF "$section" "$newest"; then
    echo "ok: $(basename "$newest") carries [$section]"
  else
    echo "$(basename "$newest") is missing [$section]"
    status=1
  fi
done
exit $status
