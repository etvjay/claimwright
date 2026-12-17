# realm-ai-lab: source-backed evidence jobs on a disposable Gno chain The realm-job group was added 2026-12-17 when the job registry was extracted out of evidence_gateway: its 10 points came from the seven existing groups, which is why the reports written before that date show different group weights and are not directly comparable. — evaluation report

Generated 2026-12-17T23:30:04.876Z. 

## Artefact under test

| | |
| --- | --- |
| Commit | `42e6711aa08bf33241a27d352bf133caf1b5edd3` |
| Artefact sha256 | `080a1221a17d2d8f885585201bc790cdcd2f32b55456805b1240d5c8cbbddfeb` |
| Recorded | 2026-12-17T23:23:58Z |
| os | `Linux vultr 7.3.0-10-generic #10-Ubuntu SMP PREEMPT_DYNAMIC Thu Oct 22 07:35:54 UTC 2026 x86_64` |
| python | `3.14.8` |
| gno | `gno version: v1.9.0` |
| chain | `realm-ai-local (disposable local node)` |

## Score

| Group | Weight | Passed weight | Group weight in group | Contribution |
| --- | --- | --- | --- | --- |
| state | 13 | 39 / 39 | 100.0% | 13.00 |
| behaviour | 11 | 25 / 25 | 100.0% | 11.00 |
| worker | 13 | 35 / 35 | 100.0% | 13.00 |
| rebuild | 12 | 18 / 18 | 100.0% | 12.00 |
| claims | 9 | 29 / 29 | 100.0% | 9.00 |
| toolkit | 6 | 34 / 34 | 100.0% | 6.00 |
| finance | 8 | 21 / 21 | 100.0% | 8.00 |
| realm-job | 10 | 21 / 21 | 100.0% | 10.00 |
| realm-ai | 10 | 10 / 10 | 100.0% | 10.00 |
| libs | 8 | 8 / 8 | 100.0% | 8.00 |
| **Total** | 100 | | | **100.00** |

Arithmetic:

```
state 13 × (39/39) = 13.00  +  behaviour 11 × (25/25) = 11.00  +  worker 13 × (35/35) = 13.00  +  rebuild 12 × (18/18) = 12.00  +  claims 9 × (29/29) = 9.00  +  toolkit 6 × (34/34) = 6.00  +  finance 8 × (21/21) = 8.00  +  realm-job 10 × (21/21) = 10.00  +  realm-ai 10 × (10/10) = 10.00  +  libs 8 × (8/8) = 8.00  =  100.00 / 100
```

## state

### ST1 — PASS · A request records its requester, the named fulfiller and an absolute deadline, and Render exposes them

*Observed by:* the authorization battery's request case in the collected gates output
*Threshold:* the case prints PASS and its read carries deadline_height=35
*Ran:* `./read.sh gates "# exit: 0" "CASE request-records-authorization PASS" "\"deadline_height\": \"35\""`

```
read reads/gates.txt from artefact 080a1221a17d2d8f885585201bc790cdcd2f32b55456805b1240d5c8cbbddfeb (collected at 42e6711aa08bf33241a27d352bf133caf1b5edd3)
# exit: 0
CASE request-records-authorization PASS: {"id": "1", "state": "pending", "requester": "g1jg8mtutu9khhfwc4nxmuhcpftf0pajdhfvsqf5", "fulfiller": "g1948wjfp8xfn3xuhzl2ekkzekg9vv97why335es", "deadline_height": "35"}
CASE request-records-authorization PASS: {"id": "1", "state": "pending", "requester": "g1jg8mtutu9khhfwc4nxmuhcpftf0pajdhfvsqf5", "fulfiller": "g1948wjfp8xfn3xuhzl2ekkzekg9vv97why335es", "deadline_height": "35"}
```

### ST2 — PASS · Only the named fulfiller may fulfill a job

*Observed by:* the battery's unauthorized-fulfiller case
*Threshold:* the requester's own key is refused with 'unauthorized fulfiller'
*Ran:* `./read.sh gates "# exit: 0" "CASE unauthorized-fulfiller-rejected PASS" "unauthorized fulfiller"`

```
read reads/gates.txt from artefact 080a1221a17d2d8f885585201bc790cdcd2f32b55456805b1240d5c8cbbddfeb (collected at 42e6711aa08bf33241a27d352bf133caf1b5edd3)
# exit: 0
CASE unauthorized-fulfiller-rejected PASS: requester key rejected: unauthorized fulfiller
CASE unauthorized-fulfiller-rejected PASS: requester key rejected: unauthorized fulfiller
```

### ST3 — PASS · A duplicate fulfillment is refused and leaves accepted state unchanged

*Observed by:* the battery's duplicate case
*Threshold:* the case prints PASS with 'duplicate left accepted state unchanged'
*Ran:* `./read.sh gates "# exit: 0" "CASE duplicate-rejected PASS" "duplicate left accepted state unchanged"`

```
read reads/gates.txt from artefact 080a1221a17d2d8f885585201bc790cdcd2f32b55456805b1240d5c8cbbddfeb (collected at 42e6711aa08bf33241a27d352bf133caf1b5edd3)
# exit: 0
CASE duplicate-rejected PASS: duplicate left accepted state unchanged
CASE duplicate-rejected PASS: duplicate left accepted state unchanged
```

### ST4 — PASS · A result after the deadline, an expired job and a canceled job all refuse fulfillment

*Observed by:* the three terminal-state cases in the battery
*Threshold:* all three print PASS with their stated rejection
*Ran:* `./read.sh gates "CASE late-result-rejected PASS" "CASE expire-then-reject PASS" "CASE cancel-then-reject PASS"`

```
read reads/gates.txt from artefact 080a1221a17d2d8f885585201bc790cdcd2f32b55456805b1240d5c8cbbddfeb (collected at 42e6711aa08bf33241a27d352bf133caf1b5edd3)
CASE late-result-rejected PASS: result submitted after deadline_height was rejected
CASE expire-then-reject PASS: expired request cannot be fulfilled
CASE cancel-then-reject PASS: canceled request cannot be fulfilled
```

### ST5 — PASS · A fulfillment naming an unknown request id is refused

*Observed by:* the battery's unknown-request case
*Threshold:* the case prints PASS with 'unknown request id rejected'
*Ran:* `./read.sh gates "# exit: 0" "CASE unknown-request-rejected PASS" "unknown request id rejected"`

```
read reads/gates.txt from artefact 080a1221a17d2d8f885585201bc790cdcd2f32b55456805b1240d5c8cbbddfeb (collected at 42e6711aa08bf33241a27d352bf133caf1b5edd3)
# exit: 0
CASE unknown-request-rejected PASS: unknown request id rejected
CASE unknown-request-rejected PASS: unknown request id rejected
```

### ST6 — PASS · A disagreement is recorded as disputed without incrementing the accepted count, and a later acceptance increments it

*Observed by:* the mismatch case and the realm-fulfilled case in the battery
*Threshold:* job 4 is disputed with accepted still 1, and a later accepted job reads accepted 2
*Ran:* `./read.sh gates "\"state\": \"disputed\"" "\"accepted\": \"1\"" "CASE worker-fulfills-realm-job PASS" "\"accepted\": \"2\""`

```
read reads/gates.txt from artefact 080a1221a17d2d8f885585201bc790cdcd2f32b55456805b1240d5c8cbbddfeb (collected at 42e6711aa08bf33241a27d352bf133caf1b5edd3)
CASE mismatch-disputed PASS: {"id": "4", "state": "disputed", "independent": "review", "model_decision": "no_review", "accepted": "1"}
fulfilled state: {"id": "1", "state": "fulfilled", "prompt": "Reply with exactly: realm-ai-ready", "model": "openai/gpt-4.1-nano", "result_hex": "6669787475726520726573706f6e7365", "accepted": "1"}
CASE worker-fulfills-realm-job PASS: {"id": "5", "state": "fulfilled", "accepted": "2"}
CASE worker-fulfills-realm-job PASS: {"id": "5", "state": "fulfilled", "accepted": "2"}
```

### ST7 — PASS · A job stores every requested source with one digest each, and Render exposes them per index

*Observed by:* the two-source battery case plus the realm source
*Threshold:* source_count=2 on a fulfilled job, and the realm emits source_sha256_<n>
*Ran:* `./read.sh gates "CASE multi-source-job PASS" "\"source_count\": \"2\"" && ./code.sh ../evidence_gateway/evidence.gno "source_sha256_"`

```
read reads/gates.txt from artefact 080a1221a17d2d8f885585201bc790cdcd2f32b55456805b1240d5c8cbbddfeb (collected at 42e6711aa08bf33241a27d352bf133caf1b5edd3)
CASE multi-source-job PASS: {"id": "9", "state": "fulfilled", "source_count": "2", "citation_count": "2"}
CASE multi-source-job PASS: {"id": "9", "state": "fulfilled", "source_count": "2", "citation_count": "2"}
331:			"\nsource_sha256_" + number + "=" + digest
```

### ST8 — PASS · A source outside the compiled allowlist is refused before a job exists

*Observed by:* the unlisted-source case in the battery
*Threshold:* the request is refused with 'source not allowed' and state is unchanged
*Ran:* `./read.sh gates "# exit: 0" "CASE source-not-allowed-rejected PASS" "an unlisted source was refused without changing state"`

```
read reads/gates.txt from artefact 080a1221a17d2d8f885585201bc790cdcd2f32b55456805b1240d5c8cbbddfeb (collected at 42e6711aa08bf33241a27d352bf133caf1b5edd3)
# exit: 0
CASE source-not-allowed-rejected PASS: an unlisted source was refused without changing state
CASE source-not-allowed-rejected PASS: an unlisted source was refused without changing state
```

### ST9 — PASS · Reusing an idempotency key is refused, so a restarted scheduler cannot repeat a window

*Observed by:* the replayed-window case in the battery
*Threshold:* the second tick for the same window is refused
*Ran:* `./read.sh gates "# exit: 0" "CASE scheduler-window-replay-rejected PASS" "second tick for window"`

```
read reads/gates.txt from artefact 080a1221a17d2d8f885585201bc790cdcd2f32b55456805b1240d5c8cbbddfeb (collected at 42e6711aa08bf33241a27d352bf133caf1b5edd3)
# exit: 0
CASE scheduler-window-replay-rejected PASS: a second tick for window 29959166 was refused
CASE scheduler-window-replay-rejected PASS: a second tick for window 29959166 was refused
```

### ST10 — PASS · A code realm can create a job as itself and the job records requester_kind=realm

*Observed by:* the realm-creates-job case in the battery
*Threshold:* the case prints PASS with requester_kind realm
*Ran:* `./read.sh gates "# exit: 0" "CASE realm-creates-job PASS" "\"requester_kind\": \"realm\""`

```
read reads/gates.txt from artefact 080a1221a17d2d8f885585201bc790cdcd2f32b55456805b1240d5c8cbbddfeb (collected at 42e6711aa08bf33241a27d352bf133caf1b5edd3)
# exit: 0
CASE realm-creates-job PASS: {"id": "5", "state": "pending", "requester": "g1jg8mtutu9khhfwc4nxmuhcpftf0pajdhfvsqf5", "requester_kind": "realm"} (a run realm carries the signer's address by derivation)
CASE realm-creates-job PASS: {"id": "5", "state": "pending", "requester": "g1jg8mtutu9khhfwc4nxmuhcpftf0pajdhfvsqf5", "requester_kind": "realm"} (a run realm carries the signer's address by derivation)
```

### ST11 — PASS · The verified citation count is recorded on chain and exposed by Render

*Observed by:* the two-source case plus the realm render field list
*Threshold:* citation_count=2 on the fulfilled job and citation_count in the realm's Render
*Ran:* `./read.sh gates "# exit: 0" "CASE multi-source-job PASS" "\"citation_count\": \"2\"" && ./code.sh ../evidence_gateway/evidence.gno "citation_count="`

```
read reads/gates.txt from artefact 080a1221a17d2d8f885585201bc790cdcd2f32b55456805b1240d5c8cbbddfeb (collected at 42e6711aa08bf33241a27d352bf133caf1b5edd3)
# exit: 0
CASE multi-source-job PASS: {"id": "9", "state": "fulfilled", "source_count": "2", "citation_count": "2"}
CASE multi-source-job PASS: {"id": "9", "state": "fulfilled", "source_count": "2", "citation_count": "2"}
321:		"\ncitation_count=" + strconv.Itoa(payload.Citations) +
```

### ST12 — PASS · The digest recorded on chain equals an independent hash of the retained snapshot and prompt

*Observed by:* the snapshot-hash case in the battery
*Threshold:* the case prints PASS having compared sha256sum output with both chain digests
*Ran:* `./read.sh gates "# exit: 0" "CASE snapshot-hash-matches-chain PASS" "independent sha256sum matches both chain digests"`

```
read reads/gates.txt from artefact 080a1221a17d2d8f885585201bc790cdcd2f32b55456805b1240d5c8cbbddfeb (collected at 42e6711aa08bf33241a27d352bf133caf1b5edd3)
# exit: 0
CASE snapshot-hash-matches-chain PASS: independent sha256sum matches both chain digests
CASE snapshot-hash-matches-chain PASS: independent sha256sum matches both chain digests
```

### ST13 — PASS · The run is against a named disposable chain, verified unchanged at the end

*Observed by:* the chain-identity case in the battery
*Threshold:* the case prints PASS with realm-ai-local
*Ran:* `./read.sh gates "# exit: 0" "CASE chain-identity-stable PASS" "realm-ai-local"`

```
read reads/gates.txt from artefact 080a1221a17d2d8f885585201bc790cdcd2f32b55456805b1240d5c8cbbddfeb (collected at 42e6711aa08bf33241a27d352bf133caf1b5edd3)
# exit: 0
CASE chain-identity-stable PASS: realm-ai-local
chain: realm-ai-local
```

### ST14 — PASS · A fixture realm refuses a fulfillment from any account but the one the request named

*Observed by:* gno test in gateway/ and live_gateway/, naming the test the package carries
*Threshold:* both packages pass TestFulfillerIsNamedAndRequired, which asserts the relay refusal, the outsider refusal and the named worker settling
*Ran:* `./pkgtest.sh gateway TestFulfillerIsNamedAndRequired && ./pkgtest.sh live_gateway TestFulfillerIsNamedAndRequired`

```
gno test in gateway:
--- PASS: TestFulfillerIsNamedAndRequired (0.00s)
ok      . 	1.23s
--- PASS: TestFulfillerIsNamedAndRequired
gno test in live_gateway:
--- PASS: TestFulfillerIsNamedAndRequired (0.00s)
ok      . 	1.21s
--- PASS: TestFulfillerIsNamedAndRequired
```

### ST15 — PASS · A reading realm gets the source digest the criteria promised, not a citation count alone

*Observed by:* the realm-reads-result battery case and the Status struct
*Threshold:* the case prints PASS naming the source digest and Status carries a SourceDigest field assigned from the job
*Ran:* `./read.sh gates "# exit: 0" "CASE realm-reads-result PASS" "source digest" && ./code.sh ../evidence_gateway/evidence.gno "SourceDigest  string" "SourceDigest:  firstDigest("`

```
read reads/gates.txt from artefact 080a1221a17d2d8f885585201bc790cdcd2f32b55456805b1240d5c8cbbddfeb (collected at 42e6711aa08bf33241a27d352bf133caf1b5edd3)
# exit: 0
CASE realm-reads-result PASS: a second run realm read state=fulfilled, the citation count and the source digest, and the read wrote nothing
CASE realm-reads-result PASS: a second run realm read state=fulfilled, the citation count and the source digest, and the read wrote nothing
77:	SourceDigest  string
175:		SourceDigest:  firstDigest(payloads[index]),
```

### ST16 — PASS · A source cannot break out of its field and forge a render line

*Observed by:* the source-newline case in the battery and the realm's own predicate test
*Threshold:* the chain refuses the source with state unchanged, and the package test pins the predicate, the panic and lastID
*Ran:* `./read.sh gates "# exit: 0" "CASE source-newline-rejected PASS" "forging a render line" && ./pkgtest.sh evidence_gateway TestSourceCannotForgeAFieldLine`

