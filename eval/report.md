# realm-ai-lab: source-backed evidence jobs on a disposable Gno chain — evaluation report

Generated 2026-12-15T11:52:01.350Z. 

## Artefact under test

| | |
| --- | --- |
| Commit | `8fad9781eb85a52fb8d98e0468f745bae8e72f6e` |
| Artefact sha256 | `af016bf0bad05461106f1f6869914429c34177fc547f221f667a9bfd3f13d71a` |
| Recorded | 2026-12-15T11:50:46Z |
| os | `Linux vultr 7.3.0-10-generic #10-Ubuntu SMP PREEMPT_DYNAMIC Thu Oct 22 07:35:54 UTC 2026 x86_64` |
| node | `3.14.8` |
| gno | `gno version: v1.8.1` |
| chain | `realm-ai-local (disposable local node)` |

## Score

| Group | Weight | Passed weight | Group weight in group | Contribution |
| --- | --- | --- | --- | --- |
| state | 25 | 25 / 30 | 83.3% | 20.83 |
| behaviour | 20 | 20 / 20 | 100.0% | 20.00 |
| worker | 20 | 5 / 23 | 21.7% | 4.35 |
| rebuild | 20 | 6 / 16 | 37.5% | 7.50 |
| claims | 15 | 6 / 14 | 42.9% | 6.43 |
| **Total** | 100 | | | **59.11** |

Arithmetic:

```
state 25 × (25/30) = 20.83  +  behaviour 20 × (20/20) = 20.00  +  worker 20 × (5/23) = 4.35  +  rebuild 20 × (6/16) = 7.50  +  claims 15 × (6/14) = 6.43  =  59.11 / 100
```

## state

### ST1 — PASS · A request records its requester, the named fulfiller and an absolute deadline, and Render exposes them

*Observed by:* the authorization battery's request case in the collected gates output
*Threshold:* the case prints PASS and its read carries deadline_height=35
*Ran:* `./read.sh gates "# exit: 0" "CASE request-records-authorization PASS" "\"deadline_height\": \"35\""`

```
read reads/gates.txt from 8fad9781eb85a52fb8d98e0468f745bae8e72f6e (artefact af016bf0bad05461106f1f6869914429c34177fc547f221f667a9bfd3f13d71a)
# exit: 0
CASE request-records-authorization PASS: {"id": "1", "state": "pending", "requester": "g1jg8mtutu9khhfwc4nxmuhcpftf0pajdhfvsqf5", "fulfiller": "g1f0lfgdqe2xkmwaygq5lwzs9tknk8lt455uv48l", "deadline_height": "35"}
CASE request-records-authorization PASS: {"id": "1", "state": "pending", "requester": "g1jg8mtutu9khhfwc4nxmuhcpftf0pajdhfvsqf5", "fulfiller": "g1f0lfgdqe2xkmwaygq5lwzs9tknk8lt455uv48l", "deadline_height": "35"}
```

### ST2 — PASS · Only the named fulfiller may fulfill a job

*Observed by:* the battery's unauthorized-fulfiller case
*Threshold:* the requester's own key is refused with 'unauthorized fulfiller'
*Ran:* `./read.sh gates "# exit: 0" "CASE unauthorized-fulfiller-rejected PASS" "unauthorized fulfiller"`

```
read reads/gates.txt from 8fad9781eb85a52fb8d98e0468f745bae8e72f6e (artefact af016bf0bad05461106f1f6869914429c34177fc547f221f667a9bfd3f13d71a)
# exit: 0
CASE unauthorized-fulfiller-rejected PASS: requester key rejected: unauthorized fulfiller
CASE unauthorized-fulfiller-rejected PASS: requester key rejected: unauthorized fulfiller
```

### ST3 — PASS · A duplicate fulfillment is refused and leaves accepted state unchanged

*Observed by:* the battery's duplicate case
*Threshold:* the case prints PASS with 'duplicate left accepted state unchanged'
*Ran:* `./read.sh gates "# exit: 0" "CASE duplicate-rejected PASS" "duplicate left accepted state unchanged"`

```
read reads/gates.txt from 8fad9781eb85a52fb8d98e0468f745bae8e72f6e (artefact af016bf0bad05461106f1f6869914429c34177fc547f221f667a9bfd3f13d71a)
# exit: 0
CASE duplicate-rejected PASS: duplicate left accepted state unchanged
CASE duplicate-rejected PASS: duplicate left accepted state unchanged
```

### ST4 — PASS · A result after the deadline, an expired job and a canceled job all refuse fulfillment

*Observed by:* the three terminal-state cases in the battery
*Threshold:* all three print PASS with their stated rejection
*Ran:* `./read.sh gates "CASE late-result-rejected PASS" "CASE expire-then-reject PASS" "CASE cancel-then-reject PASS"`

