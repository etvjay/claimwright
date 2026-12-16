#!/bin/sh
# toolkit.sh <starter|doctor|capsule|patterns|eval|envelope|pod|project> — run the Phase 2 developer toolkit the way a newcomer
# would: a scratch directory, the shipped `bin/realm`, nothing of the tool's own state reused.
# Each mode prints the lines it read, so a pass carries its evidence instead of saying "works".
set -eu
REPO=$(cd "$(dirname "$0")/.." && pwd)
REALM=$REPO/bin/realm
scratch=$(mktemp -d "${TMPDIR:-/tmp}/realm-toolkit-XXXXXX")
trap 'rm -rf "$scratch"' EXIT
[ -x "$REALM" ] || { echo "missing CLI: $REALM"; exit 1; }
which=${1:?usage: toolkit.sh starter|doctor|capsule|patterns|eval|envelope|pod|project}

# starter and doctor need the toolchain the toolkit provisions. On a host without it the honest
# verdict is `blocked`, not `fail`: the product is not what is missing. The runner maps exit 3 to
# blocked, which is the same rule the health gate uses.
case "$which" in
starter|doctor|patterns)
  home=${REALM_HOME:-$HOME/.realm}
  if [ ! -d "$home/toolchain" ]; then
    echo "no toolchain at $home/toolchain; run: bin/realm doctor --provision"
    exit 3
  fi
  ;;
esac

case "$which" in
starter)
  cd "$scratch"
  # Two projects, and the second is named with a hyphen on purpose: that is the name that
  # caught the `project-b` -> `project_b` package bug the first clean directory could not.
  for name in agreement service-agreement; do
    if ! "$REALM" init "$name" > "init-$name.txt" 2>&1; then
      echo "realm init $name failed:"
      tail -8 "init-$name.txt"
      exit 1
    fi
    if ! out=$(cd "$name" && "$REALM" test 2>&1); then
      echo "realm test failed in $name:"
      echo "$out" | tail -15
      exit 1
    fi
    echo "$out" | grep -E '^(GATE|GATES) '
    if ! echo "$out" | grep -qxF "GATES 4/4"; then
      echo "project $name did not reach GATES 4/4"
      exit 1
    fi
  done
  echo "two scaffolded projects, the second named service-agreement, each reached GATES 4/4"
  ;;
doctor)
  cd "$scratch"
  "$REALM" init agreement > init.txt 2>&1 || { echo "scaffold failed:"; tail -5 init.txt; exit 1; }
  cd agreement
  if ! out=$("$REALM" doctor 2>&1); then
    echo "doctor failed inside a scaffolded project:"
    echo "$out" | tail -12
    exit 1
  fi
  echo "$out" | grep -E '^(ok|FAIL) +(toolchain|gno version|port free)'
  # An empty home must read as a missing toolchain (3), not as a missing project (1): the two
  # states need different fixes, so the doctor has to tell them apart.
  set +e
  out=$(REALM_HOME="$scratch/empty-home" "$REALM" doctor 2>&1)
  code=$?
  set -e
  echo "$out" | grep -E '^FAIL +toolchain' || true
  if [ "$code" -ne 3 ]; then
    echo "doctor with an empty home exited $code, expected 3"
    echo "$out" | tail -12
    exit 1
  fi
  echo "doctor: exit 0 with the toolchain, exit 3 without it"
  ;;
