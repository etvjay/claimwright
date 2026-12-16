#!/bin/sh
# docs.sh — each round leaves a report and a handoff behind, and the newest handoff closes with
# the three required sections. These files sit outside the repository artefact, so the read is
# each file's size and the newest handoff's headings.
#
# The list is a glob, not a fixed set: a check that names yesterday's files goes on passing while
# the record it is supposed to guard stops being read. The newest handoff is chosen by name order,
# which is the YYYY-MM-DD-topic convention's own ordering.
set -eu
status=0

for file in ../../reports/*.md ../../handoffs/*.md; do
  if [ -s "$file" ]; then
    echo "ok: $(basename "$file") $(wc -c < "$file" | tr -d ' ') bytes"
  else
    echo "missing or empty: $file"
    status=1
  fi
done

newest=$(ls ../../handoffs/*.md | sort | tail -1)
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