```
read reads/gates.txt from 8fad9781eb85a52fb8d98e0468f745bae8e72f6e (artefact af016bf0bad05461106f1f6869914429c34177fc547f221f667a9bfd3f13d71a)
CASE late-result-rejected PASS: result submitted after deadline_height was rejected
CASE expire-then-reject PASS: expired request cannot be fulfilled
CASE cancel-then-reject PASS: canceled request cannot be fulfilled
```

### ST5 — PASS · A fulfillment naming an unknown request id is refused

*Observed by:* the battery's unknown-request case
*Threshold:* the case prints PASS with 'unknown request id rejected'
*Ran:* `./read.sh gates "# exit: 0" "CASE unknown-request-rejected PASS" "unknown request id rejected"`

```
read reads/gates.txt from 8fad9781eb85a52fb8d98e0468f745bae8e72f6e (artefact af016bf0bad05461106f1f6869914429c34177fc547f221f667a9bfd3f13d71a)
# exit: 0
CASE unknown-request-rejected PASS: unknown request id rejected
CASE unknown-request-rejected PASS: unknown request id rejected
```

### ST6 — PASS · A disagreement is recorded as disputed without incrementing the accepted count, and a later acceptance increments it

*Observed by:* the mismatch case and the realm-fulfilled case in the battery
*Threshold:* job 4 is disputed with accepted still 1, and a later accepted job reads accepted 2
*Ran:* `./read.sh gates "\"state\": \"disputed\"" "\"accepted\": \"1\"" "CASE worker-fulfills-realm-job PASS" "\"accepted\": \"2\""`

```
read reads/gates.txt from 8fad9781eb85a52fb8d98e0468f745bae8e72f6e (artefact af016bf0bad05461106f1f6869914429c34177fc547f221f667a9bfd3f13d71a)
CASE mismatch-disputed PASS: {"id": "4", "state": "disputed", "independent": "review", "model_decision": "no_review", "accepted": "1"}
fulfilled state: {"id": "1", "state": "fulfilled", "prompt": "Reply with exactly: realm-ai-ready", "model": "openai/gpt-4.1-nano", "result_hex": "6669787475726520726573706f6e7365", "accepted": "1"}
CASE worker-fulfills-realm-job PASS: {"id": "5", "state": "fulfilled", "accepted": "2"}
CASE worker-fulfills-realm-job PASS: {"id": "5", "state": "fulfilled", "accepted": "2"}
```

### ST7 — FAIL · A job stores every requested source with one digest each, and Render exposes them per index

*Observed by:* the two-source battery case plus the realm source
*Threshold:* source_count=2 on a fulfilled job, and the realm emits source_sha256_<n>
*Ran:* `./read.sh gates "CASE multi-source-job PASS" "\"source_count\": \"2\"" && ./code.sh evidence_gateway/evidence.gno "source_sha256_"`
*Why fail:* the check exited 1

```
read reads/gates.txt from 8fad9781eb85a52fb8d98e0468f745bae8e72f6e (artefact af016bf0bad05461106f1f6869914429c34177fc547f221f667a9bfd3f13d71a)
CASE multi-source-job PASS: {"id": "8", "state": "fulfilled", "source_count": "2", "citation_count": "2"}
CASE multi-source-job PASS: {"id": "8", "state": "fulfilled", "source_count": "2", "citation_count": "2"}
missing file: evidence_gateway/evidence.gno
```

### ST8 — PASS · A source outside the compiled allowlist is refused before a job exists

*Observed by:* the unlisted-source case in the battery
*Threshold:* the request is refused with 'source not allowed' and state is unchanged
*Ran:* `./read.sh gates "# exit: 0" "CASE source-not-allowed-rejected PASS" "an unlisted source was refused without changing state"`

```
read reads/gates.txt from 8fad9781eb85a52fb8d98e0468f745bae8e72f6e (artefact af016bf0bad05461106f1f6869914429c34177fc547f221f667a9bfd3f13d71a)
# exit: 0
CASE source-not-allowed-rejected PASS: an unlisted source was refused without changing state
CASE source-not-allowed-rejected PASS: an unlisted source was refused without changing state
```

### ST9 — PASS · Reusing an idempotency key is refused, so a restarted scheduler cannot repeat a window

*Observed by:* the replayed-window case in the battery
*Threshold:* the second tick for the same window is refused
*Ran:* `./read.sh gates "# exit: 0" "CASE scheduler-window-replay-rejected PASS" "second tick for window"`

```
read reads/gates.txt from 8fad9781eb85a52fb8d98e0468f745bae8e72f6e (artefact af016bf0bad05461106f1f6869914429c34177fc547f221f667a9bfd3f13d71a)
# exit: 0
CASE scheduler-window-replay-rejected PASS: a second tick for window 29955591 was refused
CASE scheduler-window-replay-rejected PASS: a second tick for window 29955591 was refused
```

### ST10 — PASS · A code realm can create a job as itself and the job records requester_kind=realm