```
read reads/gates.txt from artefact 080a1221a17d2d8f885585201bc790cdcd2f32b55456805b1240d5c8cbbddfeb (collected at 42e6711aa08bf33241a27d352bf133caf1b5edd3)
# exit: 0
CASE source-newline-rejected PASS: a source carrying a newline was refused instead of forging a render line
CASE source-newline-rejected PASS: a source carrying a newline was refused instead of forging a render line
gno test in evidence_gateway:
--- PASS: TestSourceCannotForgeAFieldLine (0.00s)
--- PASS: TestAuthorizationAndLifecycle (0.02s)
ok      . 	1.32s
--- PASS: TestSourceCannotForgeAFieldLine
```

### ST17 — PASS · Two scheduler ticks open two windows, create two jobs at distinct ids, and both jobs settle

*Observed by:* the two-windows-two-jobs case in the battery
*Threshold:* the case prints PASS with distinct window keys, distinct ids and an increased request count
*Ran:* `./read.sh gates "# exit: 0" "CASE two-windows-two-jobs PASS" "second"`

```
read reads/gates.txt from artefact 080a1221a17d2d8f885585201bc790cdcd2f32b55456805b1240d5c8cbbddfeb (collected at 42e6711aa08bf33241a27d352bf133caf1b5edd3)
# exit: 0
CASE two-windows-two-jobs PASS: {"first": "29959166", "second": "29959167", "ids": ["7", "8"]}
# seconds: 47.2
```

## behaviour

### BE1 — PASS · The real worker subprocess fulfills a job on the second allowlisted feed

*Observed by:* the source-adapter case in the battery
*Threshold:* job state is fulfilled with source_1 on the 2.5-day feed and a citation count
*Ran:* `./read.sh gates "# exit: 0" "CASE source-adapter-m25 PASS" "2.5_day.geojson" "\"state\": \"fulfilled\""`

```
read reads/gates.txt from artefact 080a1221a17d2d8f885585201bc790cdcd2f32b55456805b1240d5c8cbbddfeb (collected at 42e6711aa08bf33241a27d352bf133caf1b5edd3)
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
read reads/gates.txt from artefact 080a1221a17d2d8f885585201bc790cdcd2f32b55456805b1240d5c8cbbddfeb (collected at 42e6711aa08bf33241a27d352bf133caf1b5edd3)
CASE worker-fulfills-realm-job PASS: {"id": "5", "state": "fulfilled", "accepted": "2"}
CASE realm-reads-result PASS: a second run realm read state=fulfilled, the citation count and the source digest, and the read wrote nothing
```

### BE3 — PASS · A model answer quoting text absent from the pinned snapshot is refused before any submission

*Observed by:* the citation-quote-rejected-on-chain case
*Threshold:* the case prints PASS with 'nothing was submitted'
*Ran:* `./read.sh gates "# exit: 0" "CASE citation-quote-rejected-on-chain PASS" "nothing was submitted"`

```
read reads/gates.txt from artefact 080a1221a17d2d8f885585201bc790cdcd2f32b55456805b1240d5c8cbbddfeb (collected at 42e6711aa08bf33241a27d352bf133caf1b5edd3)
# exit: 0
CASE citation-quote-rejected-on-chain PASS: quote absent from the pinned snapshot; nothing was submitted
CASE citation-quote-rejected-on-chain PASS: quote absent from the pinned snapshot; nothing was submitted
```

### BE4 — PASS · The scheduler policy asks for a job in a fresh window and skips a window that already has one

*Observed by:* two scheduler invocations at a fixed instant, one with the window already present
*Threshold:* the first prints action=request, the second action=skip, for the same window id
*Ran:* `./read.sh scheduler "window=29955575 action=request" && ./read.sh scheduler-skip "window=29955575 action=skip"`

```
read reads/scheduler.txt from artefact 080a1221a17d2d8f885585201bc790cdcd2f32b55456805b1240d5c8cbbddfeb (collected at 42e6711aa08bf33241a27d352bf133caf1b5edd3)
window=29955575 action=request
read reads/scheduler-skip.txt from artefact 080a1221a17d2d8f885585201bc790cdcd2f32b55456805b1240d5c8cbbddfeb (collected at 42e6711aa08bf33241a27d352bf133caf1b5edd3)
window=29955575 action=skip
```

### BE5 — PASS · A user-call guard rejects a request relayed in by another realm's run script

*Observed by:* the relayed-call case in the battery
*Threshold:* the VM panic reads 'caller must be the transaction signer'
*Ran:* `./read.sh gates "# exit: 0" "CASE relayed-call-rejected PASS" "caller must be the transaction signer"`

```
read reads/gates.txt from artefact 080a1221a17d2d8f885585201bc790cdcd2f32b55456805b1240d5c8cbbddfeb (collected at 42e6711aa08bf33241a27d352bf133caf1b5edd3)
# exit: 0
CASE relayed-call-rejected PASS: observed: GAS WANTED: 20000000 GAS USED: 2241115 HEIGHT: 37 EVENTS: [] INFO: vm.version=v1.9.0 TX HASH: 6XUu6UYvQGX34U0AP7SUnYtamHAQ7R+xeyh+O67Lshk= Enter password. --= Error =-- Data: caller must be the transaction signer Msg Traces: 0 /__w/gno/gno/tm2/pkg/errors/errors.go:103 - deliver transaction failed: log:msg:0,success:false,log:--= Error =-- Data: errors.FmtError{format:"caller must be the transaction signer", args:[]interface {}(nil)} Msg Traces: 0 /__w/gno/gno/tm2/pkg/errors/errors.go:103 - VM panic: caller must be the transaction signer Stacktrace: panic: caller must be the transaction signer 
CASE relayed-call-rejected PASS: observed: GAS WANTED: 20000000 GAS USED: 2241115 HEIGHT: 37 EVENTS: [] INFO: vm.version=v1.9.0 TX HASH: 6XUu6UYvQGX34U0AP7SUnYtamHAQ7R+xeyh+O67Lshk= Enter password. --= Error =-- Data: caller must be the transaction signer Msg Traces: 0 /__w/gno/gno/tm2/pkg/errors/errors.go:103 - deliver transaction failed: log:msg:0,success:false,log:--= Error =-- Data: errors.FmtError{format:"caller must be the transaction signer", args:[]interface {}(nil)} Msg Traces: 0 /__w/gno/gno/tm2/pkg/errors/errors.go:103 - VM panic: caller must be the transaction signer Stacktrace: panic: caller must be the transaction signer
```

### BE6 — PASS · A non-crossing call into a crossing function cannot reach the realm

*Observed by:* the non-crossing-relay case in the battery
*Threshold:* the VM refuses it and no extra request exists
*Ran:* `./read.sh gates "# exit: 0" "CASE non-crossing-relay-rejected-by-vm PASS" "no fifth request was created"`

```
read reads/gates.txt from artefact 080a1221a17d2d8f885585201bc790cdcd2f32b55456805b1240d5c8cbbddfeb (collected at 42e6711aa08bf33241a27d352bf133caf1b5edd3)
# exit: 0
CASE non-crossing-relay-rejected-by-vm PASS: VM rejected the call; no fifth request was created
CASE non-crossing-relay-rejected-by-vm PASS: VM rejected the call; no fifth request was created
```

### BE7 — PASS · The in-VM fixed-point classifier produces the golden vectors from the Gno test entry point

*Observed by:* the offline-fixture gate output in the collected gates read
*Threshold:* all four vectors and the out-of-range rejection appear
*Ran:* `./read.sh gates "zero score=-262144" "positive score=786432" "threshold score=0 class=true" "--- PASS: TestRejectOutOfRange"`

```
read reads/gates.txt from artefact 080a1221a17d2d8f885585201bc790cdcd2f32b55456805b1240d5c8cbbddfeb (collected at 42e6711aa08bf33241a27d352bf133caf1b5edd3)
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
read reads/gates.txt from artefact 080a1221a17d2d8f885585201bc790cdcd2f32b55456805b1240d5c8cbbddfeb (collected at 42e6711aa08bf33241a27d352bf133caf1b5edd3)
GATE python-unit PASS
GATE realm-test PASS
GATE realm-lint PASS
GATE offline-fixture PASS
GATE live-chain-fixture PASS
GATE evidence-battery PASS
GATES 6/6
```

### BE9 — PASS · The shipped worker can fetch the feed a job names, including the second allowlisted feed

*Observed by:* the worker's --prepare path and the allowlisted feed constants
*Threshold:* the prepare path is not fixed to the first feed only
*Ran:* `./claims.sh prepare-feed`

```
worker --prepare accepts the feed it is asked for
```

### BE10 — PASS · A pasted list of existing window keys is read as the windows it names, so a restart skips them

*Observed by:* the scheduler test in the unit run
*Threshold:* test_a_pasted_key_list_is_trimmed appears and the suite exits 0, and the shipped parser strips each key
*Ran:* `./read.sh unit "# exit: 0" "test_a_pasted_key_list_is_trimmed" && ./code.sh ../scheduler.py "key.strip()"`

```
read reads/unit.txt from artefact 080a1221a17d2d8f885585201bc790cdcd2f32b55456805b1240d5c8cbbddfeb (collected at 42e6711aa08bf33241a27d352bf133caf1b5edd3)
# exit: 0
test_a_pasted_key_list_is_trimmed (test_scheduler.CommandLineTests.test_a_pasted_key_list_is_trimmed) ... ok
30:    existing = [key.strip() for key in args.existing.split(",") if key.strip()]
```

## worker

### WK1 — PASS · The threshold logic handles both sides, equality and an empty feed

*Observed by:* the unit suite run and the test named test_both_sides_equality_and_empty
*Threshold:* the suite exits 0 (so nothing failed) and the named test appears in the run
*Ran:* `./read.sh unit "# exit: 0" "test_both_sides_equality_and_empty"`

```
read reads/unit.txt from artefact 080a1221a17d2d8f885585201bc790cdcd2f32b55456805b1240d5c8cbbddfeb (collected at 42e6711aa08bf33241a27d352bf133caf1b5edd3)
# exit: 0
test_both_sides_equality_and_empty (test_evidence_worker.EvidenceTests.test_both_sides_equality_and_empty) ... ok
```

### WK2 — PASS · Malformed JSON, a null magnitude, a count mismatch and a foreign URL are all rejected

*Observed by:* the unit suite run and the test named test_malformed_missing_and_count_mismatch
*Threshold:* the suite exits 0 (so nothing failed) and the named test appears in the run
*Ran:* `./read.sh unit "# exit: 0" "test_malformed_missing_and_count_mismatch" && ./code.sh ../test_evidence_worker.py "b\"not json\"" "\"count\": 2" "https://example.com"`

```
read reads/unit.txt from artefact 080a1221a17d2d8f885585201bc790cdcd2f32b55456805b1240d5c8cbbddfeb (collected at 42e6711aa08bf33241a27d352bf133caf1b5edd3)
# exit: 0
test_malformed_missing_and_count_mismatch (test_evidence_worker.EvidenceTests.test_malformed_missing_and_count_mismatch) ... ok
57:        for raw in (b"not json", fixture([None]),
58:                    fixture([5.5]).replace(b'"count": 1', b'"count": 2'),
59:                    fixture([5.5]).replace(worker.SOURCE.encode(), b"https://example.com")):
```

### WK3 — PASS · A stale snapshot, a future generation time and an event outside the day are rejected

*Observed by:* the unit suite run and the test named test_stale_future_and_outside_window
*Threshold:* the suite exits 0 (so nothing failed) and the named test appears in the run
*Ran:* `./read.sh unit "# exit: 0" "test_stale_future_and_outside_window" && ./code.sh ../test_evidence_worker.py "MAX_AGE_MS" "+ 60001" "86_400_001"`

```
read reads/unit.txt from artefact 080a1221a17d2d8f885585201bc790cdcd2f32b55456805b1240d5c8cbbddfeb (collected at 42e6711aa08bf33241a27d352bf133caf1b5edd3)
# exit: 0
test_stale_future_and_outside_window (test_evidence_worker.EvidenceTests.test_stale_future_and_outside_window) ... ok
64:        bad = [fixture([5.5], NOW - worker.MAX_AGE_MS - 1),
65:               fixture([5.5], NOW + 60001)]
67:        item["features"][0]["properties"]["time"] = NOW - 86_400_001
```

### WK4 — PASS · The worker refuses a foreign host, four sources and a duplicate, and accepts two

*Observed by:* the unit suite run and the test named test_source_allowlist
*Threshold:* the suite exits 0 (so nothing failed) and the named test appears in the run
*Ran:* `./read.sh unit "# exit: 0" "test_source_allowlist" && ./code.sh ../test_evidence_worker.py "example.com/feed.json" "worker.SOURCE] * 4" "parse_sources(worker.SOURCE + \",\" + worker.SOURCE_M25)"`

```
read reads/unit.txt from artefact 080a1221a17d2d8f885585201bc790cdcd2f32b55456805b1240d5c8cbbddfeb (collected at 42e6711aa08bf33241a27d352bf133caf1b5edd3)
# exit: 0
test_source_allowlist (test_evidence_worker.EvidenceTests.test_source_allowlist) ... ok
75:            worker.validate_source(fixture([5.5]), "https://example.com/feed.json", NOW)
79:            worker.parse_sources(",".join([worker.SOURCE] * 4))
82:        self.assertEqual(worker.parse_sources(worker.SOURCE + "," + worker.SOURCE_M25),
```

### WK5 — PASS · A digest list or prompt digest that does not match the job makes the worker stop before inference or submission

*Observed by:* the unit suite run and the test named test_prompt_and_snapshot_bindings
*Threshold:* the suite exits 0 (so nothing failed) and the named test appears in the run
*Ran:* `./read.sh unit "# exit: 0" "test_prompt_and_snapshot_bindings" && ./code.sh ../evidence_worker.py "prompt hash mismatch"`

```
read reads/unit.txt from artefact 080a1221a17d2d8f885585201bc790cdcd2f32b55456805b1240d5c8cbbddfeb (collected at 42e6711aa08bf33241a27d352bf133caf1b5edd3)
# exit: 0
test_prompt_and_snapshot_bindings (test_evidence_worker.EvidenceTests.test_prompt_and_snapshot_bindings) ... ok
306:        raise EvidenceError("prompt hash mismatch")
```

### WK6 — PASS · Timeout, provider error, refusal, invalid JSON, no citation, unknown id, absent quote, duplicate id and a short quote all end without a submission

*Observed by:* the unit suite run and the test named test_failures_never_submit
*Threshold:* the suite exits 0 (so nothing failed) and the named test appears in the run
*Ran:* `./read.sh unit "# exit: 0" "test_failures_never_submit" && ./code.sh ../test_evidence_worker.py "\"outcome\": \"timeout\"" "provider_error" "\"outcome\": \"refusal\"" "invalid JSON" "citations=[]" "\"S9\"" "mag 9.9" "\"abc\"" "assertEqual(calls, [])"`

```
read reads/unit.txt from artefact 080a1221a17d2d8f885585201bc790cdcd2f32b55456805b1240d5c8cbbddfeb (collected at 42e6711aa08bf33241a27d352bf133caf1b5edd3)
# exit: 0
test_failures_never_submit (test_evidence_worker.EvidenceTests.test_failures_never_submit) ... ok
101:            {"outcome": "timeout"}, {"outcome": "provider_error"}, {"outcome": "refusal"},
101:            {"outcome": "timeout"}, {"outcome": "provider_error"}, {"outcome": "refusal"},
101:            {"outcome": "timeout"}, {"outcome": "provider_error"}, {"outcome": "refusal"},
102:            {"outcome": "response", "model": worker.MODEL, "content": "invalid JSON"},
103:            answer("review", citations=[]),
104:            answer("review", citations=[{"id": "S9", "quote": QUOTE}]),
105:            answer("review", citations=[{"id": "S1", "quote": "mag 9.9"}]),
107:            answer("review", citations=[{"id": "S1", "quote": "abc"}]),
95:        self.assertEqual(calls, [])
```

### WK7 — PASS · A disagreement is submitted as the observed disagreement, not rewritten to agree

*Observed by:* the unit suite run and the test named test_mismatch_is_recorded_not_rewritten
*Threshold:* the suite exits 0 (so nothing failed) and the named test appears in the run
*Ran:* `./read.sh unit "# exit: 0" "test_mismatch_is_recorded_not_rewritten"`

```
read reads/unit.txt from artefact 080a1221a17d2d8f885585201bc790cdcd2f32b55456805b1240d5c8cbbddfeb (collected at 42e6711aa08bf33241a27d352bf133caf1b5edd3)
# exit: 0
test_mismatch_is_recorded_not_rewritten (test_evidence_worker.EvidenceTests.test_mismatch_is_recorded_not_rewritten) ... ok
```

