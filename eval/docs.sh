#!/bin/sh
# docs.sh — each round leaves a report and a handoff behind, and the handoff closes with the
# three required sections. These files sit outside the repository artefact, so the read is the
# file's size and those section headings.
set -eu
status=0

for file in ../../reports/2026-12-14-realm-model-test.md \
            ../../reports/2026-12-14-source-evidence-test.md \
            ../../reports/2026-12-15-authorization-battery.md \
            ../../reports/2026-12-15-reproducible-and-composition.md \
            ../../reports/2026-12-15-adapters-and-scheduling.md \
            ../../reports/2026-12-15-citations-and-multisource.md \
            ../../handoffs/2026-12-14-local-ai-feasibility.md \
            ../../handoffs/2026-12-15-authorization.md \
            ../../handoffs/2026-12-15-toolchain-and-composition.md \
            ../../handoffs/2026-12-15-adapters-and-scheduling.md \
            ../../handoffs/2026-12-15-citations.md; do
  if [ -s "$file" ]; then
    echo "ok: $file $(wc -c < "$file" | tr -d ' ') bytes"
  else
    echo "missing or empty: $file"
    status=1
  fi
done

for section in "## State" "## Next action" "## Open owner decisions"; do
  if grep -qxF "$section" ../../handoffs/2026-12-15-citations.md; then
    echo "ok: newest handoff carries [$section]"
  else
    echo "newest handoff is missing [$section]"
    status=1
  fi
done
exit $status