*Observed by:* the realm-creates-job case in the battery
*Threshold:* the case prints PASS with requester_kind realm
*Ran:* `./read.sh gates "# exit: 0" "CASE realm-creates-job PASS" "\"requester_kind\": \"realm\""`

```
read reads/gates.txt from 8fad9781eb85a52fb8d98e0468f745bae8e72f6e (artefact af016bf0bad05461106f1f6869914429c34177fc547f221f667a9bfd3f13d71a)
# exit: 0
CASE realm-creates-job PASS: {"id": "5", "state": "pending", "requester": "g1jg8mtutu9khhfwc4nxmuhcpftf0pajdhfvsqf5", "requester_kind": "realm"} (a run realm carries the signer's address by derivation)
CASE realm-creates-job PASS: {"id": "5", "state": "pending", "requester": "g1jg8mtutu9khhfwc4nxmuhcpftf0pajdhfvsqf5", "requester_kind": "realm"} (a run realm carries the signer's address by derivation)
```

### ST11 — FAIL · The verified citation count is recorded on chain and exposed by Render

*Observed by:* the two-source case plus the realm render field list
*Threshold:* citation_count=2 on the fulfilled job and citation_count in the realm's Render
*Ran:* `./read.sh gates "# exit: 0" "CASE multi-source-job PASS" "\"citation_count\": \"2\"" && ./code.sh evidence_gateway/evidence.gno "citation_count="`
*Why fail:* the check exited 1

```
read reads/gates.txt from 8fad9781eb85a52fb8d98e0468f745bae8e72f6e (artefact af016bf0bad05461106f1f6869914429c34177fc547f221f667a9bfd3f13d71a)
# exit: 0
CASE multi-source-job PASS: {"id": "8", "state": "fulfilled", "source_count": "2", "citation_count": "2"}
CASE multi-source-job PASS: {"id": "8", "state": "fulfilled", "source_count": "2", "citation_count": "2"}
missing file: evidence_gateway/evidence.gno
```

### ST12 — PASS · The digest recorded on chain equals an independent hash of the retained snapshot and prompt

*Observed by:* the snapshot-hash case in the battery
*Threshold:* the case prints PASS having compared sha256sum output with both chain digests
*Ran:* `./read.sh gates "# exit: 0" "CASE snapshot-hash-matches-chain PASS" "independent sha256sum matches both chain digests"`

```
read reads/gates.txt from 8fad9781eb85a52fb8d98e0468f745bae8e72f6e (artefact af016bf0bad05461106f1f6869914429c34177fc547f221f667a9bfd3f13d71a)
# exit: 0
CASE snapshot-hash-matches-chain PASS: independent sha256sum matches both chain digests
CASE snapshot-hash-matches-chain PASS: independent sha256sum matches both chain digests
```

### ST13 — PASS · The run is against a named disposable chain, verified unchanged at the end

*Observed by:* the chain-identity case in the battery
*Threshold:* the case prints PASS with realm-ai-local
*Ran:* `./read.sh gates "# exit: 0" "CASE chain-identity-stable PASS" "realm-ai-local"`

```
read reads/gates.txt from 8fad9781eb85a52fb8d98e0468f745bae8e72f6e (artefact af016bf0bad05461106f1f6869914429c34177fc547f221f667a9bfd3f13d71a)
# exit: 0
CASE chain-identity-stable PASS: realm-ai-local
chain: realm-ai-local
```

## behaviour

### BE1 — PASS · The real worker subprocess fulfills a job on the second allowlisted feed

*Observed by:* the source-adapter case in the battery
*Threshold:* job state is fulfilled with source_1 on the 2.5-day feed and a citation count
*Ran:* `./read.sh gates "# exit: 0" "CASE source-adapter-m25 PASS" "2.5_day.geojson" "\"state\": \"fulfilled\""`

```
read reads/gates.txt from 8fad9781eb85a52fb8d98e0468f745bae8e72f6e (artefact af016bf0bad05461106f1f6869914429c34177fc547f221f667a9bfd3f13d71a)
# exit: 0
CASE source-adapter-m25 PASS: {"id": "6", "state": "fulfilled", "source_1": "https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/2.5_day.geojson", "citation_count": "1", "independent": "review"}
CASE source-adapter-m25 PASS: {"id": "6", "state": "fulfilled", "source_1": "https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/2.5_day.geojson", "citation_count": "1", "independent": "review"}
fulfilled state: {"id": "1", "state": "fulfilled", "prompt": "Reply with exactly: realm-ai-ready", "model": "openai/gpt-4.1-nano", "result_hex": "6669787475726520726573706f6e7365", "accepted": "1"}
```

### BE2 — PASS · A realm creates a job, the worker fulfills it, and a second realm reads the result

*Observed by:* the realm-reads-result and worker-fulfills-realm-job cases
*Threshold:* both print PASS, the second naming the read state
*Ran:* `./read.sh gates "CASE worker-fulfills-realm-job PASS" "CASE realm-reads-result PASS"`