### WK8 — PASS · Two sources combine into one decision with one citation per source

*Observed by:* the unit suite run and the test named test_multi_source_decision_and_citations
*Threshold:* the suite exits 0 (so nothing failed) and the named test appears in the run
*Ran:* `./read.sh unit "# exit: 0" "test_multi_source_decision_and_citations" && ./code.sh ../test_evidence_worker.py "[\"S1\", \"S2\"]"`

```
read reads/unit.txt from artefact 080a1221a17d2d8f885585201bc790cdcd2f32b55456805b1240d5c8cbbddfeb (collected at 42e6711aa08bf33241a27d352bf133caf1b5edd3)
# exit: 0
test_multi_source_decision_and_citations (test_evidence_worker.EvidenceTests.test_multi_source_decision_and_citations) ... ok
144:        self.assertEqual([item["id"] for item in items], ["S1", "S2"])
```

### WK9 — PASS · Citation ids are drawn from the evidence set and quotes are bounded at 5 to 200 characters

*Observed by:* the worker source
*Threshold:* the id is built from the item index and the length bound is literal
*Ran:* `./code.sh ../evidence_worker.py '"S" + str(index)' "5 <= len(quote) <= 200"`

```
104:        items.append({"id": "S" + str(index), "source": source, "raw": raw,
165:            if not isinstance(quote, str) or not 5 <= len(quote) <= 200:
```

### WK10 — PASS · Both sides cap the answer size: the worker before submitting and the realm before storing

*Observed by:* the worker constant and the realm guard
*Threshold:* the worker caps at 2000 bytes and the realm rejects more than 4096 hex characters
*Ran:* `./code.sh ../evidence_worker.py "MAX_ANSWER_BYTES = 2000" && ./code.sh ../evidence_gateway/evidence.gno "len(answer) > 4096"`

```
31:MAX_ANSWER_BYTES = 2000
287:	if len(answer) == 0 || len(answer) > 4096 || len(answer)%2 != 0 || !validHex(answer) {
```

### WK11 — PASS · A citation quote must be text the pinned bytes contain, so a quote of only whitespace or spaced-out letters is not a citation

*Observed by:* the shipped validate_answer called on a one-source snapshot with four quotes
*Threshold:* whitespace-only, spaced-out and absent quotes are rejected and only the present quote is accepted
*Ran:* `python3 quotecheck.py`

```
ok: quote=[     ] -> invalid_model_answer (expected invalid_model_answer)
ok: quote=[u s g s] -> invalid_model_answer (expected invalid_model_answer)
ok: quote=[not in the pinned bytes] -> invalid_model_answer (expected invalid_model_answer)
ok: quote=["mag": 5.5] -> response (expected response)
quote anchoring: 4/4 as the criteria require
```

### WK12 — PASS · A quote belongs to the source it cites, not to the concatenation of all sources

*Observed by:* the anchoring test in the unit run and the assertion it makes
*Threshold:* test_a_quote_belongs_to_the_source_it_cites appears, the suite exits 0, and the test asserts the crossed citation is invalid_model_answer
*Ran:* `./read.sh unit "# exit: 0" "test_a_quote_belongs_to_the_source_it_cites" && ./code.sh ../test_evidence_worker.py "assertEqual(crossed[\"outcome\"], \"invalid_model_answer\")"`

```
read reads/unit.txt from artefact 080a1221a17d2d8f885585201bc790cdcd2f32b55456805b1240d5c8cbbddfeb (collected at 42e6711aa08bf33241a27d352bf133caf1b5edd3)
# exit: 0
test_a_quote_belongs_to_the_source_it_cites (test_evidence_worker.AnchoringTests.test_a_quote_belongs_to_the_source_it_cites) ... ok
201:        self.assertEqual(crossed["outcome"], "invalid_model_answer")
```

### WK13 — PASS · The threshold that decides, the threshold the clause states and the threshold the model reads are one number

*Observed by:* the threshold test in the unit run and the shipped constant
*Threshold:* test_one_threshold_reaches_the_clause_the_prompt_and_the_decision appears, the suite exits 0, and the prompt is built from THRESHOLD
*Ran:* `./read.sh unit "# exit: 0" "test_one_threshold_reaches_the_clause_the_prompt_and_the_decision" && ./code.sh ../evidence_worker.py 'THRESHOLD = Decimal("5.5")' 'of magnitude " + str(THRESHOLD) + " or greater.'`

```
read reads/unit.txt from artefact 080a1221a17d2d8f885585201bc790cdcd2f32b55456805b1240d5c8cbbddfeb (collected at 42e6711aa08bf33241a27d352bf133caf1b5edd3)
# exit: 0
test_one_threshold_reaches_the_clause_the_prompt_and_the_decision (test_evidence_worker.ThresholdAndModelTests.test_one_threshold_reaches_the_clause_the_prompt_and_the_decision) ... ok
26:THRESHOLD = Decimal("5.5")
28:          "of magnitude " + str(THRESHOLD) + " or greater.")
```

### WK14 — PASS · A realm that renders a model other than the worker's own is refused rather than recorded

*Observed by:* the model test in the unit run and the check it drives
*Threshold:* test_a_realm_that_renders_another_model_is_refused appears, the suite exits 0, and parse_render raises on an unexpected model
*Ran:* `./read.sh unit "# exit: 0" "test_a_realm_that_renders_another_model_is_refused" && ./code.sh ../evidence_worker.py "unexpected model"`

```
read reads/unit.txt from artefact 080a1221a17d2d8f885585201bc790cdcd2f32b55456805b1240d5c8cbbddfeb (collected at 42e6711aa08bf33241a27d352bf133caf1b5edd3)
# exit: 0
test_a_realm_that_renders_another_model_is_refused (test_evidence_worker.ThresholdAndModelTests.test_a_realm_that_renders_another_model_is_refused) ... ok
264:        raise EvidenceError("unexpected model")
```

### WK15 — PASS · The worker can be pointed at a named job instead of only the newest one

*Observed by:* the job-target test in the unit run and the shipped parser
*Threshold:* test_the_worker_can_be_pointed_at_a_named_job appears, the suite exits 0, and --id without a value is refused
*Ran:* `./read.sh unit "# exit: 0" "test_the_worker_can_be_pointed_at_a_named_job" && ./code.sh ../evidence_worker.py "--id needs a value"`

```
read reads/unit.txt from artefact 080a1221a17d2d8f885585201bc790cdcd2f32b55456805b1240d5c8cbbddfeb (collected at 42e6711aa08bf33241a27d352bf133caf1b5edd3)
# exit: 0
test_the_worker_can_be_pointed_at_a_named_job (test_evidence_worker.JobTargetTests.test_the_worker_can_be_pointed_at_a_named_job) ... ok
336:        raise EvidenceError("--id needs a value")
```

## rebuild

### RB1 — PASS · The pinned toolchain is verified by checksum before use, at a named release and source commit

*Observed by:* setup.py --check output and the verification code
*Threshold:* every binary reports ok, the version is v1.9.0 and the source is at the pinned commit
*Ran:* `./read.sh setup-check "# exit: 0" "gno-src at fc88fda087bf" "gno version: v1.9.0" && ./code.sh ../setup.py "checksum mismatch"`

```
read reads/setup-check.txt from artefact 080a1221a17d2d8f885585201bc790cdcd2f32b55456805b1240d5c8cbbddfeb (collected at 42e6711aa08bf33241a27d352bf133caf1b5edd3)
# exit: 0
ok       gno-src at fc88fda087bf
ok       gno version: v1.9.0
77:        raise SetupError(f"checksum mismatch for {destination.name}: got {actual}")
```

### RB2 — PASS · A single command runs every gate and prints one line per gate

*Observed by:* the verify.py gate list and its collected output
*Threshold:* six named gates and GATES 6/6
*Ran:* `./code.sh ../verify.py "GATES = [" && ./read.sh gates "GATES 6/6"`

```
17:GATES = [
read reads/gates.txt from artefact 080a1221a17d2d8f885585201bc790cdcd2f32b55456805b1240d5c8cbbddfeb (collected at 42e6711aa08bf33241a27d352bf133caf1b5edd3)
GATES 6/6
```

### RB3 — PASS · A clean clone of this commit provisions the toolchain and reaches GATES 6/6, and the same gate runs on a clean container with an empty home

*Observed by:* the rebuild read collected from a fresh clone in a temporary directory, and the archived container read checked against the toolkit in this tree
*Threshold:* the clone's verify.py prints GATES 6/6, and the container archive exits 0, names a commit in this repository, carries two projects at GATES 4/4 with one accepted fulfillment and one rejection naming unauthorized fulfiller, and no toolkit file changed since that commit
*Ran:* `./read.sh rebuild-gates "# exit: 0" "GATES 6/6" && ./read.sh container-check "# exit: 0" "container gate current"`

```
read reads/rebuild-gates.txt from artefact 080a1221a17d2d8f885585201bc790cdcd2f32b55456805b1240d5c8cbbddfeb (collected at 42e6711aa08bf33241a27d352bf133caf1b5edd3)
# exit: 0
GATES 6/6
read reads/container-check.txt from artefact 080a1221a17d2d8f885585201bc790cdcd2f32b55456805b1240d5c8cbbddfeb (collected at 42e6711aa08bf33241a27d352bf133caf1b5edd3)
# exit: 0
container gate current at d95e8b09acd28a1f96013571c16ab19672a46618: two projects at GATES 4/4, one acceptance and one named rejection, toolkit unchanged since
```

### RB4 — PASS · A cold provision downloads the pinned bytes and verifies them before executing anything

*Observed by:* the rebuild-setup read from the clean clone
*Threshold:* setup.py exits 0 in the clone and the code hashes each partial download before installing it
*Ran:* `./read.sh rebuild-setup "# exit: 0" && ./code.sh ../setup.py "sha256(partial)" "checksum mismatch"`

```
read reads/rebuild-setup.txt from artefact 080a1221a17d2d8f885585201bc790cdcd2f32b55456805b1240d5c8cbbddfeb (collected at 42e6711aa08bf33241a27d352bf133caf1b5edd3)
# exit: 0
74:    actual = sha256(partial)
77:        raise SetupError(f"checksum mismatch for {destination.name}: got {actual}")
```

### RB5 — PASS · No credential-shaped literal is in the tracked tree

*Observed by:* git grep over the tracked files for a private-key header standing alone or carrying a key body, and for a provider key shape
*Threshold:* zero tracked files match, and the run also plants a key in a scratch repository to prove the scan still catches one
*Ran:* `./secrets.sh`

```
pattern [sk-or-v1-[0-9a-f]{64}]: no tracked file
pattern [-----BEGIN[A-Z ]*PRIVATE KEY-----($|[A-Za-z0-9+/]{20,})]: no tracked file
tracked files matching a credential shape (scanner excluded): 0
```

### RB6 — PASS · The score names the bytes it graded and the name still resolves for the tree under test

*Observed by:* the artefact record and a recomputed digest of the git tree
*Threshold:* the recomputed product tree digest of HEAD equals the digest the report records; the commit is printed for orientation and is not required to be HEAD, because the record commit moves it after the run
*Ran:* `./artefact.sh`

```
recomputed sha256(product tree, eval/ excluded) = 080a1221a17d2d8f885585201bc790cdcd2f32b55456805b1240d5c8cbbddfeb
recorded artefact_sha256                       = 080a1221a17d2d8f885585201bc790cdcd2f32b55456805b1240d5c8cbbddfeb
the graded tree is this tree; it was collected at commit 42e6711aa08bf33241a27d352bf133caf1b5edd3, HEAD is 42e6711aa08bf33241a27d352bf133caf1b5edd3
```

### RB7 — PASS · A toolchain checkout interrupted before its first commit is recoverable, not fatal

*Observed by:* the recovery tests in the unit run and the shipped helper
*Threshold:* both setup tests appear, the suite exits 0, and source_head returns None instead of raising
*Ran:* `./read.sh unit "# exit: 0" "test_no_repository_is_none" "test_a_repository_without_head_is_none_not_an_exception" && ./code.sh ../setup.py "return None"`

```
read reads/unit.txt from artefact 080a1221a17d2d8f885585201bc790cdcd2f32b55456805b1240d5c8cbbddfeb (collected at 42e6711aa08bf33241a27d352bf133caf1b5edd3)
# exit: 0
test_no_repository_is_none (test_setup.SourceHeadTests.test_no_repository_is_none) ... ok
test_a_repository_without_head_is_none_not_an_exception (test_setup.SourceHeadTests.test_a_repository_without_head_is_none_not_an_exception) ... ok
99:        return None
```

## claims

### CL1 — PASS · Every criteria document was committed before the code it governs

*Observed by:* commit ancestry between each document and the first commit carrying its feature marker
*Threshold:* each document's commit is an ancestor of the marker commit
*Ran:* `./order.sh`

```
ok: CRITERIA.md 7b682576a498142ed997f2404e8679dee41217a4 precedes score in inference/inference.gno at 1706c44697a92a16b11bd640e6c61790c34b6571
ok: EVIDENCE_CRITERIA.md 69f334a10c944c448f38a36ad2153dc7424a6d71 precedes source_sha256 in evidence_gateway/evidence.gno at 1706c44697a92a16b11bd640e6c61790c34b6571
ok: LIVE_CHAIN_CRITERIA.md e4d6050655a808f010f84fca77ebfda9ebdfbd80 precedes prompt in live_gateway/live_gateway.gno at 1706c44697a92a16b11bd640e6c61790c34b6571
ok: AUTH_CRITERIA.md a103abc7f51e3208b88ea802ed8d61b8f091aad2 precedes deadline_height in evidence_gateway/evidence.gno at 1706c44697a92a16b11bd640e6c61790c34b6571
ok: COMPOSE_CRITERIA.md d340fa1b8a8969b883a91f048dd636f09439fbc1 precedes RequestFromRealm in evidence_gateway/evidence.gno at e74172a17a177f7fb5dda681f9ebc647fe702fc2
ok: ADAPTER_CRITERIA.md 6e87b6fa3eeade3c1b9774a7bca7090fc2c29784 precedes window already requested in evidence_gateway/evidence.gno at 19834dddcb2cdaf06a627c7f5a6a16f1faca7994
ok: CITATION_CRITERIA.md eb9d9473753b02ce853eea8eaa135f8eddad2089 precedes citation_count in evidence_gateway/evidence.gno at c1b38e6a78b9f9a3090ded10298c5124cd29a173
```

### CL2 — PASS · Every criteria document quotes a declaration the code actually has

*Observed by:* the quoted signatures in the criteria documents compared with evidence_gateway/evidence.gno
*Threshold:* each quoted declaration appears verbatim in the realm source
*Ran:* `./sig.sh`

```
ok: ADAPTER_CRITERIA.md quotes a shipped declaration: Request(cur realm, key string, sources string, fulfiller string, deadlineBlocks int)
skip: AUTH_CRITERIA.md quotes [Init(cur realm)], which this package does not declare
skip: AUTH_CRITERIA.md quotes [func F( cur realm, ...)], which this package does not declare
ok: AUTH_CRITERIA.md quotes a shipped declaration: Request(cur realm, key string, sources string, fulfiller string, deadlineBlocks int)
ok: COMPOSE_CRITERIA.md quotes a shipped declaration: RequestFromRealm(cur realm, key string, sources string, fulfiller string, deadlineBlocks i
--- 3 quoted declaration(s) checked; shipped declarations:
func Request(cur realm, key string, sources string, fulfiller string, deadlineBlocks int) int 
func RequestFromRealm(cur realm, key string, sources string, fulfiller string, deadlineBlocks int) int 
func Status(cur realm, requestID int) JobStatus 
func Fulfill(cur realm, requestID int, digests string, generatedMillis string, promptDigest string, sourceMode string, expected string, observed string, citationCount int, answer string)
```

### CL3 — PASS · The README documents the shipped Request signature

*Observed by:* README.md and the realm source
*Threshold:* the README names the same argument list as the shipped function
*Ran:* `./code.sh ../README.md "Request(cur, key, sources, fulfiller, deadlineBlocks)"`

```
249:- `Request(cur, key, sources, fulfiller, deadlineBlocks)` records the signer as requester and
```

### CL4 — PASS · The README states the limits rather than only the capability

*Observed by:* README.md
*Threshold:* it says a quote does not prove the source is true and that the checking worker is unauthenticated
*Ran:* `./code.sh ../README.md "does not prove" "unauthenticated"`