patterns)
  # Every pattern in the catalogue is scaffolded and must pass the starter's own four gates. A
  # pattern that cannot pass its own tests is not a pattern, it is a directory of files.
  cd "$scratch"
  keys=$("$REALM" patterns | sed -n 's/^  \([a-z][a-z-]*\)  *[A-Z].*/\1/p' | tr '\n' ' ')
  [ -n "$keys" ] || { echo "the catalogue listed no patterns"; exit 1; }
  echo "catalogue: $keys"
  total=0
  passed=0
  for key in $keys; do
    total=$((total + 1))
    project="p-$key"
    "$REALM" init "$project" --pattern "$key" > "init-$key.txt" 2>&1 || {
      echo "init $key failed:"; tail -6 "init-$key.txt"; continue
    }
    out=$(cd "$project" && "$REALM" test 2>&1) || true
    verdict=$(echo "$out" | grep -x "GATES 4/4" || true)
    if [ -n "$verdict" ]; then
      passed=$((passed + 1))
      echo "$key: GATES 4/4"
    else
      echo "$key: did not pass"
      echo "$out" | tail -8
    fi
  done
  echo "PATTERNS $passed/$total"
  [ "$passed" -eq "$total" ]
  ;;
eval)
  # The rubric runner, met the way a builder meets it: a project that has done the work, an
  # empty directory that has not, a strict run, and a malformed rubric. The scaffold's checks
  # call `realm`, so a builder's PATH is what this reproduces.
  cd "$scratch"
  "$REALM" init graded > init.txt 2>&1 || { echo "scaffold failed:"; tail -5 init.txt; exit 1; }
  PATH="$REPO/bin:$PATH"; export PATH
  cd graded
  "$REALM" eval init > init-eval.txt 2>&1 || { echo "eval init failed:"; tail -5 init-eval.txt; exit 1; }
  out=$("$REALM" eval --strict 2>&1) && strict_code=0 || strict_code=$?
  [ "$strict_code" -eq 1 ] || { echo "strict exited $strict_code, expected 1"; echo "$out" | tail -10; exit 1; }
  echo "$out" | grep -q '^85\.00/100 at source ' || {
    echo "the scaffolded project did not read 85.00:"; echo "$out" | tail -10; exit 1; }
  echo "$out" | grep -q '1 needs-human' || { echo "the needs-human criterion vanished"; exit 1; }
  ls eval/records/*.json >/dev/null 2>&1 || { echo "no record was written"; exit 1; }

  cd "$scratch"; mkdir -p empty; cd empty
  "$REALM" eval init > /dev/null 2>&1
  out=$("$REALM" eval 2>&1) && empty_code=0 || empty_code=$?
  [ "$empty_code" -eq 1 ] || { echo "an empty project exited $empty_code, expected 1"; exit 1; }
  echo "$out" | grep -q '^0\.00/100 at source ' || {
    echo "an empty project did not read 0.00:"; echo "$out" | tail -10; exit 1; }
  echo "$out" | grep -q '0 pass, ' || { echo "an empty project counted a pass"; exit 1; }

  printf '{"groups": [], "criteria": []}' > eval/criteria.json
  "$REALM" eval > /dev/null 2>&1 && bad_code=0 || bad_code=$?
  [ "$bad_code" -eq 2 ] || { echo "a malformed rubric exited $bad_code, expected 2"; exit 1; }
  echo "EVAL 4/4"
  ;;
project)
  # Every outcome the selector defines, each with the input digest, and the same bytes answered
  # the same way from two different working directories.
  cd "$scratch"
  printf '{"observations":[{"value":null,"unit":"c"},{"value":7}],"source":"usgs"}' > doc.json
  cases=0
  expect() {
    want_code=$1; want_outcome=$2; path=$3; file=$4
    out=$("$REALM" project "$file" --path "$path" 2>&1) && code=0 || code=$?
    [ "$code" -eq "$want_code" ] || { echo "$want_outcome: exit $code, expected $want_code"; echo "$out" | head -4; return 1; }
    echo "$out" | grep -qx "outcome  $want_outcome" || { echo "expected $want_outcome, read:"; echo "$out" | head -3; return 1; }
    echo "$out" | grep -q '^input    sha256:' || { echo "$want_outcome: no input digest"; return 1; }
    echo "  $want_outcome exit $code with its digest"
    cases=$((cases + 1))
  }
  expect 0 found   '$.observations[1].value' doc.json
  expect 1 missing '$.observations[0].humidity' doc.json
  expect 1 null    '$.observations[0].value' doc.json
  expect 2 invalid_path '$.observations[*]' doc.json
  printf '{not json' > broken.json
  expect 2 invalid_json '$' broken.json
  python3 -c "print('{\"a\":\"' + 'x' * 70000 + '\"}')" > big.json
  expect 2 oversized '$' big.json

  mkdir -p one two
  ( cd one && cp ../doc.json . && "$REALM" project doc.json --path '$.source' > answer.txt )
  ( cd two && cp ../doc.json . && "$REALM" project doc.json --path '$.source' > answer.txt )
  cmp -s one/answer.txt two/answer.txt || { echo "the same bytes gave different answers"; exit 1; }
  echo "  determinism: the same bytes gave the same answer from two directories"

  echo "PROJECTION $cases/6"
  ;;
envelope)
  # One invocation, built twice, checked against the capsule that would run it, then refused
  # twice: an action the capsule does not permit, and a deadline that has already passed.
  cd "$scratch"
  cap="$REPO/realm/templates/agreement/capsule.json"
  input="$REPO/realm/templates/agreement/fixtures/accept.json"
  "$REALM" envelope new --capsule "$cap" --input "$input" --job 7 \
    --realm gno.land/r/me/app --requester g1requester --grant grant-abc \
    --deadline 2099-01-01T00:00:00Z --out env-a.json > /dev/null
  "$REALM" envelope new --capsule "$cap" --input "$input" --job 7 \
    --realm gno.land/r/me/app --requester g1requester --grant grant-abc \
    --deadline 2099-01-01T00:00:00Z --out env-b.json > /dev/null
  cmp -s env-a.json env-b.json || { echo "the same invocation produced different bytes"; exit 1; }
  "$REALM" envelope validate env-a.json --capsule "$cap" | grep -q '^ok ' || {
    echo "a valid envelope did not validate"; exit 1; }
  echo "the same invocation is the same bytes, and it validates against its capsule"

  "$REALM" envelope new --capsule "$cap" --input "$input" --job 7 \
    --realm gno.land/r/me/app --requester g1requester --grant grant-abc \
    --action Withdraw --out bad.json > bad.txt 2>&1 && bad=0 || bad=$?
  [ "$bad" -eq 2 ] || { echo "an unpermitted action exited $bad, expected 2"; exit 1; }
  grep -q 'not permitted by the capsule' bad.txt || { echo "the refusal did not name the action"; exit 1; }
  echo "an action the capsule does not permit is refused by name"

  "$REALM" envelope new --capsule "$cap" --input "$input" --job 7 \
    --realm gno.land/r/me/app --requester g1requester --grant grant-abc \
    --deadline 2020-01-01T00:00:00Z --out old.json > /dev/null
  printf 'print("never runs")\n' > never.py
  "$REALM" pod run --envelope old.json --capsule "$cap" --worker never.py --out refused > ref.txt 2>&1 \
    && refused=0 || refused=$?
  [ "$refused" -eq 2 ] || { echo "an expired envelope exited $refused, expected 2"; exit 1; }
  [ ! -d refused ] || { echo "a refused run created its output directory"; exit 1; }
  grep -q 'deadline' ref.txt || { echo "the refusal did not name the deadline"; exit 1; }
  echo "an expired invocation is refused before any process starts"

  ENVELOPE=4
  echo "ENVELOPE $ENVELOPE/4"
  ;;
pod)
  # Four workers, four verdicts, and a result that always names the invocation it answered.
  cd "$scratch"
  cap="$REPO/realm/templates/agreement/capsule.json"
  input="$REPO/realm/templates/agreement/fixtures/accept.json"
  printf 'import json,sys\nenv=json.load(sys.stdin)\nprint(json.dumps({"job": env["job"]}))\n' > pass.py
  printf 'import sys\nprint("verdict: pass")\nsys.exit(1)\n' > fail.py
  printf 'import time\ntime.sleep(30)\n' > slow.py
  printf 'import sys\nsys.stdout.write("x" * 5000)\n' > loud.py

  "$REALM" envelope new --capsule "$cap" --input "$input" --job 7 \
    --realm gno.land/r/me/app --requester g1requester --grant grant-abc \
    --deadline 2099-01-01T00:00:00Z --budget-bytes 1024 --out env.json > /dev/null
  "$REALM" envelope new --capsule "$cap" --input "$input" --job 7 \
    --realm gno.land/r/me/app --requester g1requester --grant grant-abc \
    --deadline 2099-01-01T00:00:00Z --budget-seconds 0.5 --out brief.json > /dev/null

  "$REALM" pod run --envelope env.json --capsule "$cap" --worker pass.py --out run-pass \
    | grep -q '^verdict   pass' || { echo "the passing worker did not read pass"; exit 1; }
  python3 -c "import json; d=json.load(open('run-pass/pod-result.json')); assert d['verdict']=='pass' and d['exit']==0 and d['envelope_digest'].startswith('sha256:'); print('pass:', d['verdict'])"
  echo "a worker that exits 0 reads pass with the envelope digest recorded"

  "$REALM" pod run --envelope env.json --capsule "$cap" --worker fail.py --out run-fail > /dev/null 2>&1 \
    && failcode=0 || failcode=$?
  [ "$failcode" -eq 1 ] || { echo "a failing worker exited $failcode, expected 1"; exit 1; }
  python3 -c "import json; d=json.load(open('run-fail/pod-result.json')); assert d['verdict']=='fail', d; print('fail:', d['verdict'], 'despite the worker claiming', 'verdict: pass')"
  echo "a worker that says it passed and exits 1 reads fail"

  "$REALM" pod run --envelope brief.json --capsule "$cap" --worker slow.py --out run-blocked > /dev/null 2>&1 \
    && blockcode=0 || blockcode=$?
  [ "$blockcode" -eq 3 ] || { echo "a timed-out worker exited $blockcode, expected 3"; exit 1; }
  python3 -c "import json; d=json.load(open('run-blocked/pod-result.json')); assert d['verdict']=='blocked'; print('blocked:', d['reason'])"
  echo "a worker past its wall-clock limit reads blocked, not failed"

  "$REALM" pod run --envelope env.json --capsule "$cap" --worker loud.py --out run-loud > /dev/null 2>&1
  python3 -c "import json; d=json.load(open('run-loud/pod-result.json')); assert d['output']['truncated'] and d['output']['kept']==1024, d['output']; print('truncated:', d['output'])"
  echo "output past the cap is truncated and the record says so"

  POD=4
  echo "POD $POD/4"
  ;;
capsule)
  manifest=$REPO/realm/templates/agreement/capsule.json
  if ! out=$("$REALM" capsule validate "$manifest"); then
    echo "the shipped starter capsule was refused:"
    echo "$out" | head -20
    exit 1
  fi
  echo "$out" | grep -E '"(ok|note)"'
  # A manifest that asks for transaction authority must be refused, with the reason named.
  tampered=$scratch/tampered.json
  python3 - "$manifest" "$tampered" <<'PY'
import json, sys
source, target = sys.argv[1], sys.argv[2]
manifest = json.load(open(source))
manifest["capabilities"]["chain"]["transaction_authority"] = True
json.dump(manifest, open(target, "w"), indent=2)
PY
  set +e
  out=$("$REALM" capsule validate "$tampered" 2>&1)
  code=$?
  set -e
  echo "$out" | head -8
  if [ "$code" -eq 0 ]; then
    echo "a manifest asking for transaction authority was accepted"
    exit 1
  fi
  echo "capsule validate: the starter accepted, transaction authority refused"
  ;;
*) echo "unknown mode: $which"; exit 2 ;;
esac