```
read reads/gates.txt from 8fad9781eb85a52fb8d98e0468f745bae8e72f6e (artefact af016bf0bad05461106f1f6869914429c34177fc547f221f667a9bfd3f13d71a)
CASE worker-fulfills-realm-job PASS: {"id": "5", "state": "fulfilled", "accepted": "2"}
CASE realm-reads-result PASS: a second run realm read state=fulfilled and the citation count
```

### BE3 — PASS · A model answer quoting text absent from the pinned snapshot is refused before any submission

*Observed by:* the citation-quote-rejected-on-chain case
*Threshold:* the case prints PASS with 'nothing was submitted'
*Ran:* `./read.sh gates "# exit: 0" "CASE citation-quote-rejected-on-chain PASS" "nothing was submitted"`

```
read reads/gates.txt from 8fad9781eb85a52fb8d98e0468f745bae8e72f6e (artefact af016bf0bad05461106f1f6869914429c34177fc547f221f667a9bfd3f13d71a)
# exit: 0
CASE citation-quote-rejected-on-chain PASS: quote absent from the pinned snapshot; nothing was submitted
CASE citation-quote-rejected-on-chain PASS: quote absent from the pinned snapshot; nothing was submitted
```

### BE4 — PASS · The scheduler policy asks for a job in a fresh window and skips a window that already has one

*Observed by:* two scheduler invocations at a fixed instant, one with the window already present
*Threshold:* the first prints action=request, the second action=skip, for the same window id
*Ran:* `./read.sh scheduler "window=29955575 action=request" && ./read.sh scheduler-skip "window=29955575 action=skip"`

```
read reads/scheduler.txt from 8fad9781eb85a52fb8d98e0468f745bae8e72f6e (artefact af016bf0bad05461106f1f6869914429c34177fc547f221f667a9bfd3f13d71a)
window=29955575 action=request
read reads/scheduler-skip.txt from 8fad9781eb85a52fb8d98e0468f745bae8e72f6e (artefact af016bf0bad05461106f1f6869914429c34177fc547f221f667a9bfd3f13d71a)
window=29955575 action=skip
```

### BE5 — PASS · A user-call guard rejects a request relayed in by another realm's run script

*Observed by:* the relayed-call case in the battery
*Threshold:* the VM panic reads 'caller must be the transaction signer'
*Ran:* `./read.sh gates "# exit: 0" "CASE relayed-call-rejected PASS" "caller must be the transaction signer"`

```
read reads/gates.txt from 8fad9781eb85a52fb8d98e0468f745bae8e72f6e (artefact af016bf0bad05461106f1f6869914429c34177fc547f221f667a9bfd3f13d71a)
# exit: 0
CASE relayed-call-rejected PASS: observed: GAS WANTED: 20000000 GAS USED: 1941491 HEIGHT: 37 EVENTS: [] INFO: vm.version=v1.8.1 TX HASH: 9TmDDVl0BueEUHVHO/IDnmzD1tzm9oZ22HSIqA279RM= Enter password. --= Error =-- Data: caller must be the transaction signer Msg Traces: 0 /__w/gno/gno/tm2/pkg/errors/errors.go:103 - deliver transaction failed: log:msg:0,success:false,log:--= Error =-- Data: errors.FmtError{format:"caller must be the transaction signer", args:[]interface {}(nil)} Msg Traces: 0 /__w/gno/gno/tm2/pkg/errors/errors.go:103 - VM panic: caller must be the transaction signer Stacktrace: panic: caller must be the transaction signer 
CASE relayed-call-rejected PASS: observed: GAS WANTED: 20000000 GAS USED: 1941491 HEIGHT: 37 EVENTS: [] INFO: vm.version=v1.8.1 TX HASH: 9TmDDVl0BueEUHVHO/IDnmzD1tzm9oZ22HSIqA279RM= Enter password. --= Error =-- Data: caller must be the transaction signer Msg Traces: 0 /__w/gno/gno/tm2/pkg/errors/errors.go:103 - deliver transaction failed: log:msg:0,success:false,log:--= Error =-- Data: errors.FmtError{format:"caller must be the transaction signer", args:[]interface {}(nil)} Msg Traces: 0 /__w/gno/gno/tm2/pkg/errors/errors.go:103 - VM panic: caller must be the transaction signer Stacktrace: panic: caller must be the transaction signer
```

### BE6 — PASS · A non-crossing call into a crossing function cannot reach the realm

*Observed by:* the non-crossing-relay case in the battery
*Threshold:* the VM refuses it and no extra request exists
*Ran:* `./read.sh gates "# exit: 0" "CASE non-crossing-relay-rejected-by-vm PASS" "no fifth request was created"`

```
read reads/gates.txt from 8fad9781eb85a52fb8d98e0468f745bae8e72f6e (artefact af016bf0bad05461106f1f6869914429c34177fc547f221f667a9bfd3f13d71a)
# exit: 0
CASE non-crossing-relay-rejected-by-vm PASS: VM rejected the call; no fifth request was created
CASE non-crossing-relay-rejected-by-vm PASS: VM rejected the call; no fifth request was created
```