```
183:A present signature, digest or quote does not prove the thing a reader might want: a quote shows
185:is true, current or complete; and the worker that checks it is unauthenticated. Each capability
```

### CL5 — PASS · Each round left a report and a handoff, and the handoff closes with state, next action and open decisions

*Observed by:* the drive-level reports and handoffs (outside the repository artefact)
*Threshold:* every named file exists and the newest handoff carries the three headings
*Ran:* `./docs.sh`

```
ok: 2026-12-14-ai-builder-resource-map.md 10566 bytes
ok: 2026-12-14-ai-runtime-brief.md 1581 bytes
ok: 2026-12-14-ai-runtime.md 50705 bytes
ok: 2026-12-14-builder-resources-brief.md 1663 bytes
ok: 2026-12-14-builder-resources.md 50297 bytes
ok: 2026-12-14-inference-vm-brief.md 1630 bytes
ok: 2026-12-14-inference-vm.md 49460 bytes
ok: 2026-12-14-local-ai-feasibility.md 6388 bytes
ok: 2026-12-14-preliminary-boundaries.md 7255 bytes
ok: 2026-12-14-real-world-data-brief.md 1561 bytes
ok: 2026-12-14-real-world-data.md 43684 bytes
ok: 2026-12-14-realm-model-test.md 3540 bytes
ok: 2026-12-14-source-evidence-test.md 6328 bytes
ok: 2026-12-15-adapters-and-scheduling.md 3891 bytes
ok: 2026-12-15-authorization-battery.md 6372 bytes
ok: 2026-12-15-citations-and-multisource.md 7173 bytes
ok: 2026-12-15-eval-and-review.md 12309 bytes
ok: 2026-12-15-p1-fixes-and-eval.md 6294 bytes
ok: 2026-12-15-reproducible-and-composition.md 4788 bytes
ok: 2026-12-15-toolkit.md 12003 bytes
ok: 2026-12-16-application-catalogue.md 4957 bytes
ok: 2026-12-16-authorized-relay-skill.md 3055 bytes
ok: 2026-12-16-container-gate-and-skills.md 6019 bytes
ok: 2026-12-16-devtools-eval-envelope-pod.md 5514 bytes
ok: 2026-12-16-m1-harness.md 7305 bytes
ok: 2026-12-16-phase0-exit.md 6391 bytes
ok: 2026-12-16-phase4-finance-ledger.md 4911 bytes
ok: 2026-12-16-publication.md 5816 bytes
ok: 2026-12-16-review-findings-closed.md 6151 bytes
ok: 2026-12-16-tee-attestation-spike.md 4994 bytes
ok: 2026-12-16-wider-rubric.md 7457 bytes
ok: 2026-12-17-deferred-media-evidence.md 2523 bytes
ok: 2026-12-17-m10-release.md 4381 bytes
ok: 2026-12-17-m11-deploy-to-onyx.md 4769 bytes
ok: 2026-12-17-m12-three-authorities-and-a-capsule-proposal.md 6441 bytes
ok: 2026-12-17-m12b-publish-to-onyx.md 4080 bytes
ok: 2026-12-17-m12c-readme-claimed-numbers.md 3787 bytes
ok: 2026-12-17-m2-job-registry.md 5174 bytes
ok: 2026-12-17-m3-payouts.md 3416 bytes
ok: 2026-12-17-m4-long-work.md 3321 bytes
ok: 2026-12-17-m5-composition.md 3271 bytes
ok: 2026-12-17-m6-financial-completion.md 4284 bytes
ok: 2026-12-17-m7-capsule-policy-slice.md 3953 bytes
ok: 2026-12-17-m8-deny-and-isolate.md 6188 bytes
ok: 2026-12-17-m9-libraries.md 8624 bytes
ok: 2026-12-17-port-and-digest-fixes.md 3027 bytes
ok: 2026-12-17-winner-grade-baseline.md 6732 bytes
ok: gno-tooling.md 1290 bytes
ok: parallel-gno-demand-brief.md 3097 bytes
ok: parallel-gno-demand.md 23037 bytes
ok: parallel-realm-composition-brief.md 4568 bytes
ok: parallel-realm-composition.md 19313 bytes
ok: parallel-ultra-ritual-gno-brief.md 3850 bytes
ok: parallel-ultra-ritual-gno.md 36127 bytes
ok: parallel-ultra2x-brief.md 1824 bytes
ok: parallel-ultra2x-gno-tooling.md 36773 bytes
ok: parallel-ultra2x-source-audit-brief.md 5898 bytes
ok: parallel-ultra2x-source-audit.md 75179 bytes
ok: repository-reuse.md 1647 bytes
ok: ritual-gno-source-notes.md 2067 bytes
ok: tooling-crew-shortlist.md 2128 bytes
ok: tooling-expansion-plan.md 1506 bytes
ok: tooling-runtime-and-interop.md 2258 bytes
ok: tooling-sdk-and-skills.md 1670 bytes
ok: 2026-12-11-realm-protocol-planning.md 22962 bytes
ok: 2026-12-14-ai-research.md 3369 bytes
ok: 2026-12-14-local-ai-feasibility.md 3651 bytes
ok: 2026-12-14-source-evidence.md 2292 bytes
ok: 2026-12-15-adapters-and-scheduling.md 2004 bytes
ok: 2026-12-15-authorization.md 2253 bytes
ok: 2026-12-15-citations.md 3090 bytes
ok: 2026-12-15-eval-and-review.md 3155 bytes
ok: 2026-12-15-p1-and-eval.md 3482 bytes
ok: 2026-12-15-toolchain-and-composition.md 2405 bytes
ok: 2026-12-15-toolkit.md 3449 bytes
ok: 2026-12-16-application-catalogue.md 2555 bytes
ok: 2026-12-16-container-gate-and-skills.md 5593 bytes
ok: 2026-12-16-devtools-eval-envelope-pod.md 7370 bytes
ok: 2026-12-16-phase0-exit.md 3097 bytes
ok: 2026-12-16-phase4-finance.md 5478 bytes
ok: 2026-12-16-publication.md 6214 bytes
ok: 2026-12-16-review-findings-closed.md 3041 bytes
ok: 2026-12-16-toolkit-graded.md 2960 bytes
ok: 2026-12-16-wider-rubric.md 3424 bytes
ok: 2026-12-17-m1-harness.md 8226 bytes
ok: 2026-12-17-m12-three-authorities.md 4416 bytes
ok: 2026-12-17-m2-job-registry.md 3726 bytes
newest handoff: 2026-12-17-m12-three-authorities.md
ok: 2026-12-17-m12-three-authorities.md carries [## State]
ok: 2026-12-17-m12-three-authorities.md carries [## Next action]
ok: 2026-12-17-m12-three-authorities.md carries [## Open owner decisions]
```

### CL6 — PASS · The README does not still document the superseded single-source Request

*Observed by:* README.md
*Threshold:* zero occurrences of the old argument list
*Ran:* `./absent.sh ../README.md "Request(cur, key, source,"`

```
../README.md: 0 occurrence(s) of [Request(cur, key, source,]
```

### CL7 — PASS · The README's opening claim about authorization matches the realms that shipped

*Observed by:* the README sentence and the fulfiller guard in the evidence realm
*Threshold:* the README does not say every realm lacks authorization while the realm checks one
*Ran:* `./claims.sh readme-auth`

```
README makes no standing claim that every realm lacks authorization
```

### CL8 — PASS · The README's reproducibility claim matches the clean-clone read

*Observed by:* the README sentence and the rebuild read
*Threshold:* the README does not say a clean clone is untested while a clean clone passed every gate
*Ran:* `./claims.sh clean-clone`

```
README's reproducibility claim agrees with the rebuild read
```

### CL9 — PASS · No criteria clause is amended after the code without a date and an explanation

*Observed by:* every *_CRITERIA.md read for amendment markers
*Threshold:* each amendment carries a date and at least 80 characters, and the run reports the count with zero underspecified
*Ran:* `python3 amendments.py`

