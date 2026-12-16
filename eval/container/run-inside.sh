#!/bin/sh
# Runs inside the clean container. /src is the repository mounted read-only and
# /out is unused except as a landing point. A clone is made *inside* the
# container, so the host's .tools, ~/.realm, keybase, and pycache never take part.
set -u
PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
export PATH
WORK=/work
HOME=$WORK/home
RUN="env -i PATH=$PATH HOME=$HOME TMPDIR=$WORK/tmp LANG=C.UTF-8"

mkdir -p "$HOME" "$WORK/tmp"
section() { printf '\n== %s\n' "$1"; }

doctor_before=9
provision=9
doctor_agreement=9
doctor_second=9

section environment
printf 'container: %s\n' "$(test -f /.dockerenv && echo yes || echo no)"
printf 'kernel: %s\n' "$(uname -srm)"
printf 'python: %s\n' "$(python3 --version 2>&1)"
printf 'git: %s\n' "$(git --version)"
printf 'user: %s uid=%s\n' "$(id -un)" "$(id -u)"

section clone
if ! git clone -q /src "$WORK/clone"; then
  echo "CLONE FAILED"
  exit 1
fi
cd "$WORK/clone" || exit 1
printf 'head: %s\n' "$(git rev-parse HEAD)"
printf 'tracked changes in clone: %s\n' "$(git status --porcelain | wc -l | tr -d ' ')"
if [ -d .tools ]; then
  printf 'toolchain in clone: present\n'
else
  printf 'toolchain in clone: absent\n'
fi
if [ -d "$HOME/.realm" ]; then
  printf 'realm home before provision: present\n'
else
  printf 'realm home before provision: absent\n'
fi

section doctor-before
$RUN bin/realm doctor > "$WORK/doctor-before.txt" 2>&1
doctor_before=$?
printf 'doctor-before exit: %s\n' "$doctor_before"
cat "$WORK/doctor-before.txt"

section provision
$RUN bin/realm doctor --provision > "$WORK/provision.txt" 2>&1
provision=$?
printf 'provision exit: %s\n' "$provision"
grep -E '^(fetch|replace|ok +[a-z]|toolchain ready)' "$WORK/provision.txt" || true

section init
for name in agreement service-agreement; do
  $RUN bin/realm init "$WORK/$name" > "$WORK/init-$name.txt" 2>&1
  printf '%s init exit: %s\n' "$name" "$?"
done

section test
for name in agreement service-agreement; do
  cd "$WORK/$name" || exit 1
  $RUN /work/clone/bin/realm test > "$WORK/test-$name.txt" 2>&1
  printf '%s test exit: %s\n' "$name" "$?"
  grep -E '^(GATE|GATES) ' "$WORK/test-$name.txt" || true
  $RUN /work/clone/bin/realm doctor > "$WORK/doctor-$name.txt" 2>&1
  doctor_project=$?
  printf '%s doctor exit: %s\n' "$name" "$doctor_project"
  case "$name" in
    agreement) doctor_agreement=$doctor_project ;;
    service-agreement) doctor_second=$doctor_project ;;
  esac
  grep -E '^ok +(gno_linux_amd64|gno-src|gno version|project|keybase mode)' "$WORK/doctor-$name.txt" || true
done

section cases
python3 - "$WORK/agreement/.realm/build-record.json" > "$WORK/cases.txt" <<'PY'
import json, sys
with open(sys.argv[1]) as handle:
    record = json.load(handle)
print("build record: project %s, package %s, commit %r"
      % (record.get("project"), record.get("package"), record.get("git_commit")))
for step in record.get("steps", []):
    print("step %s: exit %s ok %s" % (step["name"], step["exit"], step["ok"]))
    if step["name"] == "chain":
        for case in step.get("cases") or []:
            print("case %s %s: %s" % (case["name"], "PASS" if case["ok"] else "FAIL",
                                      case["read"]))
PY
cat "$WORK/cases.txt"

section verdict
ok=yes
[ "$doctor_before" -eq 3 ] || ok=no
[ "$provision" -eq 1 ] || ok=no
[ "$doctor_agreement" -eq 0 ] || ok=no
[ "$doctor_second" -eq 0 ] || ok=no
grep -qx 'GATES 4/4' "$WORK/test-agreement.txt" || ok=no
grep -qx 'GATES 4/4' "$WORK/test-service-agreement.txt" || ok=no
grep -qE '^case acceptance PASS: ' "$WORK/cases.txt" || ok=no
grep -qE '^case rejection PASS: .*unauthorized fulfiller' "$WORK/cases.txt" || ok=no
if [ "$ok" = yes ]; then
  echo "CONTAINER GATE PASS (two projects at GATES 4/4; acceptance and rejection recorded above)"
  exit 0
fi
echo "CONTAINER GATE FAIL"
exit 1