### BE7 — PASS · The in-VM fixed-point classifier produces the golden vectors from the Gno test entry point

*Observed by:* the offline-fixture gate output in the collected gates read
*Threshold:* all four vectors and the out-of-range rejection appear
*Ran:* `./read.sh gates "zero score=-262144" "positive score=786432" "threshold score=0 class=true" "--- PASS: TestRejectOutOfRange"`

```
read reads/gates.txt from 8fad9781eb85a52fb8d98e0468f745bae8e72f6e (artefact af016bf0bad05461106f1f6869914429c34177fc547f221f667a9bfd3f13d71a)
zero score=-262144 class=false
positive score=786432 class=true
threshold score=0 class=true
--- PASS: TestRejectOutOfRange (0.00s)
```

### BE8 — PASS · One documented command runs every offline check and all of them pass

*Observed by:* the GATES summary in the collected gates read
*Threshold:* GATES 6/6 with each gate named PASS
*Ran:* `./read.sh gates "GATE python-unit PASS" "GATE realm-test PASS" "GATE realm-lint PASS" "GATE offline-fixture PASS" "GATE live-chain-fixture PASS" "GATE evidence-battery PASS" "GATES 6/6"`

```
read reads/gates.txt from 8fad9781eb85a52fb8d98e0468f745bae8e72f6e (artefact af016bf0bad05461106f1f6869914429c34177fc547f221f667a9bfd3f13d71a)
GATE python-unit PASS
GATE realm-test PASS
GATE realm-lint PASS
GATE offline-fixture PASS
GATE live-chain-fixture PASS
GATE evidence-battery PASS
GATES 6/6
```

## worker

### WK1 — PASS · The threshold logic handles both sides, equality and an empty feed

*Observed by:* the unit suite run and the test named test_both_sides_equality_and_empty
*Threshold:* the suite exits 0 (so nothing failed) and the named test appears in the run
*Ran:* `./read.sh unit "# exit: 0" "test_both_sides_equality_and_empty"`

```
read reads/unit.txt from 8fad9781eb85a52fb8d98e0468f745bae8e72f6e (artefact af016bf0bad05461106f1f6869914429c34177fc547f221f667a9bfd3f13d71a)
# exit: 0
test_both_sides_equality_and_empty (test_evidence_worker.EvidenceTests.test_both_sides_equality_and_empty) ... ok
```

### WK2 — FAIL · Malformed JSON, a null magnitude, a count mismatch and a foreign URL are all rejected

*Observed by:* the unit suite run and the test named test_malformed_missing_and_count_mismatch
*Threshold:* the suite exits 0 (so nothing failed) and the named test appears in the run
*Ran:* `./read.sh unit "# exit: 0" "test_malformed_missing_and_count_mismatch" && ./code.sh test_evidence_worker.py "b\"not json\"" "\"count\": 2" "https://example.com"`
*Why fail:* the check exited 1

```
read reads/unit.txt from 8fad9781eb85a52fb8d98e0468f745bae8e72f6e (artefact af016bf0bad05461106f1f6869914429c34177fc547f221f667a9bfd3f13d71a)
# exit: 0
test_malformed_missing_and_count_mismatch (test_evidence_worker.EvidenceTests.test_malformed_missing_and_count_mismatch) ... ok
missing file: test_evidence_worker.py
```

### WK3 — FAIL · A stale snapshot, a future generation time and an event outside the day are rejected

*Observed by:* the unit suite run and the test named test_stale_future_and_outside_window
*Threshold:* the suite exits 0 (so nothing failed) and the named test appears in the run
*Ran:* `./read.sh unit "# exit: 0" "test_stale_future_and_outside_window" && ./code.sh test_evidence_worker.py "MAX_AGE_MS" "+ 60001" "86_400_001"`
*Why fail:* the check exited 1

```
read reads/unit.txt from 8fad9781eb85a52fb8d98e0468f745bae8e72f6e (artefact af016bf0bad05461106f1f6869914429c34177fc547f221f667a9bfd3f13d71a)
# exit: 0
test_stale_future_and_outside_window (test_evidence_worker.EvidenceTests.test_stale_future_and_outside_window) ... ok
missing file: test_evidence_worker.py
```

### WK4 — FAIL · The worker refuses a foreign host, four sources and a duplicate, and accepts two

*Observed by:* the unit suite run and the test named test_source_allowlist
*Threshold:* the suite exits 0 (so nothing failed) and the named test appears in the run
*Ran:* `./read.sh unit "# exit: 0" "test_source_allowlist" && ./code.sh test_evidence_worker.py "example.com/feed.json" "worker.SOURCE] * 4" "parse_sources(worker.SOURCE + \",\" + worker.SOURCE_M25)"`
*Why fail:* the check exited 1