```
ADAPTER_CRITERIA.md 2026-12-15: quoted as shipped, with one `sources` list of 1 to 3 feeds in place of the single `source` parameter; the allo…
ADAPTER_CRITERIA.md 2026-12-16: the clause is one constant shared by both feeds rather than resolved per feed. Both feeds state a magnitude, t…
AUTH_CRITERIA.md 2026-12-15: the declaration is quoted as shipped. The `key` and `sources` parameters were added by `ADAPTER_CRITERIA` S1/K…
CITATION_CRITERIA.md 2026-12-16: the shipped panics are `source count must be between 1 and 3` for a count outside the range and `duplicate sou…
COMPOSE_CRITERIA.md 2026-12-15: the declaration is quoted as shipped; the `key` and `sources` parameters were added by `ADAPTER_CRITERIA` S1/K…
COMPOSE_CRITERIA.md 2026-12-16: the digest field is the *first* source's digest, because a struct field of varying length cannot be reported w…
COMPOSE_CRITERIA.md 2026-12-16: the reading realm asserts state, the citation count and the first source digest, and the battery compares the…
COMPOSE_CRITERIA.md 2026-12-16: for a `maketx run` realm the recorded address *is* the signer's, because the VM extracts it from the run path…
DELEGATION_CRITERIA.md: 0 amendments
ENVELOPE_POD_CRITERIA.md: 0 amendments
EVAL_CRITERIA.md: 0 amendments
EVIDENCE_CRITERIA.md: 0 amendments
FINANCE_CRITERIA.md 2026-12-17: section B gained the capsule proposal (ledger D35), because the owner chose the manifest-and-envelope binding…
GUARD_CRITERIA.md: 0 amendments
JOB_CRITERIA.md: 0 amendments
LIBS_CRITERIA.md: 0 amendments
LIVE_CHAIN_CRITERIA.md: 0 amendments
PATTERNS_CRITERIA.md 2026-12-17: the starter now ships three shared authorities (ledger D35), so P5's "what happens on a dispute" is no longer…
PROJECTION_CRITERIA.md: 0 amendments
REALM_AI_CRITERIA.md: 0 amendments
REBUILD_CRITERIA.md 2026-12-16: RB5's pattern now requires a private-key header to stand on its own line or carry a key body (`-----BEGIN[A-Z…
SKILLS_CRITERIA.md 2026-12-16: `realm-composition` moved from blocked to written because its blocker was wrong. The table said a two-package…
TOOLKIT_CRITERIA.md: 0 amendments
amendments 12, underspecified 0
```

### CL10 — PASS · The worker is labelled an authorized relay, and no document claims TEE execution

*Observed by:* README.md and TRUST.md, plus a scan of every tracked file for a TEE claim
*Threshold:* both files name the worker an authorized relay and no tracked file claims TEE-backed execution
*Ran:* `./claims.sh relay-label`

```
README: 179:**authorized relay**, not an attested one: its signature proves which key submitted a result, not
TRUST:  91:**authorized relay**: its signature says which key submitted a result, not which
no tracked file claims TEE execution
```

### DM1 — PASS · The demo runs every step it claims — environment, scaffold, four gates with an accepted and a rejected case, the evidence battery, and a bundle from a failure introduced on purpose — and the transcript in the report is generated from it

*Observed by:* eval/collect.py runs demo/run.sh and keeps its output in reads/demo.txt
*Threshold:* the read shows the five step headers, GATES 4/4, CASES 26/26, and a bundle carrying the failing chain case and its reason
*Ran:* `./read.sh demo "===== 5. a rejected case leaves a bundle you can replay" "GATES 4/4" "CASES 26/26" "bundle: "`

```
read reads/demo.txt from artefact 080a1221a17d2d8f885585201bc790cdcd2f32b55456805b1240d5c8cbbddfeb (collected at 42e6711aa08bf33241a27d352bf133caf1b5edd3)
===== 5. a rejected case leaves a bundle you can replay
GATES 4/4
CASES 26/26
replay bundle: /tmp/realm-demo/broken/.realm/bundles/20261217T232450Z-chain.json
```

### CL11 — PASS · The deployment the page claims is the deployment that exists: the chain, the package paths, the heights, the transaction hashes and the jobs run on it come from the broadcast and are committed as a record anyone can look up

*Observed by:* eval/deployments.json read against the page by eval/onyx.py: the transactions and their heights and hashes, the five libraries with a height or a written reason it was not captured, and the job that ran the three authorities
*Threshold:* the read shows ONYX 6/6: every recorded transaction carries a height and a hash, every library is timed or says why it is not, one job ran six transactions from three keys through delegation, countersignature and contest, the first instance's unauthorized-close refusal is still recorded, and the page names the package, the libraries and every hash
*Ran:* `./read.sh onyx "CHECK record PASS" "CHECK page PASS" "CHECK caveat PASS" "CHECK readme PASS" "CHECK job PASS" "CHECK refusal PASS" "ONYX 6/6"`

```
read reads/onyx.txt from artefact 080a1221a17d2d8f885585201bc790cdcd2f32b55456805b1240d5c8cbbddfeb (collected at 42e6711aa08bf33241a27d352bf133caf1b5edd3)
CHECK record PASS: onyx-1 gno.land/r/g10u86pxes0h8h5mvxxjykxl0cl0nf3qnvwg5cmr/agreement_v2 in 2 transactions: 1934074, 1934084, with 5 libraries referenced
CHECK page PASS: the page names the package, the libraries and every transaction hash
CHECK caveat PASS: the page no longer says it is undeployed
CHECK readme PASS: the README names the deployed package path
CHECK job PASS: job 1 ran six transactions from 3 keys: the delegate reported, the countersignature decided, the contest closed as 'dismissed'
CHECK refusal PASS: an address that was not the named fulfiller was refused on chain with "unauthorized fulfiller"
ONYX 6/6
```

### DM2 — PASS · The demo is recorded, and the recording is the run's own output rather than an animation drawn from the transcript

*Observed by:* eval/record_demo.py drives demo/run.sh in a terminal at a fixed size and captures the pane as it prints; eval/recording.py checks the file the README links and says plainly that no check here can watch it
*Threshold:* the read shows RECORDING 4/4: an mp4 of at least twenty seconds and fifty kilobytes with more than a hundred encoded frames, a poster still taken from it, and a README that links both
*Ran:* `./read.sh recording "CHECK video PASS" "CHECK frames PASS" "CHECK poster PASS" "CHECK linked PASS" "RECORDING 4/4"`

```
read reads/recording.txt from artefact 080a1221a17d2d8f885585201bc790cdcd2f32b55456805b1240d5c8cbbddfeb (collected at 42e6711aa08bf33241a27d352bf133caf1b5edd3)
CHECK video PASS: demo/demo.mp4 is 224 KB and 32.1s long (mvhd)
CHECK frames PASS: 321 encoded frames, and the digest matches the file
CHECK poster PASS: demo/demo.poster.png is 97 KB
CHECK linked PASS: the README links demo/demo.mp4 and eval/record_demo.py can reproduce it
RECORDING 4/4
```

### CL12 — PASS · realm verify prints the three digests and says which the chain records and which it cannot check

*Observed by:* the manifest digest is the digest of the capsule bytes, the policy digest is the model policy's, the envelope digest is the canonical envelope's, and the report names the policy as not recorded on chain
*Threshold:* VerifyTests passes, including the envelope-from-another-manifest refusal and the no-model capsule reading a null policy
*Ran:* `./read.sh unit "# exit: 0" "test_the_three_digests_and_what_each_binds"`

```
read reads/unit.txt from artefact 080a1221a17d2d8f885585201bc790cdcd2f32b55456805b1240d5c8cbbddfeb (collected at 42e6711aa08bf33241a27d352bf133caf1b5edd3)
# exit: 0
test_the_three_digests_and_what_each_binds (test_toolkit.VerifyTests.test_the_three_digests_and_what_each_binds) ... ok
```

### CL13 — PASS · One graded line stales every criterion that resolves a collected read, and the README quotes the measured numbers

*Observed by:* two grades of one clone at the same commit with one line appended between them, compared with the README sentence and the criteria whose checks resolve a read
*Threshold:* every read-dependent criterion fails and the score falls below 25; the README quotes the same read-dependent count, criterion total and score after the move
*Ran:* `./read.sh stale "READ-DEPENDENT" "STALE" "SCORE" && python3 stale.py --check-readme`

```
read reads/stale.txt from artefact 080a1221a17d2d8f885585201bc790cdcd2f32b55456805b1240d5c8cbbddfeb (collected at 42e6711aa08bf33241a27d352bf133caf1b5edd3)
READ-DEPENDENT 109 of 137 criteria resolve a collected read
STALE 109 of 109 read-dependent criteria failed after the move
SCORE 99.07 -> 18.09
read: READ-DEPENDENT 109 of 137; SCORE 99.07 -> 18.09
README quotes: 109 of the 137 criteria
README quotes: falls to **18.09**
```

## toolkit

### TK1 — PASS · The toolkit's own suite passes, covering capsule validation and replay's four outcomes

*Observed by:* the toolkit tests inside the collected unit run
*Threshold:* the named tests appear and the suite exits 0
*Ran:* `./read.sh unit "# exit: 0" "test_the_shipped_manifest_is_valid" "test_transaction_authority_is_refused" "test_drifted_sources_exit_three"`

```
read reads/unit.txt from artefact 080a1221a17d2d8f885585201bc790cdcd2f32b55456805b1240d5c8cbbddfeb (collected at 42e6711aa08bf33241a27d352bf133caf1b5edd3)
# exit: 0
test_the_shipped_manifest_is_valid (test_toolkit.CapsuleTests.test_the_shipped_manifest_is_valid) ... ok
test_transaction_authority_is_refused (test_toolkit.CapsuleTests.test_transaction_authority_is_refused) ... ok
test_drifted_sources_exit_three (test_toolkit.ReplayTests.test_drifted_sources_exit_three) ... ok
```

### TK2 — PASS · A newcomer scaffolds a project with the shipped CLI and its own tests reach GATES 4/4

*Observed by:* two scratch projects built from bin/realm in a temporary directory, the second named with a hyphen
*Threshold:* both print every gate PASS and GATES 4/4, so a package name that needs an underscore cannot pass as a directory name
*Ran:* `./toolkit.sh starter`

```
GATE format  PASS (exit 0, 0.05s)
GATE lint    PASS (exit 0, 1.7s)
GATE unit    PASS (exit 0, 1.42s)
GATE chain   PASS (exit 0, 4.56s)
GATES 4/4
GATE format  PASS (exit 0, 0.05s)
GATE lint    PASS (exit 0, 1.69s)
GATE unit    PASS (exit 0, 1.44s)
GATE chain   PASS (exit 0, 5.06s)
GATES 4/4
two scaffolded projects, the second named service-agreement, each reached GATES 4/4
```

### TK3 — PASS · The doctor tells a missing toolchain apart from a missing project, and says which to fix

*Observed by:* realm doctor inside a scaffolded project, then with an empty REALM_HOME
*Threshold:* exit 0 with the toolchain present, exit 3 naming 'not provisioned' without it
*Ran:* `./toolkit.sh doctor`

```
ok   gno version     gno version: v1.9.0
ok   port free       127.0.0.1:36658
FAIL toolchain       not provisioned at /tmp/realm-toolkit-oQu87D/empty-home/toolchain/gno-v1.9.0
doctor: exit 0 with the toolchain, exit 3 without it
```

### TK4 — PASS · A capsule manifest is validated: the starter is accepted and transaction authority is refused

*Observed by:* realm capsule validate on the shipped manifest and on a tampered copy
*Threshold:* the starter validates with ok true and the tampered copy is refused naming transaction authority
*Ran:* `./toolkit.sh capsule`

```
"ok": true,
  "note": "a valid manifest is not an authorization: nothing was installed or run"
{
  "ok": false,
  "manifest": "/tmp/realm-toolkit-9kQw9J/tampered.json",
  "problems": [
    "a capsule may not hold transaction authority (capabilities.chain.transaction_authority=True)"
  ]
}
capsule validate: the starter accepted, transaction authority refused
```

### TK5 — PASS · Every command a skill tells a reader to run is a command the CLI has

*Observed by:* the backticked and fenced invocations in each skills/*/SKILL.md against realm/cli.py
*Threshold:* every verb resolves to a subcommand and the run reports zero unsupported
*Ran:* `python3 skills_check.py`

```
cli commands: await, bind, capsule, dev, doctor, envelope, eval, init, job, new, patterns, pod, replay, run, test, validate
agent-capsules: realm capsule validate ok
agent-permissions: realm capsule validate ok
authorized-relay: names no command, nothing to check
financial-invariants: names no command, nothing to check
json-projection: names no command, nothing to check
keeper-scheduling: names no command, nothing to check
long-running-jobs: names no command, nothing to check
pod-operations: realm dev ok
realm-composition: names no command, nothing to check
realm-eval: realm eval ok
realm-eval: realm eval init ok
realm-eval: realm eval run ok
realm-jobs: names no command, nothing to check
typed-decisions: names no command, nothing to check
skill commands 6, unsupported 0
```

### TK6 — PASS · The pattern catalogue lists every application, shows one in full, and refuses an unknown key

*Observed by:* realm patterns, then realm patterns show on the review workflow, then a bad key
*Threshold:* the list names five patterns, the show prints the clause and the decisions, and the unknown key exits 2
*Ran:* `../bin/realm patterns | grep -c '^  [a-z]' && ../bin/realm patterns show review-workflow | grep -q 'the application must still decide' && { ../bin/realm patterns no-such-pattern; [ $? -eq 2 ]; }`

```
5
unknown pattern 'no-such-pattern'; known patterns: agreement, milestone-payout, treasury, fact-dashboard, review-workflow
```

### TK7 — PASS · Every pattern in the catalogue scaffolds a project that passes its own four gates

*Observed by:* the toolkit gate scaffolding all five patterns in a scratch directory
*Threshold:* each prints GATES 4/4 and the run ends PATTERNS 5/5
*Ran:* `./toolkit.sh patterns`

```
catalogue: agreement milestone-payout treasury fact-dashboard review-workflow 
agreement: GATES 4/4
milestone-payout: GATES 4/4
treasury: GATES 4/4
fact-dashboard: GATES 4/4
review-workflow: GATES 4/4
PATTERNS 5/5
```

### TK8 — PASS · The eval command hands a scaffolded project 85.00 and an empty one 0.00, and refuses a rubric it cannot run

*Observed by:* the toolkit gate scaffolding a project, running its rubric strictly, then an empty directory and a rubric with no groups
*Threshold:* the scaffolded project reads 85.00 with one needs-human and strict exits 1; the empty project reads 0.00 with no passes and exits 1; the malformed rubric exits 2
*Ran:* `./toolkit.sh eval`

```
EVAL 4/4
```

### TK9 — PASS · The rubric runner's own rules are tested: a silent check cannot pass, a stale read does not leak, and an unanswered criterion scores nothing

*Observed by:* the named eval harness tests inside the collected unit run
*Threshold:* the named tests appear and the suite exits 0
*Ran:* `./read.sh unit "# exit: 0" "test_a_silent_check_cannot_pass_and_stale_reads_do_not_leak" "test_an_empty_project_scores_zero" "test_strict_makes_an_unanswered_criterion_fail_the_run"`

```
read reads/unit.txt from artefact 080a1221a17d2d8f885585201bc790cdcd2f32b55456805b1240d5c8cbbddfeb (collected at 42e6711aa08bf33241a27d352bf133caf1b5edd3)
# exit: 0
test_a_silent_check_cannot_pass_and_stale_reads_do_not_leak (test_toolkit.EvalHarnessTests.test_a_silent_check_cannot_pass_and_stale_reads_do_not_leak) ... ok
test_an_empty_project_scores_zero (test_toolkit.EvalHarnessTests.test_an_empty_project_scores_zero) ... ok
test_strict_makes_an_unanswered_criterion_fail_the_run (test_toolkit.EvalHarnessTests.test_strict_makes_an_unanswered_criterion_fail_the_run) ... ok
```

### TK10 — PASS · A Job Envelope is canonical, validates against the capsule that would run it, and refuses an unpermitted action and an expired deadline

*Observed by:* the toolkit gate building the same invocation twice, validating it, then attempting an action the capsule does not permit and an invocation whose deadline has passed
*Threshold:* the two files are byte-identical and validate; the unpermitted action exits 2 naming it; the expired invocation exits 2 naming the deadline and starts no process; the gate prints ENVELOPE 4/4
*Ran:* `./toolkit.sh envelope`

```
the same invocation is the same bytes, and it validates against its capsule
an action the capsule does not permit is refused by name
an expired invocation is refused before any process starts
ENVELOPE 4/4
```

### TK11 — PASS · The pod derives its verdict from the worker's exit and its own limits, and says what isolation it does not enforce

*Observed by:* the toolkit gate running four workers: one that passes, one that claims success and exits 1, one that overruns its wall clock, one that overruns the output cap
*Threshold:* verdicts read pass, fail, blocked, truncated respectively, with the envelope digest in every result and the not-enforced list in the result; the gate prints POD 4/4
*Ran:* `./toolkit.sh pod`

```
pass: pass
a worker that exits 0 reads pass with the envelope digest recorded
fail: fail despite the worker claiming verdict: pass
a worker that says it passed and exits 1 reads fail
blocked: the worker exceeded 0.5s and was stopped
a worker past its wall-clock limit reads blocked, not failed
truncated: {'bytes': 5000, 'kept': 1024, 'truncated': True}
output past the cap is truncated and the record says so
POD 4/4
```

### TK12 — PASS · Every skill's examples run to their declared exit code, and the lines a skill quotes are lines its examples printed

*Observed by:* the collected skills run: each skills/*/examples/*.sh with its '# expect: N', then every fenced quote in that skill's SKILL.md read against the captured output
*Threshold:* each script exits the code it declares, prints something, and no quoted line is absent from the run; the gate prints SKILLS n/n with zero disagreements
*Ran:* `./read.sh skills "SKILLS 12/12" "long-running-jobs: examples and quotes agree" "financial-invariants: examples and quotes agree"`

```
read reads/skills.txt from artefact 080a1221a17d2d8f885585201bc790cdcd2f32b55456805b1240d5c8cbbddfeb (collected at 42e6711aa08bf33241a27d352bf133caf1b5edd3)
SKILLS 12/12
long-running-jobs: examples and quotes agree
financial-invariants: examples and quotes agree
```

### TK13 — PASS · The JSON selector names every outcome, carries the input digest, and answers the same bytes the same way from anywhere

*Observed by:* the toolkit gate projecting found, missing, null, an invalid path, invalid JSON and an oversized document, then the same file from two directories
*Threshold:* each case exits its defined code with an input digest, the two directories agree byte for byte, and the gate prints PROJECTION 6/6 or more
*Ran:* `./toolkit.sh project`

```
found exit 0 with its digest
  missing exit 1 with its digest
  null exit 1 with its digest
  invalid_path exit 2 with its digest
  invalid_json exit 2 with its digest
  oversized exit 2 with its digest
  determinism: the same bytes gave the same answer from two directories