```
read reads/unit.txt from 8fad9781eb85a52fb8d98e0468f745bae8e72f6e (artefact af016bf0bad05461106f1f6869914429c34177fc547f221f667a9bfd3f13d71a)
# exit: 0
test_source_allowlist (test_evidence_worker.EvidenceTests.test_source_allowlist) ... ok
missing file: test_evidence_worker.py
```

### WK5 — FAIL · A digest list or prompt digest that does not match the job makes the worker stop before inference or submission

*Observed by:* the unit suite run and the test named test_prompt_and_snapshot_bindings
*Threshold:* the suite exits 0 (so nothing failed) and the named test appears in the run
*Ran:* `./read.sh unit "# exit: 0" "test_prompt_and_snapshot_bindings" && ./code.sh evidence_worker.py "prompt digest does not match"`
*Why fail:* the check exited 1

```
read reads/unit.txt from 8fad9781eb85a52fb8d98e0468f745bae8e72f6e (artefact af016bf0bad05461106f1f6869914429c34177fc547f221f667a9bfd3f13d71a)
# exit: 0
test_prompt_and_snapshot_bindings (test_evidence_worker.EvidenceTests.test_prompt_and_snapshot_bindings) ... ok
missing file: evidence_worker.py
```

### WK6 — FAIL · Timeout, provider error, refusal, invalid JSON, no citation, unknown id, absent quote, duplicate id and a short quote all end without a submission

*Observed by:* the unit suite run and the test named test_failures_never_submit
*Threshold:* the suite exits 0 (so nothing failed) and the named test appears in the run
*Ran:* `./read.sh unit "# exit: 0" "test_failures_never_submit" && ./code.sh test_evidence_worker.py "\"outcome\": \"timeout\"" "provider_error" "\"outcome\": \"refusal\"" "invalid JSON" "citations=[]" "\"S9\"" "mag 9.9" "\"abc\"" "assertEqual(calls, [])"`
*Why fail:* the check exited 1

```
read reads/unit.txt from 8fad9781eb85a52fb8d98e0468f745bae8e72f6e (artefact af016bf0bad05461106f1f6869914429c34177fc547f221f667a9bfd3f13d71a)
# exit: 0
test_failures_never_submit (test_evidence_worker.EvidenceTests.test_failures_never_submit) ... ok
missing file: test_evidence_worker.py
```

### WK7 — PASS · A disagreement is submitted as the observed disagreement, not rewritten to agree

*Observed by:* the unit suite run and the test named test_mismatch_is_recorded_not_rewritten
*Threshold:* the suite exits 0 (so nothing failed) and the named test appears in the run
*Ran:* `./read.sh unit "# exit: 0" "test_mismatch_is_recorded_not_rewritten"`

```
read reads/unit.txt from 8fad9781eb85a52fb8d98e0468f745bae8e72f6e (artefact af016bf0bad05461106f1f6869914429c34177fc547f221f667a9bfd3f13d71a)
# exit: 0
test_mismatch_is_recorded_not_rewritten (test_evidence_worker.EvidenceTests.test_mismatch_is_recorded_not_rewritten) ... ok
```

### WK8 — FAIL · Two sources combine into one decision with one citation per source

*Observed by:* the unit suite run and the test named test_multi_source_decision_and_citations
*Threshold:* the suite exits 0 (so nothing failed) and the named test appears in the run
*Ran:* `./read.sh unit "# exit: 0" "test_multi_source_decision_and_citations" && ./code.sh test_evidence_worker.py "[\"S1\", \"S2\"]"`
*Why fail:* the check exited 1

```
read reads/unit.txt from 8fad9781eb85a52fb8d98e0468f745bae8e72f6e (artefact af016bf0bad05461106f1f6869914429c34177fc547f221f667a9bfd3f13d71a)
# exit: 0
test_multi_source_decision_and_citations (test_evidence_worker.EvidenceTests.test_multi_source_decision_and_citations) ... ok
missing file: test_evidence_worker.py
```

### WK9 — FAIL · Citation ids are drawn from the evidence set and quotes are bounded at 5 to 200 characters

*Observed by:* the worker source
*Threshold:* the id is built from the item index and the length bound is literal
*Ran:* `./code.sh evidence_worker.py '"S" + str(index)' "5 <= len(quote) <= 200"`
*Why fail:* the check exited 1

```
missing file: evidence_worker.py
```

### WK10 — FAIL · Both sides cap the answer size: the worker before submitting and the realm before storing

*Observed by:* the worker constant and the realm guard
*Threshold:* the worker caps at 2000 bytes and the realm rejects more than 4096 hex characters
*Ran:* `./code.sh evidence_worker.py "MAX_ANSWER_BYTES = 2000" && ./code.sh evidence_gateway/evidence.gno "len(answer) > 4096"`
*Why fail:* the check exited 1

```
missing file: evidence_worker.py
```

## rebuild

### RB1 — FAIL · The pinned toolchain is verified by checksum before use, at a named release and source commit

*Observed by:* setup.py --check output and the verification code
*Threshold:* every binary reports ok, the version is v1.8.1 and the source is at the pinned commit
*Ran:* `./read.sh setup-check "# exit: 0" "gno-src at 296f29ac3a70" "gno version: v1.8.1" && ./code.sh setup.py "checksum mismatch"`
*Why fail:* the check exited 1

```
read reads/setup-check.txt from 8fad9781eb85a52fb8d98e0468f745bae8e72f6e (artefact af016bf0bad05461106f1f6869914429c34177fc547f221f667a9bfd3f13d71a)
# exit: 0
ok       gno-src at 296f29ac3a70
ok       gno version: v1.8.1
missing file: setup.py
```

### RB2 — FAIL · A single command runs every gate and prints one line per gate

*Observed by:* the verify.py gate list and its collected output
*Threshold:* six named gates and GATES 6/6
*Ran:* `./code.sh verify.py "GATES = [" && ./read.sh gates "GATES 6/6"`
*Why fail:* the check exited 1

```
missing file: verify.py
```

### RB3 — PASS · A clean clone of this commit provisions the toolchain and reaches GATES 6/6

*Observed by:* the rebuild read collected from a fresh clone in a temporary directory
*Threshold:* the clone's verify.py prints GATES 6/6
*Ran:* `./read.sh rebuild-gates "# exit: 0" "GATES 6/6"`

```
read reads/rebuild-gates.txt from 8fad9781eb85a52fb8d98e0468f745bae8e72f6e (artefact af016bf0bad05461106f1f6869914429c34177fc547f221f667a9bfd3f13d71a)
# exit: 0
GATES 6/6
```

### RB4 — FAIL · A cold provision downloads the pinned bytes and verifies them before executing anything

*Observed by:* the rebuild-setup read from the clean clone
*Threshold:* setup.py exits 0 in the clone and the code hashes each partial download before installing it
*Ran:* `./read.sh rebuild-setup "# exit: 0" && ./code.sh setup.py "sha256(partial)" "checksum mismatch"`
*Why fail:* the check exited 1

```
read reads/rebuild-setup.txt from 8fad9781eb85a52fb8d98e0468f745bae8e72f6e (artefact af016bf0bad05461106f1f6869914429c34177fc547f221f667a9bfd3f13d71a)
# exit: 0
missing file: setup.py
```

### RB5 — FAIL · No credential-shaped literal is in the tracked tree

*Observed by:* git grep over the tracked files for key and private-key shapes
*Threshold:* zero tracked files match
*Ran:* `./secrets.sh`
*Why fail:* the check exited 1

```
pattern [sk-or-v1-] appears in: eval/secrets.sh evidence_worker.py live_worker.py openrouter_probe.py 
pattern [-----BEGIN] appears in: eval/secrets.sh 
pattern [PRIVATE KEY] appears in: eval/secrets.sh 
pattern [MNEMONIC] appears in: eval/secrets.sh 
pattern [password = "] appears in: eval/secrets.sh 
tracked files matching any credential shape: 5
```

### RB6 — PASS · The score names the bytes it graded and the name still resolves

*Observed by:* the artefact record and a recomputed digest of the git tree
*Threshold:* the recorded commit is HEAD and the recomputed tree digest is identical
*Ran:* `./artefact.sh`

```
commit 8fad9781eb85a52fb8d98e0468f745bae8e72f6e
recomputed sha256(git ls-tree -r HEAD) = af016bf0bad05461106f1f6869914429c34177fc547f221f667a9bfd3f13d71a
recorded artefact_sha256             = af016bf0bad05461106f1f6869914429c34177fc547f221f667a9bfd3f13d71a
```

## claims

### CL1 — FAIL · Every criteria document was committed before the code it governs

*Observed by:* commit ancestry between each document and the first commit carrying its feature marker
*Threshold:* each document's commit is an ancestor of the marker commit
*Ran:* `./order.sh`
*Why fail:* the check exited 1

```
cannot resolve: CRITERIA.md=7b682576a498142ed997f2404e8679dee41217a4 marker=
ok: EVIDENCE_CRITERIA.md 69f334a10c944c448f38a36ad2153dc7424a6d71 precedes source_sha256 in evidence_gateway/evidence.gno at 1706c44697a92a16b11bd640e6c61790c34b6571
ok: LIVE_CHAIN_CRITERIA.md e4d6050655a808f010f84fca77ebfda9ebdfbd80 precedes prompt in live_gateway/live_gateway.gno at 1706c44697a92a16b11bd640e6c61790c34b6571
ok: AUTH_CRITERIA.md a103abc7f51e3208b88ea802ed8d61b8f091aad2 precedes deadline_height in evidence_gateway/evidence.gno at 1706c44697a92a16b11bd640e6c61790c34b6571
ok: COMPOSE_CRITERIA.md d340fa1b8a8969b883a91f048dd636f09439fbc1 precedes RequestFromRealm in evidence_gateway/evidence.gno at e74172a17a177f7fb5dda681f9ebc647fe702fc2
ok: ADAPTER_CRITERIA.md 6e87b6fa3eeade3c1b9774a7bca7090fc2c29784 precedes window already requested in evidence_gateway/evidence.gno at 19834dddcb2cdaf06a627c7f5a6a16f1faca7994
ok: CITATION_CRITERIA.md eb9d9473753b02ce853eea8eaa135f8eddad2089 precedes citation_count in evidence_gateway/evidence.gno at c1b38e6a78b9f9a3090ded10298c5124cd29a173
```