PROJECTION 6/6
```

### TK14 — PASS · The runner's own rules have a read: a silent check cannot pass, a timed-out check leaves nothing running, and a malformed rubric is refused

*Observed by:* eval/runner_contract.py driving run.py over throwaway criteria sets, with no chain and no network
*Threshold:* every case prints PASS, the timeout case reports its child no longer holding the port, and the run ends RUNNER 7/7 with exit 0
*Ran:* `./read.sh runner-contract "# exit: 0" "RUNNER 7/7" "case silent-pass    PASS" "child still holding port" "a fail cannot be adjudicated" "exit 3, void True"`

```
read reads/runner-contract.txt from artefact 080a1221a17d2d8f885585201bc790cdcd2f32b55456805b1240d5c8cbbddfeb (collected at 42e6711aa08bf33241a27d352bf133caf1b5edd3)
# exit: 0
RUNNER 7/7
case silent-pass    PASS  exit 1, [('C1', 'fail')], reason: pass refused: the check produced no read, an
case timeout        PASS  verdict blocked, child still holding port 37469: False
case adjudication   PASS  blocked -> pass applied ['C1']; fail refused: a fail cannot be adjudicated; only needs-human
case health-gate    PASS  exit 3, void True, reason: health gate failed: the check exited 1 — python 3.11
```

### TK15 — PASS · A scaffolded project deploys to a chain that already exists: the libraries its realm imports, then the realm, each followed by a read that the chain answers for the package

*Observed by:* eval/deploy.py scaffolds a project, plans the deploy, checks that a plan signs nothing, checks that the mainnet path refuses without REALM_MAINNET_OK, then broadcasts three addpkg transactions to a local node and reads the deployed realm's own view
*Threshold:* the read shows plan, dry-run, libs, no-key, broadcast and render PASS and DEPLOY 6/6, and the refusal names REALM_MAINNET_OK
*Ran:* `./read.sh deploy "CASE plan PASS" "CASE dry-run PASS" "CASE no-key PASS" "CASE broadcast PASS" "CASE libs PASS" "CASE render PASS" "DEPLOY 6/6" "REALM_MAINNET_OK"`

```
read reads/deploy.txt from artefact 080a1221a17d2d8f885585201bc790cdcd2f32b55456805b1240d5c8cbbddfeb (collected at 42e6711aa08bf33241a27d352bf133caf1b5edd3)
CASE plan PASS: order approvals -> disputes -> evidence -> grants -> schedule -> agreement, estimate 3654000ugnot
CASE dry-run PASS: no transactions, 6 commands printed, stage kept
CASE no-key PASS: a mainnet broadcast needs REALM_MAINNET_OK=1 in the environment; the deploy path is exercised on the testnet f
CASE broadcast PASS: heights 5, 7, 9, 11, 13, 15 -> approvals, disputes, evidence, grants, schedule, agreement
CASE libs PASS: one step; the realm imports gno.land/p/g1xwknq906p2e4dzghd9t642ckuhf7p0s7w396vn/... which a republication reuses
CASE render PASS: the deployed realm answered height: 0 data: id=0 state= clause=Accept the report if the measured value is at most 100. accepted=
DEPLOY 6/6
CASE no-key PASS: a mainnet broadcast needs REALM_MAINNET_OK=1 in the environment; the deploy path is exercised on the testnet f
```

## finance

### L1 — PASS · Every balance equals the sum of the journal, and a drifted balance is refused

*Observed by:* the named test runs and the ledger refuses to agree with a balance the journal does not support; read from the collected ledger test run
*Threshold:* the balances after a deposit, a withdrawal and a transfer are 45 and 30, supply is 75, and Audit walks 4 entries
*Ran:* `./read.sh ledger "# exit: 0" "--- PASS: TestBalancesEqualTheJournalAfterEveryPosting"`

```
read reads/ledger.txt from artefact 080a1221a17d2d8f885585201bc790cdcd2f32b55456805b1240d5c8cbbddfeb (collected at 42e6711aa08bf33241a27d352bf133caf1b5edd3)
# exit: 0
--- PASS: TestBalancesEqualTheJournalAfterEveryPosting (0.00s)
```

### L2 — PASS · A posting applied twice posts once

*Observed by:* a reused posting key is refused and the journal does not grow; read from the collected ledger test run
*Threshold:* the abort names duplicate key, the journal length is unchanged, and the balance stays 10
*Ran:* `./read.sh ledger "# exit: 0" "--- PASS: TestDuplicateKeyIsRefused"`

```
read reads/ledger.txt from artefact 080a1221a17d2d8f885585201bc790cdcd2f32b55456805b1240d5c8cbbddfeb (collected at 42e6711aa08bf33241a27d352bf133caf1b5edd3)
# exit: 0
--- PASS: TestDuplicateKeyIsRefused (0.00s)
```

### L3 — PASS · A transfer with insufficient balance moves nothing

*Observed by:* the refused transfer leaves both balances and the journal length unchanged; read from the collected ledger test run
*Threshold:* the abort names insufficient balance and neither side of the transfer moved
*Ran:* `./read.sh ledger "# exit: 0" "--- PASS: TestTransferRefusesInsufficientBalance"`

```
read reads/ledger.txt from artefact 080a1221a17d2d8f885585201bc790cdcd2f32b55456805b1240d5c8cbbddfeb (collected at 42e6711aa08bf33241a27d352bf133caf1b5edd3)
# exit: 0
--- PASS: TestTransferRefusesInsufficientBalance (0.00s)
```

### L4 — PASS · A balance cannot go below zero

*Observed by:* an overdraw is refused and the balance is untouched; read from the collected ledger test run
*Threshold:* the abort names insufficient balance and the balance stays 4
*Ran:* `./read.sh ledger "# exit: 0" "--- PASS: TestWithdrawCannotGoNegative"`

```
read reads/ledger.txt from artefact 080a1221a17d2d8f885585201bc790cdcd2f32b55456805b1240d5c8cbbddfeb (collected at 42e6711aa08bf33241a27d352bf133caf1b5edd3)
# exit: 0
--- PASS: TestWithdrawCannotGoNegative (0.00s)
```

### L5 — PASS · Only the account's controller can move it

*Observed by:* a stranger's deposit, an attempt to take the account over, and a deposit to an unopened account each fail with their own reason; read from the collected ledger test run
*Threshold:* the aborts name caller does not control the account, account is controlled by another address, and unknown account
*Ran:* `./read.sh ledger "# exit: 0" "--- PASS: TestOnlyTheControllerCanMoveAnAccount"`

```
read reads/ledger.txt from artefact 080a1221a17d2d8f885585201bc790cdcd2f32b55456805b1240d5c8cbbddfeb (collected at 42e6711aa08bf33241a27d352bf133caf1b5edd3)
# exit: 0
--- PASS: TestOnlyTheControllerCanMoveAnAccount (0.00s)
```

### L6 — PASS · The account view shows the journal behind the balance

*Observed by:* the account view prints the balance and each entry, and an unknown account reads as not found; read from the collected ledger test run
*Threshold:* the view contains balance=75 and the two entry rows, and account not found: t6-nothing
*Ran:* `./read.sh ledger "# exit: 0" "--- PASS: TestRenderShowsTotalsAndOneAccountsJournal"`

```
read reads/ledger.txt from artefact 080a1221a17d2d8f885585201bc790cdcd2f32b55456805b1240d5c8cbbddfeb (collected at 42e6711aa08bf33241a27d352bf133caf1b5edd3)
# exit: 0
--- PASS: TestRenderShowsTotalsAndOneAccountsJournal (0.00s)
```

### L7 — PASS · A memo cannot forge a row in the rendered journal

*Observed by:* a memo carrying a pipe or a newline is refused before it is posted; read from the collected ledger test run
*Threshold:* both attempts abort with memo not allowed and the balance stays 0
*Ran:* `./read.sh ledger "# exit: 0" "--- PASS: TestMemoCannotForgeARow"`

```
read reads/ledger.txt from artefact 080a1221a17d2d8f885585201bc790cdcd2f32b55456805b1240d5c8cbbddfeb (collected at 42e6711aa08bf33241a27d352bf133caf1b5edd3)
# exit: 0
--- PASS: TestMemoCannotForgeARow (0.00s)
```

### FA1 — PASS · A payout request is a job with a named payee, an amount, an idempotency key and a deadline, and a repeat makes one payment rather than two

*Observed by:* the payout tests in the ledger package: the record carries the promise, the repeat returns the first id, and the same key carrying a different amount is refused
*Threshold:* TestP3, TestP4 and TestP5 pass, and P4 asserts the payment count rose by one across two identical requests
*Ran:* `./read.sh ledger "--- PASS: TestP3RequestRecordsWhatWasPromised" "--- PASS: TestP4RepeatReturnsTheSameJobAndCreatesOne" "--- PASS: TestP5ReusedKeyForADifferentAmountIsRefused"`

```
read reads/ledger.txt from artefact 080a1221a17d2d8f885585201bc790cdcd2f32b55456805b1240d5c8cbbddfeb (collected at 42e6711aa08bf33241a27d352bf133caf1b5edd3)
--- PASS: TestP3RequestRecordsWhatWasPromised (0.00s)
--- PASS: TestP4RepeatReturnsTheSameJobAndCreatesOne (0.00s)
--- PASS: TestP5ReusedKeyForADifferentAmountIsRefused (0.00s)
```

### FA2 — PASS · A double submission settles once: one pair of journal legs, and the second attempt is a named refusal

*Observed by:* the settlement test and the double-submission test print their verdicts from the collected ledger read
*Threshold:* TestP8 and TestP9 pass; P9 asserts the payee moved by the amount once and the journal holds two legs
*Ran:* `./read.sh ledger "--- PASS: TestP8SettlementPostsOnePairAndPays" "--- PASS: TestP9DoubleSubmissionSettlesOnce"`

```
read reads/ledger.txt from artefact 080a1221a17d2d8f885585201bc790cdcd2f32b55456805b1240d5c8cbbddfeb (collected at 42e6711aa08bf33241a27d352bf133caf1b5edd3)
--- PASS: TestP8SettlementPostsOnePairAndPays (0.00s)
--- PASS: TestP9DoubleSubmissionSettlesOnce (0.00s)
```

### FA3 — PASS · A payment after its deadline is refused, and its state reads expired rather than paid

*Observed by:* the late-payment test: a settlement past the deadline aborts with 'deadline passed', the expiry is recorded, and a second attempt is refused because the payment is no longer pending
*Threshold:* TestP10 passes, leaves no journal legs, and the payee balance is unchanged
*Ran:* `./read.sh ledger "--- PASS: TestP10LatePaymentIsExpiredNotPaid"`

```
read reads/ledger.txt from artefact 080a1221a17d2d8f885585201bc790cdcd2f32b55456805b1240d5c8cbbddfeb (collected at 42e6711aa08bf33241a27d352bf133caf1b5edd3)
--- PASS: TestP10LatePaymentIsExpiredNotPaid (0.00s)
```

### FA4 — PASS · A payout by an address that is not the authorized payer is refused, and the refusal names the missing authority

*Observed by:* the authorization test, the stranger's request, and a settle attempted by someone who is not the payee, each with its own message
*Threshold:* TestP1, TestP2 and TestP7 pass; the messages are 'payer is already authorized', 'caller is not the authorized payer' and 'caller is not the payee'
*Ran:* `./read.sh ledger "--- PASS: TestP1PayerIsAuthorizedOnce" "--- PASS: TestP2StrangerCannotRequestAPayout" "--- PASS: TestP7OnlyThePayeeSettles"`

```
read reads/ledger.txt from artefact 080a1221a17d2d8f885585201bc790cdcd2f32b55456805b1240d5c8cbbddfeb (collected at 42e6711aa08bf33241a27d352bf133caf1b5edd3)
--- PASS: TestP1PayerIsAuthorizedOnce (0.00s)
--- PASS: TestP2StrangerCannotRequestAPayout (0.00s)
--- PASS: TestP7OnlyThePayeeSettles (0.00s)
```

### FA5 — PASS · Reconciliation answers which journal entries settled a payment, and whether every settled payment appears exactly once

*Observed by:* the reconciliation test prints the ledger-wide line from the collected read: payments, paid, legs and unpaired
*Threshold:* the printed line carries 'reconcile payments=' and 'unpaired=0', and the test asserts three new payments, two settled, four legs
*Ran:* `./read.sh ledger "reconcile payments=" "unpaired=0"`

```
read reads/ledger.txt from artefact 080a1221a17d2d8f885585201bc790cdcd2f32b55456805b1240d5c8cbbddfeb (collected at 42e6711aa08bf33241a27d352bf133caf1b5edd3)
reconcile payments=12 paid=4 legs=8 unpaired=0
reconcile payments=12 paid=4 legs=8 unpaired=0
```

### FB1 — PASS · An escrow commits money that nobody may spend, and releases it only when the evidence job it names came back fulfilled

*Observed by:* the escrow tests commit from a funded account, refuse a release while the evidence is pending, and release once it is fulfilled
*Threshold:* TestE1, TestE2 and TestE3 pass: the payer moves once, the payee moves only on fulfilled evidence, and a second release is refused
*Ran:* `./read.sh ledger "--- PASS: TestE1CommitMovesMoneyIntoTheEscrow" "--- PASS: TestE2ReleaseRefusesWhileTheEvidenceIsPending" "--- PASS: TestE3ReleaseOnFulfilledEvidencePaysOnce"`

```
read reads/ledger.txt from artefact 080a1221a17d2d8f885585201bc790cdcd2f32b55456805b1240d5c8cbbddfeb (collected at 42e6711aa08bf33241a27d352bf133caf1b5edd3)
--- PASS: TestE1CommitMovesMoneyIntoTheEscrow (0.00s)
--- PASS: TestE2ReleaseRefusesWhileTheEvidenceIsPending (0.00s)
--- PASS: TestE3ReleaseOnFulfilledEvidencePaysOnce (0.00s)
```

### FB2 — PASS · A dispute is opened by a party and settled only by the recorded reviewer

*Observed by:* a stranger's dispute is refused; the payee's dispute moves the escrow to disputed; the payer's attempt to settle it is refused and the reviewer's is not
*Threshold:* TestE4 and TestE5 pass with 'caller is not a party to the escrow' and 'caller is not the recorded reviewer'
*Ran:* `./read.sh ledger "--- PASS: TestE4StrangerCannotDispute" "--- PASS: TestE5OnlyTheRecordedReviewerSettlesADispute"`

```
read reads/ledger.txt from artefact 080a1221a17d2d8f885585201bc790cdcd2f32b55456805b1240d5c8cbbddfeb (collected at 42e6711aa08bf33241a27d352bf133caf1b5edd3)
--- PASS: TestE4StrangerCannotDispute (0.00s)
--- PASS: TestE5OnlyTheRecordedReviewerSettlesADispute (0.00s)
```

### FB3 — PASS · Reclaim is refused before the deadline and returns the money to the payer after it, and a reclaimed escrow cannot be released

*Observed by:* the escrow test reclaims at the deadline and one block later, then re-reads the state and the payer's balance
*Threshold:* TestE6 passes with 'escrow has not timed out' then 'escrow was reclaimed'
*Ran:* `./read.sh ledger "--- PASS: TestE6ReclaimNeedsTheDeadlineAndReturnsToThePayer"`

```
read reads/ledger.txt from artefact 080a1221a17d2d8f885585201bc790cdcd2f32b55456805b1240d5c8cbbddfeb (collected at 42e6711aa08bf33241a27d352bf133caf1b5edd3)
--- PASS: TestE6ReclaimNeedsTheDeadlineAndReturnsToThePayer (0.00s)
```

### FB4 — PASS · A proposal moves nothing until an approver approves it, a revoked approval cannot settle, and a proposal beyond the budget is refused before approval is sought

*Observed by:* the treasury tests propose under and over a budget, approve from an approver and a stranger, revoke, and settle
*Threshold:* TestT1 to TestT6 pass: 'over budget', 'caller is not an approver', 'approval was revoked', 'proposal is not approved', and one settlement
*Ran:* `./read.sh ledger "--- PASS: TestT1BudgetRefusesBeforeApprovalIsSought" "--- PASS: TestT2OnlyAnApproverApproves" "--- PASS: TestT3ApprovedProposalSettlesOnce" "--- PASS: TestT4RevokedApprovalCannotSettle"`

```
read reads/ledger.txt from artefact 080a1221a17d2d8f885585201bc790cdcd2f32b55456805b1240d5c8cbbddfeb (collected at 42e6711aa08bf33241a27d352bf133caf1b5edd3)
--- PASS: TestT1BudgetRefusesBeforeApprovalIsSought (0.00s)
--- PASS: TestT2OnlyAnApproverApproves (0.00s)
--- PASS: TestT3ApprovedProposalSettlesOnce (0.00s)
--- PASS: TestT4RevokedApprovalCannotSettle (0.00s)
```

### FB5 — PASS · The failure battery prints FINANCE 6/6 over double spend, replay, late evidence, unauthorized approver, operations while paused and self-transfer, and the financial-invariants skill runs it

*Observed by:* the battery runs alone as its own collected read and prints its tally; the skill's example runs the same test through the skills gate
*Threshold:* reads/finance-battery.txt carries 'FINANCE 6/6' from a run of the battery alone; the skill's example that runs the same test is covered by TK12's collected skills run, not claimed here
*Ran:* `./read.sh finance-battery "FINANCE 6/6"`

```
read reads/finance-battery.txt from artefact 080a1221a17d2d8f885585201bc790cdcd2f32b55456805b1240d5c8cbbddfeb (collected at 42e6711aa08bf33241a27d352bf133caf1b5edd3)
FINANCE 6/6
```

### FB6 — PASS · A capsule can propose a payment, the proposal records the manifest and the envelope, and it still needs a person to approve and the payer to settle

*Observed by:* ProposeFromCapsule records two digests, lands in proposed, moves no balance, and refuses to be approved by a stranger before the approver and the payer act
*Threshold:* TestT9ACapsuleProposesAndAPersonApproves passes with ProposalDigests reading both digests before and after settlement
*Ran:* `./read.sh ledger "--- PASS: TestT9ACapsuleProposesAndAPersonApproves"`

```
read reads/ledger.txt from artefact 080a1221a17d2d8f885585201bc790cdcd2f32b55456805b1240d5c8cbbddfeb (collected at 42e6711aa08bf33241a27d352bf133caf1b5edd3)
--- PASS: TestT9ACapsuleProposesAndAPersonApproves (0.00s)
```

### FB7 — PASS · A capsule proposal refuses a malformed digest and a replayed envelope, and a proposal without a capsule says so rather than pretending

*Observed by:* a digest that is not sha256: and 64 hex characters is refused by name, one envelope proposes one payment, and ProposalDigests answers none for a plain proposal
*Threshold:* TestT10ACapsuleProposalRefusesWhatItCannotMean passes
*Ran:* `./read.sh ledger "--- PASS: TestT10ACapsuleProposalRefusesWhatItCannotMean"`

```
read reads/ledger.txt from artefact 080a1221a17d2d8f885585201bc790cdcd2f32b55456805b1240d5c8cbbddfeb (collected at 42e6711aa08bf33241a27d352bf133caf1b5edd3)
--- PASS: TestT10ACapsuleProposalRefusesWhatItCannotMean (0.00s)
```

## realm-job

### RJ1 — PASS · A request records who asked, in which capacity, and by when; a request that cannot complete is refused before it exists

*Observed by:* the registry's own tests create jobs for two requesters and two kinds, and refuse a deadline that has already passed and a request with no fulfiller; read from the collected registry test run
*Threshold:* ids increase from 1, requester and kind read back as given, and a refused request leaves the registry empty
*Ran:* `./read.sh jobs "# exit: 0" "--- PASS: TestJ1RequestRecordsRequesterAndReturnsNewID" "--- PASS: TestJ2UnknownDeadlineIsRefused" "--- PASS: TestJ3RequesterKindIsRecordedNotInferred"`

```
read reads/jobs.txt from artefact 080a1221a17d2d8f885585201bc790cdcd2f32b55456805b1240d5c8cbbddfeb (collected at 42e6711aa08bf33241a27d352bf133caf1b5edd3)
# exit: 0
--- PASS: TestJ1RequestRecordsRequesterAndReturnsNewID (0.00s)
--- PASS: TestJ2UnknownDeadlineIsRefused (0.00s)
--- PASS: TestJ3RequesterKindIsRecordedNotInferred (0.00s)
```

### RJ2 — PASS · The idempotency key is scoped to its requester, and a key reused for different terms is reported rather than silently accepted

*Observed by:* the same key twice from one requester creates one job, the same key from another requester creates a second, reuse with a different fulfiller is reported, and an illegal key is refused
*Threshold:* one job after the retry, a second job for the other requester, reuse reported only for the differing terms, and the abort names invalid idempotency key
*Ran:* `./read.sh jobs "# exit: 0" "--- PASS: TestJ4IdempotencyKeyIsScopedToTheRequester"`

```
read reads/jobs.txt from artefact 080a1221a17d2d8f885585201bc790cdcd2f32b55456805b1240d5c8cbbddfeb (collected at 42e6711aa08bf33241a27d352bf133caf1b5edd3)
# exit: 0
--- PASS: TestJ4IdempotencyKeyIsScopedToTheRequester (0.00s)
```

### RJ3 — PASS · Only the named fulfiller may fulfil, and authority is checked before state so a stranger learns nothing by probing

*Observed by:* a stranger is refused on a pending job and on a fulfilled one, with the same message; the refused job does not move
*Threshold:* both aborts read unauthorized fulfiller and the state stays pending
*Ran:* `./read.sh jobs "# exit: 0" "--- PASS: TestJ6OnlyTheNamedFulfillerMayFulfil" "--- PASS: TestJ16AuthorityIsCheckedBeforeState"`

```
read reads/jobs.txt from artefact 080a1221a17d2d8f885585201bc790cdcd2f32b55456805b1240d5c8cbbddfeb (collected at 42e6711aa08bf33241a27d352bf133caf1b5edd3)
# exit: 0
--- PASS: TestJ6OnlyTheNamedFulfillerMayFulfil (0.00s)
--- PASS: TestJ16AuthorityIsCheckedBeforeState (0.00s)
```

### RJ4 — PASS · A job is fulfilled once, and the payload is stored opaquely and read back whole

*Observed by:* a second fulfil is refused without overwriting the first payload; a digest the registry cannot interpret is stored and returned; a job reads back complete
*Threshold:* the second fulfil aborts with job is not pending, the digest survives verbatim, and every recorded field reads back
*Ran:* `./read.sh jobs "# exit: 0" "--- PASS: TestJ7AJobIsFulfilledOnce" "--- PASS: TestJ10ThePayloadDigestIsOpaqueAndReturned" "--- PASS: TestJ14OneJobReadsBackWhole"`

```
read reads/jobs.txt from artefact 080a1221a17d2d8f885585201bc790cdcd2f32b55456805b1240d5c8cbbddfeb (collected at 42e6711aa08bf33241a27d352bf133caf1b5edd3)
# exit: 0
--- PASS: TestJ7AJobIsFulfilledOnce (0.00s)
--- PASS: TestJ10ThePayloadDigestIsOpaqueAndReturned (0.00s)
--- PASS: TestJ14OneJobReadsBackWhole (0.00s)
```

### RJ5 — PASS · A late fulfil is refused, and a terminal job refuses every mutation

*Observed by:* a fulfil past the deadline aborts and leaves the job pending; cancelled, expired and fulfilled jobs each refuse a further fulfil
*Threshold:* the aborts read deadline passed and job is not pending, and no terminal state moves
*Ran:* `./read.sh jobs "# exit: 0" "--- PASS: TestJ8AFulfilAfterTheDeadlineIsRefused" "--- PASS: TestJ9AFulfilOfATerminalJobNamesItsState" "--- PASS: TestJ13TerminalStatesDoNotTransition"`

```
read reads/jobs.txt from artefact 080a1221a17d2d8f885585201bc790cdcd2f32b55456805b1240d5c8cbbddfeb (collected at 42e6711aa08bf33241a27d352bf133caf1b5edd3)
# exit: 0
--- PASS: TestJ8AFulfilAfterTheDeadlineIsRefused (0.00s)
--- PASS: TestJ9AFulfilOfATerminalJobNamesItsState (0.00s)
--- PASS: TestJ13TerminalStatesDoNotTransition (0.00s)
```

### RJ6 — PASS · Cancel is the requester's and only on a pending job; expiry needs the deadline to have passed

*Observed by:* another address is refused the cancel, the requester's cancel lands, expiry before the deadline is refused and after it lands
*Threshold:* the aborts read unauthorized requester, job is not pending and deadline not reached, and the states are canceled and expired
*Ran:* `./read.sh jobs "# exit: 0" "--- PASS: TestJ11CancelIsTheRequestersAndOnlyOnPending" "--- PASS: TestJ12ExpiryNeedsTheDeadlineToHavePassed"`

```
read reads/jobs.txt from artefact 080a1221a17d2d8f885585201bc790cdcd2f32b55456805b1240d5c8cbbddfeb (collected at 42e6711aa08bf33241a27d352bf133caf1b5edd3)
# exit: 0
--- PASS: TestJ11CancelIsTheRequestersAndOnlyOnPending (0.00s)
--- PASS: TestJ12ExpiryNeedsTheDeadlineToHavePassed (0.00s)
```

### RJ7 — PASS · An unknown request is a refusal, not an empty job

*Observed by:* ids zero, one past the end and never created all abort
*Threshold:* each abort reads unknown request
*Ran:* `./read.sh jobs "# exit: 0" "--- PASS: TestJ15AnUnknownJobIsARefusalNotAnEmptyJob"`

```
read reads/jobs.txt from artefact 080a1221a17d2d8f885585201bc790cdcd2f32b55456805b1240d5c8cbbddfeb (collected at 42e6711aa08bf33241a27d352bf133caf1b5edd3)
# exit: 0
--- PASS: TestJ15AnUnknownJobIsARefusalNotAnEmptyJob (0.00s)
```

### RJ8 — PASS · The evidence realm delegates its state machine to the registry and keeps its own public surface

*Observed by:* evidence_gateway imports the registry package and its own suite still passes, including the lifecycle and the forged-source cases
*Threshold:* the import is present in the realm and both named tests pass in the collected realm read
*Ran:* `./code.sh ../evidence_gateway/evidence.gno "gno.land/p/realm-ai-lab/jobs" && ./read.sh realm "# exit: 0" "--- PASS: TestAuthorizationAndLifecycle" "--- PASS: TestSourceCannotForgeAFieldLine"`

```
9:	jobrepo "gno.land/p/realm-ai-lab/jobs"
read reads/realm.txt from artefact 080a1221a17d2d8f885585201bc790cdcd2f32b55456805b1240d5c8cbbddfeb (collected at 42e6711aa08bf33241a27d352bf133caf1b5edd3)
# exit: 0
--- PASS: TestAuthorizationAndLifecycle (0.02s)
--- PASS: TestSourceCannotForgeAFieldLine (0.00s)
```

### RJ9 — PASS · The registry knows no domain: a grep of it finds the state machine and nothing else

*Observed by:* the module is read for the nouns of the realms that use it, with comments stripped so that its own prose naming them does not count
*Threshold:* no source, digest-semantics, citation, amount or model identifier appears in it
*Ran:* `./code.sh ../realm/jobs/jobs.gno "func (r *Registry) Fulfill" && ! grep -v "^[[:space:]]*//" ../realm/jobs/jobs.gno | grep -qi "usgs\|earthquake\|citation\|amount\|gpt-"`

```
126:func (r *Registry) Fulfill(id int, caller address, payloadDigest string, height int64, outcome string) {
```

### RJ10 — PASS · A worker killed mid-job is restarted and the journal holds exactly one completion, with every step recorded once

*Observed by:* the long-job tests kill a real child process at exit 137, restart it, and read the journal back
*Threshold:* test_killed_worker_restarts_to_exactly_one_completion passes: resuming after step 2, four steps, one completion, and a third run recorded as already-complete
*Ran:* `./read.sh unit "test_killed_worker_restarts_to_exactly_one_completion (test_longjob.RestartTests.test_killed_worker_restarts_to_exactly_one_completion) ... ok"`

```
read reads/unit.txt from artefact 080a1221a17d2d8f885585201bc790cdcd2f32b55456805b1240d5c8cbbddfeb (collected at 42e6711aa08bf33241a27d352bf133caf1b5edd3)
test_killed_worker_restarts_to_exactly_one_completion (test_longjob.RestartTests.test_killed_worker_restarts_to_exactly_one_completion) ... ok
```

### RJ11 — PASS · A result that arrives after its deadline is refused and recorded as a refusal, never as a completion

*Observed by:* the worker's late-result test runs a job whose deadline has passed and reads the journal back
*Threshold:* test_late_result_is_refused_by_the_worker passes with reason 'deadline passed' and zero completions
*Ran:* `./read.sh unit "test_late_result_is_refused_by_the_worker (test_longjob.RestartTests.test_late_result_is_refused_by_the_worker) ... ok"`

```
read reads/unit.txt from artefact 080a1221a17d2d8f885585201bc790cdcd2f32b55456805b1240d5c8cbbddfeb (collected at 42e6711aa08bf33241a27d352bf133caf1b5edd3)
test_late_result_is_refused_by_the_worker (test_longjob.RestartTests.test_late_result_is_refused_by_the_worker) ... ok
```

### RJ12 — PASS · Two runners racing the same job leave exactly one completion between them

*Observed by:* two processes run the same job id against one journal and the journal is read back
*Threshold:* test_two_runners_leave_one_completion passes: completions == 1, and the loser's attempt is visible as an ignored entry
*Ran:* `./read.sh unit "test_two_runners_leave_one_completion (test_longjob.RestartTests.test_two_runners_leave_one_completion) ... ok"`

```
read reads/unit.txt from artefact 080a1221a17d2d8f885585201bc790cdcd2f32b55456805b1240d5c8cbbddfeb (collected at 42e6711aa08bf33241a27d352bf133caf1b5edd3)
test_two_runners_leave_one_completion (test_longjob.RestartTests.test_two_runners_leave_one_completion) ... ok
```

### RJ13 — PASS · A restarted keeper submits the due window and names every window it missed

*Observed by:* the collected keeper read reports the due window, the action, the count of missed windows and one line per gap
*Threshold:* the read carries 'due=29955578 action=request missed=3' and a named missed window, and the module test covers the all-windows-filled case
*Ran:* `./read.sh keeper "due=29955578 action=request missed=3" "missed_window=29955577 nothing was submitted for it"`

```
read reads/keeper.txt from artefact 080a1221a17d2d8f885585201bc790cdcd2f32b55456805b1240d5c8cbbddfeb (collected at 42e6711aa08bf33241a27d352bf133caf1b5edd3)
due=29955578 action=request missed=3
missed_window=29955577 nothing was submitted for it
```

### RJ14 — PASS · The long-running-jobs skill ships working and failing examples that the skills gate runs, and its quoted output is what the run printed

*Observed by:* the skills gate executes every example script with its declared expected exit code and checks each quoted line in SKILL.md against that skill's captured output
*Threshold:* the gate reports 'long-running-jobs: examples and quotes agree' with three examples, and the run finishes SKILLS 11/11
*Ran:* `./read.sh skills "long-running-jobs: examples and quotes agree"`

```
read reads/skills.txt from artefact 080a1221a17d2d8f885585201bc790cdcd2f32b55456805b1240d5c8cbbddfeb (collected at 42e6711aa08bf33241a27d352bf133caf1b5edd3)
long-running-jobs: examples and quotes agree
```

### RJ15 — PASS · Realm to job to realm works with the identity checked at every edge: a user signs, the realm asks on its own authority, and the chain records the realm as requester

*Observed by:* the compose realm creates two jobs through the evidence realm and reads the requester back through the same edge
*Threshold:* TestC1 passes: parent and child ids ordered, requester is the compose package address, kind is 'realm', state pending
*Ran:* `./read.sh compose "# exit: 0" "--- PASS: TestC1ComposedPairIsCreatedOnTheRealmsOwnAuthority"`

```
read reads/compose.txt from artefact 080a1221a17d2d8f885585201bc790cdcd2f32b55456805b1240d5c8cbbddfeb (collected at 42e6711aa08bf33241a27d352bf133caf1b5edd3)
# exit: 0
--- PASS: TestC1ComposedPairIsCreatedOnTheRealmsOwnAuthority (0.00s)
```

### RJ16 — PASS · Job to job: the second request can be refused without reverting the first, because the refusal is returned as a value rather than raised

*Observed by:* the compose realm asks whether the child key is free before requesting it, and returns the reason in its result
*Threshold:* TestC2 passes: refusal 'window already requested', child id 0, parent still pending
*Ran:* `./read.sh compose "--- PASS: TestC2RefusedChildLeavesTheParentStanding"`

```
read reads/compose.txt from artefact 080a1221a17d2d8f885585201bc790cdcd2f32b55456805b1240d5c8cbbddfeb (collected at 42e6711aa08bf33241a27d352bf133caf1b5edd3)
--- PASS: TestC2RefusedChildLeavesTheParentStanding (0.00s)
```

### RJ17 — PASS · A realm calling another realm's job API is refused when signer authority would have to cross the boundary

*Observed by:* a code realm calls the evidence realm's user-only entry points, for both a request and a cancel, and the callee refuses by name
*Threshold:* TestC4 passes with 'caller must be the transaction signer' on both calls, and the user's job is still pending afterwards
*Ran:* `./read.sh compose "--- PASS: TestC4SignerAuthorityCannotCross"`

```
read reads/compose.txt from artefact 080a1221a17d2d8f885585201bc790cdcd2f32b55456805b1240d5c8cbbddfeb (collected at 42e6711aa08bf33241a27d352bf133caf1b5edd3)
--- PASS: TestC4SignerAuthorityCannotCross (0.00s)
```

### RJ18 — PASS · A composition can only be started by a user, and the predicate that makes a composed refusal safe records nothing when asked

*Observed by:* the compose entry point refuses a code realm, and KeyAvailable answers for free, spent and invalid keys without writing
*Threshold:* TestC3 and TestC5 pass: 'caller must be the transaction signer', and the key predicate flips only after a real request spends the key
*Ran:* `./read.sh compose "--- PASS: TestC3OnlyAUserMayStartAComposition" "--- PASS: TestC5KeyAvailabilityIsReadableButInert"`

```
read reads/compose.txt from artefact 080a1221a17d2d8f885585201bc790cdcd2f32b55456805b1240d5c8cbbddfeb (collected at 42e6711aa08bf33241a27d352bf133caf1b5edd3)
--- PASS: TestC3OnlyAUserMayStartAComposition (0.00s)
--- PASS: TestC5KeyAvailabilityIsReadableButInert (0.00s)
```

### RJ19 — PASS · A named fulfiller may delegate the act without giving the decision away, and a delegate's report does not decide

*Observed by:* the pattern's delegated report moves the job to `reported`, leaves the standing-acceptance counter alone, and a second report from the delegate is refused as not pending; a revoked or expired grant is refused with the height that stopped it
*Threshold:* TestDelegationReportsWithoutDeciding and TestDelegationRefusals pass in a scaffolded project's own test run
*Ran:* `./read.sh unit "# exit: 0" "test_delegation_reports_without_deciding"`

```
read reads/unit.txt from artefact 080a1221a17d2d8f885585201bc790cdcd2f32b55456805b1240d5c8cbbddfeb (collected at 42e6711aa08bf33241a27d352bf133caf1b5edd3)
# exit: 0
test_delegation_reports_without_deciding (test_toolkit.PatternAuthorityTests.test_delegation_reports_without_deciding) ... ok
```

### RJ20 — PASS · A delegated report becomes the decision only when the named countersigners reach the threshold, and consent can be withdrawn before that

*Observed by:* the counter reads pending 1/2 below the threshold, refuses a second approval from the same address and an outsider, returns to 0/2 after a withdrawal, and lands the decision on the second approval
*Threshold:* TestApprovalsThresholdAndWithdrawal passes, and the job reads accepted only after the threshold
*Ran:* `./read.sh unit "# exit: 0" "test_a_delegated_report_needs_the_countersigners"`

```
read reads/unit.txt from artefact 080a1221a17d2d8f885585201bc790cdcd2f32b55456805b1240d5c8cbbddfeb (collected at 42e6711aa08bf33241a27d352bf133caf1b5edd3)
# exit: 0
test_a_delegated_report_needs_the_countersigners (test_toolkit.PatternAuthorityTests.test_a_delegated_report_needs_the_countersigners) ... ok
```

### RJ21 — PASS · A decision can be contested once, before a named adjudicator and inside a window, and the three endings are distinguished

*Observed by:* dismissed restores the decision and the standing acceptance, upheld reads overturned and leaves the acceptance spent, and a deadline nobody met reads undecided rather than rejected
*Threshold:* TestDisputeRestoresOrOverturns and TestDisputeTimeoutIsUndecided pass, including the closed-window and out-of-time refusals
*Ran:* `./read.sh unit "# exit: 0" "test_a_contest_restores_overturns_or_times_out"`

```
read reads/unit.txt from artefact 080a1221a17d2d8f885585201bc790cdcd2f32b55456805b1240d5c8cbbddfeb (collected at 42e6711aa08bf33241a27d352bf133caf1b5edd3)
# exit: 0
test_a_contest_restores_overturns_or_times_out (test_toolkit.PatternAuthorityTests.test_a_contest_restores_overturns_or_times_out) ... ok
```

## realm-ai

### RA1 — PASS · A capsule that asks for a model asks for a policy: provider class, model, token ceiling, price ceiling and what happens on a refusal, and each is refused at validate time when it is missing or outside its limit

*Observed by:* the capsule tests validate a complete policy, a bare capability, a policy missing its limits, and six out-of-limit values
*Threshold:* the four model-policy tests pass in the unit read, and every manifest already in the tree still validates
*Ran:* `./read.sh unit "test_a_complete_model_policy_validates" "test_model_policy_values_outside_the_limits_are_refused" "test_a_bare_model_capability_is_refused"`

```
read reads/unit.txt from artefact 080a1221a17d2d8f885585201bc790cdcd2f32b55456805b1240d5c8cbbddfeb (collected at 42e6711aa08bf33241a27d352bf133caf1b5edd3)
test_a_complete_model_policy_validates (test_toolkit.CapsuleTests.test_a_complete_model_policy_validates) ... ok
test_model_policy_values_outside_the_limits_are_refused (test_toolkit.CapsuleTests.test_model_policy_values_outside_the_limits_are_refused) ... ok
test_a_bare_model_capability_is_refused (test_toolkit.CapsuleTests.test_a_bare_model_capability_is_refused) ... ok
```

### RA2 — PASS · A refusal is terminal: the pod records it as the outcome, and refuses to run the same envelope a second time rather than let the retry become the decision

*Observed by:* the refusal test runs a worker that exits 3, reads verdict=refused and terminal=true, then runs again and is refused
*Threshold:* both halves pass in the unit read, and the second refusal names the envelope and the word terminal
*Ran:* `./read.sh unit "test_a_refusal_is_terminal_for_the_envelope"`

```
read reads/unit.txt from artefact 080a1221a17d2d8f885585201bc790cdcd2f32b55456805b1240d5c8cbbddfeb (collected at 42e6711aa08bf33241a27d352bf133caf1b5edd3)
test_a_refusal_is_terminal_for_the_envelope (test_toolkit.EnvelopePodTests.test_a_refusal_is_terminal_for_the_envelope) ... ok
```

### RA3 — PASS · Every result binds to its envelope with a producer, the input digest it read, and the policy digest it ran under

*Observed by:* the binding tests bind a result to an envelope whose capsule carries a model policy, then tamper with the policy digest
*Threshold:* the honest binding validates, the tampered one is refused, and a binding made from another capsule is refused at the source
*Ran:* `./read.sh unit "test_a_binding_names_the_input_and_the_policy" "test_a_binding_from_the_wrong_capsule_is_refused"`

```
read reads/unit.txt from artefact 080a1221a17d2d8f885585201bc790cdcd2f32b55456805b1240d5c8cbbddfeb (collected at 42e6711aa08bf33241a27d352bf133caf1b5edd3)
test_a_binding_names_the_input_and_the_policy (test_toolkit.EnvelopePodTests.test_a_binding_names_the_input_and_the_policy) ... ok
test_a_binding_from_the_wrong_capsule_is_refused (test_toolkit.EnvelopePodTests.test_a_binding_from_the_wrong_capsule_is_refused) ... ok
```

### RA4 — PASS · A model's answer cannot bind to its envelope without citations, and a binding whose citations were edited is refused

*Observed by:* the binding tests bind an AI result with citations, without citations, and with the citations edited afterwards
*Threshold:* the uncited result is refused by name, the cited one binds, and the edited one fails validation
*Ran:* `./read.sh unit "test_an_ai_result_without_citations_cannot_bind" "test_a_binding_whose_citations_were_edited_is_refused"`

```
read reads/unit.txt from artefact 080a1221a17d2d8f885585201bc790cdcd2f32b55456805b1240d5c8cbbddfeb (collected at 42e6711aa08bf33241a27d352bf133caf1b5edd3)
test_an_ai_result_without_citations_cannot_bind (test_toolkit.EnvelopePodTests.test_an_ai_result_without_citations_cannot_bind) ... ok
test_a_binding_whose_citations_were_edited_is_refused (test_toolkit.EnvelopePodTests.test_a_binding_whose_citations_were_edited_is_refused) ... ok
```

### RA5 — PASS · A scoped MCP server runs a tool the capsule names and refuses one it does not, and the refusal reaches the pod result with the rule that produced it

*Observed by:* the demo capsule calls text:upper (permitted) and fixture:read (not named); pod-result.json carries both outcomes
*Threshold:* the run passes, tools.allowed is 1, tools.denied is 1, and the denial names fixture:read and 'not named in capabilities.tools'
*Ran:* `./read.sh unit "test_the_scoped_mcp_demo_shows_one_allowed_and_one_denied_call"`

```
read reads/unit.txt from artefact 080a1221a17d2d8f885585201bc790cdcd2f32b55456805b1240d5c8cbbddfeb (collected at 42e6711aa08bf33241a27d352bf133caf1b5edd3)
test_the_scoped_mcp_demo_shows_one_allowed_and_one_denied_call (test_toolkit.EnvelopePodTests.test_the_scoped_mcp_demo_shows_one_allowed_and_one_denied_call) ... ok
```

### RA6 — PASS · Discovery shows only what is permitted: tools/list returns the granted tools and nothing else

*Observed by:* the demo's mcp-demo.json records tools_listed while the broker's registry holds two tools
*Threshold:* tools_listed is exactly [text:upper], so the client cannot enumerate what it may not call
*Ran:* `./read.sh unit "test_the_scoped_mcp_demo_shows_one_allowed_and_one_denied_call"`

```
read reads/unit.txt from artefact 080a1221a17d2d8f885585201bc790cdcd2f32b55456805b1240d5c8cbbddfeb (collected at 42e6711aa08bf33241a27d352bf133caf1b5edd3)
test_the_scoped_mcp_demo_shows_one_allowed_and_one_denied_call (test_toolkit.EnvelopePodTests.test_the_scoped_mcp_demo_shows_one_allowed_and_one_denied_call) ... ok
```

### RA7 — PASS · Container mode exists as a second pod mode with its own enforced and not-enforced lists, and they differ from the local mode's

*Observed by:* the container test runs a worker under --mode container and reads the isolation block and mode field
*Threshold:* mode is container, the two lists are the container ones, and attestation appears in not_enforced
*Ran:* `./read.sh unit "test_container_mode_enforces_what_it_says_and_claims_nothing_more"`

```
read reads/unit.txt from artefact 080a1221a17d2d8f885585201bc790cdcd2f32b55456805b1240d5c8cbbddfeb (collected at 42e6711aa08bf33241a27d352bf133caf1b5edd3)
test_container_mode_enforces_what_it_says_and_claims_nothing_more (test_toolkit.EnvelopePodTests.test_container_mode_enforces_what_it_says_and_claims_nothing_more) ... ok
```

### RA8 — PASS · The container stops a write outside its output mount and a network connection, and the worker's own stderr names the control that stopped it

*Observed by:* two workers attempt /etc write and an outbound connect under --mode container
*Threshold:* both runs fail, stderr carries 'Read-only file system' for the first and 'Network is unreachable' for the second, and an unknown mode is refused before anything runs
*Ran:* `./read.sh unit "test_container_mode_stops_a_write_and_a_connection" "test_an_unknown_mode_is_refused"`

```
read reads/unit.txt from artefact 080a1221a17d2d8f885585201bc790cdcd2f32b55456805b1240d5c8cbbddfeb (collected at 42e6711aa08bf33241a27d352bf133caf1b5edd3)
test_container_mode_stops_a_write_and_a_connection (test_toolkit.EnvelopePodTests.test_container_mode_stops_a_write_and_a_connection) ... ok
test_an_unknown_mode_is_refused (test_toolkit.EnvelopePodTests.test_an_unknown_mode_is_refused) ... ok
```

### RA9 — PASS · A third pod mode, broker-only, runs the worker through a runner that refuses the network and process modules by name

*Observed by:* two workers import socket and call os.system under --mode broker-only
*Threshold:* both runs fail and each worker's stderr names the runner and the refused import or call
*Ran:* `./read.sh unit "test_broker_only_mode_removes_the_network_and_process_doors"`

```
read reads/unit.txt from artefact 080a1221a17d2d8f885585201bc790cdcd2f32b55456805b1240d5c8cbbddfeb (collected at 42e6711aa08bf33241a27d352bf133caf1b5edd3)
test_broker_only_mode_removes_the_network_and_process_doors (test_toolkit.EnvelopePodTests.test_broker_only_mode_removes_the_network_and_process_doors) ... ok
```

### RA10 — PASS · The broker-only mode keeps the broker reachable and states its own bound: image base pinned by digest, a Python-level guard, no attestation

*Observed by:* a worker imports realm.tools and prints its registry size under --mode broker-only
*Threshold:* the run passes with 'tools 2' on stdout, the result carries the broker-only lists, and digest and attestation appear where they should
*Ran:* `./read.sh unit "test_broker_only_mode_reaches_the_broker_and_says_what_it_does_not_close"`

```
read reads/unit.txt from artefact 080a1221a17d2d8f885585201bc790cdcd2f32b55456805b1240d5c8cbbddfeb (collected at 42e6711aa08bf33241a27d352bf133caf1b5edd3)
test_broker_only_mode_reaches_the_broker_and_says_what_it_does_not_close (test_toolkit.EnvelopePodTests.test_broker_only_mode_reaches_the_broker_and_says_what_it_does_not_close) ... ok
```

## libs

### LB1 — PASS · A grant expires and can be revoked, and both refusals carry the height that decided them

*Observed by:* the grants library's tests consume past an expiry and after a revocation, and revoke twice
*Threshold:* the read shows 'grant expired at height 10', 'grant was revoked at height 4' and 'grant was already revoked at height 4', and revocation wins over expiry
*Ran:* `./read.sh libs "--- PASS: TestG4ConsumeRefusesWithTheHeightThatDecided" "--- PASS: TestG5RevocationWinsOverExpiry" "--- PASS: TestG6RevokingTwiceIsRefused"`

```
read reads/libs.txt from artefact 080a1221a17d2d8f885585201bc790cdcd2f32b55456805b1240d5c8cbbddfeb (collected at 42e6711aa08bf33241a27d352bf133caf1b5edd3)
--- PASS: TestG4ConsumeRefusesWithTheHeightThatDecided (0.00s)
--- PASS: TestG5RevocationWinsOverExpiry (0.00s)
--- PASS: TestG6RevokingTwiceIsRefused (0.00s)
```

### LB2 — PASS · Approvals are n-of-m, refusable, revocable, and a copy that approves does not approve the original

*Observed by:* the approvals library refuses an outsider, a self-approving proposer, a second approval by the same caller, and execution below the threshold
*Threshold:* the read shows 'caller is not an approver', 'proposer may not self-approve', 'need 2 approvals, have 1' and the copy test passing
*Ran:* `./read.sh libs "--- PASS: TestA2AnOutsiderIsRefused" "--- PASS: TestA3AProposerNotNamedCannotSelfApprove" "--- PASS: TestA4OneApprovalIsNotEnough" "--- PASS: TestA7ApprovingACopyDoesNotApproveTheOriginal"`

```
read reads/libs.txt from artefact 080a1221a17d2d8f885585201bc790cdcd2f32b55456805b1240d5c8cbbddfeb (collected at 42e6711aa08bf33241a27d352bf133caf1b5edd3)
--- PASS: TestA2AnOutsiderIsRefused (0.00s)
--- PASS: TestA3AProposerNotNamedCannotSelfApprove (0.00s)
--- PASS: TestA4OneApprovalIsNotEnough (0.00s)
--- PASS: TestA7ApprovingACopyDoesNotApproveTheOriginal (0.00s)
```

### LB3 — PASS · A scheduled transition fires once, refuses early and twice, and reports missed windows as a number rather than a boolean

*Observed by:* the schedule library fires a transition and counts missed windows at several heights
*Threshold:* the read shows 'not due until height 10', 'already fired at height 10', a missed count of 7 at height 40 with window 5, and 'nothing missed' before it is due
*Ran:* `./read.sh libs "--- PASS: TestS3FireRefusesEarlyAndTwice" "--- PASS: TestS4MissedCountsWindowsInsteadOfSayingTrue" "--- PASS: TestS5TheMessageCarriesTheNumber"`

```
read reads/libs.txt from artefact 080a1221a17d2d8f885585201bc790cdcd2f32b55456805b1240d5c8cbbddfeb (collected at 42e6711aa08bf33241a27d352bf133caf1b5edd3)
--- PASS: TestS3FireRefusesEarlyAndTwice (0.00s)
--- PASS: TestS4MissedCountsWindowsInsteadOfSayingTrue (0.00s)
--- PASS: TestS5TheMessageCarriesTheNumber (0.00s)
```

### LB4 — PASS · A dispute has one adjudicator, a deadline, and an undecided outcome for a timeout that nobody decided

*Observed by:* the disputes library refuses an outsider as adjudicator, refuses a decision past the deadline, and closes a timeout as undecided
*Threshold:* the read shows 'caller is not the adjudicator', 'deadline passed at height 100', and a closed dispute whose outcome is undecided and never dismissed
*Ran:* `./read.sh libs "--- PASS: TestD2OnlyTheAdjudicatorResolves" "--- PASS: TestD4TheDeadlineClosesTheAdjudicatorsDoor" "--- PASS: TestD5ATimeoutIsRecordedAsNobodyDeciding"`

```
read reads/libs.txt from artefact 080a1221a17d2d8f885585201bc790cdcd2f32b55456805b1240d5c8cbbddfeb (collected at 42e6711aa08bf33241a27d352bf133caf1b5edd3)
--- PASS: TestD2OnlyTheAdjudicatorResolves (0.00s)
--- PASS: TestD4TheDeadlineClosesTheAdjudicatorsDoor (0.00s)
--- PASS: TestD5ATimeoutIsRecordedAsNobodyDeciding (0.00s)
```

### LB5 — PASS · A claim binds to the digest it read; a decision claim needs a citation, and a check names both digests when they differ

*Observed by:* the evidence library refuses a malformed digest, a decision claim with no citation, and a check against another digest
*Threshold:* the read shows 'a digest is sha256: followed by 64 hex characters', 'a decision claim needs at least one citation', and the mismatch sentence naming both digests
*Ran:* `./read.sh libs "--- PASS: TestE1ADigestHasOneShape" "--- PASS: TestE2ADecisionClaimCannotBeSilent" "--- PASS: TestE3CheckRefusesADifferentDigestAndNamesBoth"`

```
read reads/libs.txt from artefact 080a1221a17d2d8f885585201bc790cdcd2f32b55456805b1240d5c8cbbddfeb (collected at 42e6711aa08bf33241a27d352bf133caf1b5edd3)
--- PASS: TestE1ADigestHasOneShape (0.00s)
--- PASS: TestE2ADecisionClaimCannotBeSilent (0.00s)
--- PASS: TestE3CheckRefusesADifferentDigestAndNamesBoth (0.00s)
```

### LB6 — PASS · Every package the eval runs, and every file the scaffolder copies, is carried by git, so a clone grades the same tree the working copy does

*Observed by:* eval/tracked.py asks git, not the filesystem, whether each package in gno_tests.PACKAGES is tracked and whether every file under realm/templates is tracked
*Threshold:* the read shows TRACKED 13/13 and TEMPLATES 20/20; anything untracked is named with the reason
*Ran:* `./read.sh tracked "TRACKED 13/13" "TEMPLATES 20/20"`

```
read reads/tracked.txt from artefact 080a1221a17d2d8f885585201bc790cdcd2f32b55456805b1240d5c8cbbddfeb (collected at 42e6711aa08bf33241a27d352bf133caf1b5edd3)
TRACKED 13/13
TEMPLATES 20/20
```

### LB7 — PASS · The pattern template uses the libraries rather than importing them decoratively: it ships them, wires them in a workspace, and exposes a read that exists only because of the delegation

*Observed by:* the template ships libs/evidence and libs/schedule with their module files, its gnowork names both, and its realm imports both
*Threshold:* all six assertions pass in the unit read, and the five scaffolded patterns still reach PATTERNS 5/5
*Ran:* `./read.sh unit "test_the_scaffold_ships_the_libraries_the_pattern_uses"`

```
read reads/unit.txt from artefact 080a1221a17d2d8f885585201bc790cdcd2f32b55456805b1240d5c8cbbddfeb (collected at 42e6711aa08bf33241a27d352bf133caf1b5edd3)
test_the_scaffold_ships_the_libraries_the_pattern_uses (test_toolkit.EnvelopePodTests.test_the_scaffold_ships_the_libraries_the_pattern_uses) ... ok
```

### LB8 — PASS · The three shared authorities are shipped to a scaffolded project and named by its workspace, so a build outside this repository resolves them

*Observed by:* the template carries grants, approvals and disputes (source and module file each), its gnowork names all five libraries, and git carries every file
*Threshold:* the tracked read shows TRACKED 13/13 and TEMPLATES 20/20
*Ran:* `./read.sh tracked "TRACKED 13/13" "TEMPLATES 20/20"`

```
read reads/tracked.txt from artefact 080a1221a17d2d8f885585201bc790cdcd2f32b55456805b1240d5c8cbbddfeb (collected at 42e6711aa08bf33241a27d352bf133caf1b5edd3)
TRACKED 13/13
TEMPLATES 20/20
```

## Verdict counts

pass 137 · fail 0 · blocked 0 · needs-human 0