### CL2 — FAIL · Every criteria document quotes a declaration the code actually has

*Observed by:* the quoted signatures in the criteria documents compared with evidence_gateway/evidence.gno
*Threshold:* each quoted declaration appears verbatim in the realm source
*Ran:* `./sig.sh`
*Why fail:* the check exited 2

```
grep: evidence_gateway/evidence.gno: No such file or directory
stale: AUTH_CRITERIA.md quotes [func Request(cur realm, fulfiller string, deadlineBlocks int)], which is not in evidence_gateway/evidence.gno
grep: evidence_gateway/evidence.gno: No such file or directory
stale: AUTH_CRITERIA.md quotes [func Fulfill(cur realm,], which is not in evidence_gateway/evidence.gno
grep: evidence_gateway/evidence.gno: No such file or directory
stale: COMPOSE_CRITERIA.md quotes [func RequestFromRealm(cur realm, fulfiller string, deadlineBlocks int)], which is not in evidence_gateway/evidence.gno
grep: evidence_gateway/evidence.gno: No such file or directory
stale: ADAPTER_CRITERIA.md quotes [func Request(cur realm, key string, source string, fulfiller string, deadlineBlocks int)], which is not in evidence_gateway/evidence.gno
grep: evidence_gateway/evidence.gno: No such file or directory
stale: CITATION_CRITERIA.md quotes [func Request(cur realm, key string, sources string, fulfiller string, deadlineBlocks int)], which is not in evidence_gateway/evidence.gno
--- shipped declarations:
grep: evidence_gateway/evidence.gno: No such file or directory
```

### CL3 — PASS · The README documents the shipped Request signature

*Observed by:* README.md and the realm source
*Threshold:* the README names the same argument list as the shipped function
*Ran:* `./code.sh ../README.md "Request(cur, key, sources, fulfiller, deadlineBlocks)"`

```
111:- `Request(cur, key, sources, fulfiller, deadlineBlocks)` records the signer as
```

### CL4 — PASS · The README states the limits rather than only the capability

*Observed by:* README.md
*Threshold:* it says a quote does not prove the source is true and that the checking worker is unauthenticated
*Ran:* `./code.sh ../README.md "does not prove" "unauthenticated"`

```
75:output and provider prices; it does not prove a $1 server-side cap. The test
137:current or complete, and the worker that checks it is unauthenticated.
```

### CL5 — FAIL · Each round left a report and a handoff, and the handoff closes with state, next action and open decisions

*Observed by:* the drive-level reports and handoffs (outside the repository artefact)
*Threshold:* every named file exists and the newest handoff carries the three headings
*Ran:* `./docs.sh`
*Why fail:* the check exited 1

```
missing or empty: ../reports/2026-12-14-realm-model-test.md
missing or empty: ../reports/2026-12-14-source-evidence-test.md
missing or empty: ../reports/2026-12-15-authorization-battery.md
missing or empty: ../reports/2026-12-15-reproducible-and-composition.md
missing or empty: ../reports/2026-12-15-adapters-and-scheduling.md
missing or empty: ../reports/2026-12-15-citations-and-multisource.md
missing or empty: ../handoffs/2026-12-14-local-ai-feasibility.md
missing or empty: ../handoffs/2026-12-15-authorization.md
missing or empty: ../handoffs/2026-12-15-toolchain-and-composition.md
missing or empty: ../handoffs/2026-12-15-adapters-and-scheduling.md
missing or empty: ../handoffs/2026-12-15-citations.md
grep: ../handoffs/2026-12-15-citations.md: No such file or directory
newest handoff is missing [## State]
grep: ../handoffs/2026-12-15-citations.md: No such file or directory
newest handoff is missing [## Next action]
grep: ../handoffs/2026-12-15-citations.md: No such file or directory
newest handoff is missing [## Open owner decisions]
```

### CL6 — PASS · The README does not still document the superseded single-source Request

*Observed by:* README.md
*Threshold:* zero occurrences of the old argument list
*Ran:* `./absent.sh ../README.md "Request(cur, key, source,"`

```
../README.md: 0 occurrence(s) of [Request(cur, key, source,]
```

## Verdict counts

pass 26 · fail 17 · blocked 0 · needs-human 0

