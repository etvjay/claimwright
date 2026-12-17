package evidence

import (
	"strconv"
	"strings"

	"chain/runtime"

	jobrepo "gno.land/p/realm-ai-lab/jobs"
)

const sourcePrefix = "https://earthquake.usgs.gov/earthquakes/feed/"
const clause = "Review if any cited USGS worldwide past-day feed contains an earthquake of magnitude 5.5 or greater."
const model = "openai/gpt-4.1-nano"

// validSource is a host and path prefix check, not publisher verification. It
// also refuses anything that could not be a URL, because Render writes one
// key=value line per field: a newline or a space inside a source would forge a
// second line such as state=fulfilled.
func validSource(source string) bool {
	if len(source) > 200 || !strings.HasPrefix(source, sourcePrefix) {
		return false
	}
	for i := 0; i < len(source); i++ {
		if source[i] < 0x21 || source[i] > 0x7e {
			return false
		}
	}
	return true
}

// splitSources parses the comma-separated source list in a request.
func splitSources(list string) []string {
	parts := strings.Split(list, ",")
	if len(parts) < 1 || len(parts) > 3 {
		panic("source count must be between 1 and 3")
	}
	sources := []string{}
	for i := 0; i < len(parts); i++ {
		source := strings.TrimSpace(parts[i])
		if !validSource(source) {
			panic("source not allowed")
		}
		for j := 0; j < len(sources); j++ {
			if sources[j] == source {
				panic("duplicate source")
			}
		}
		sources = append(sources, source)
	}
	return sources
}

// Payload is what the registry deliberately does not know: the sources this realm allows, the
// digests, the model's answer. The registry holds the state machine and is keyed by request id;
// payloads are indexed the same way, so id N is payloads[N-1].
type Payload struct {
	Sources        []string
	Digests        []string
	GeneratedMs    string
	PromptDigest   string
	Mode           string
	Independent    string
	ModelDecision  string
	Citations      int
	AnswerHex      string
}

type JobStatus struct {
	ID            int
	State         string
	Requester     string
	RequesterKind string
	Independent   string
	ModelDecision string
	Citations     int
	SourceDigest  string
}

var (
	reg      jobrepo.Registry
	payloads []Payload
	accepted int
)

func indexOf(id int) int {
	reg.Get(id) // panics "unknown request", the message this realm has always used
	return id - 1
}

// requireUserCall rejects a call relayed by another realm. Without it the
// named fulfiller check would compare against an address that is not the
// transaction signer, since cur.Previous() would be the relaying realm.
func requireUserCall(cur realm) address {
	caller := cur.Previous()
	if !caller.IsUserCall() {
		panic("caller must be the transaction signer")
	}
	return caller.Address()
}

func validKey(key string) bool {
	if len(key) > 64 {
		return false
	}
	for i := 0; i < len(key); i++ {
		c := key[i]
		if !((c >= '0' && c <= '9') || (c >= 'a' && c <= 'z') ||
			(c >= 'A' && c <= 'Z') || c == '-' || c == '_' || c == '.' || c == ':') {
			return false
		}
	}
	return true
}

func keyTaken(key string) bool {
	if key == "" {
		return false
	}
	for i := 1; i <= reg.Count(); i++ {
		if reg.Get(i).Key == key {
			return true
		}
	}
	return false
}

func newJob(requester address, requesterKind string, key string, sources string, fulfiller string, deadlineBlocks int) int {
	list := splitSources(sources)
	if !validKey(key) {
		panic("invalid key")
	}
	if keyTaken(key) {
		panic("window already requested")
	}
	addr := address(fulfiller)
	if !addr.IsValid() {
		panic("invalid fulfiller address")
	}
	if deadlineBlocks < 1 || deadlineBlocks > 100000 {
		panic("invalid deadline")
	}
	deadline := runtime.ChainHeight() + int64(deadlineBlocks)
	id := reg.Request(requester, requesterKind, key, addr, deadline)
	payloads = append(payloads, Payload{Sources: list})
	return id
}

func Request(cur realm, key string, sources string, fulfiller string, deadlineBlocks int) int {
	return newJob(requireUserCall(cur), "user", key, sources, fulfiller, deadlineBlocks)
}

// RequestFromRealm lets a realm create a job on its own behalf, so a consumer
// realm can request evidence without a user key holding the requester role.
func RequestFromRealm(cur realm, key string, sources string, fulfiller string, deadlineBlocks int) int {
	caller := cur.Previous()
	if !caller.IsCode() {
		panic("caller must be a realm")
	}
	return newJob(caller.Address(), "realm", key, sources, fulfiller, deadlineBlocks)
}

// Status is a read-only crossing entry point for realms that consume a job.
func Status(cur realm, requestID int) JobStatus {
	index := indexOf(requestID)
	meta := reg.Get(requestID)
	return JobStatus{
		ID:            meta.ID,
		State:         meta.State,
		Requester:     meta.Requester.String(),
		RequesterKind: meta.RequesterKind,
		Independent:   payloads[index].Independent,
		ModelDecision: payloads[index].ModelDecision,
		Citations:     payloads[index].Citations,
		SourceDigest:  firstDigest(payloads[index]),
	}
}

// KeyAvailable answers whether a request key is still free.
//
// A realm composing two jobs needs to know this before asking for the second one: the refusal for a
// taken key is a panic, and a panic would revert the first job as well. Realm code has no recover, so
// the only honest way to compose a step that may fail is to ask first and report the answer rather
// than to raise it.
func KeyAvailable(cur realm, key string) bool {
	if !validKey(key) {
		return false
	}
	return !keyTaken(key)
}

// firstDigest is the digest a status read reports. A job may name up to three
// sources; the status struct carries the first so the common single-source job
// needs no second read, and Render lists every digests with its URL.
func firstDigest(payload Payload) string {
	if len(payload.Digests) == 0 {
		return ""
	}
	return payload.Digests[0]
}

func Cancel(cur realm, requestID int) {
	caller := requireUserCall(cur)
	indexOf(requestID)
	meta := reg.Get(requestID)
	if meta.Requester != caller {
		panic("only the requester may cancel")
	}
	if meta.State != jobrepo.Pending {
		panic("request is not pending")
	}
	reg.Cancel(requestID, caller)
}

func Expire(cur realm, requestID int) {
	requireUserCall(cur)
	indexOf(requestID)
	meta := reg.Get(requestID)
	if meta.State != jobrepo.Pending {
		panic("request is not pending")
	}
	if runtime.ChainHeight() <= meta.DeadlineHeight {
		panic("deadline not reached")
	}
	reg.Expire(requestID, runtime.ChainHeight())
}

func validHex(value string) bool {
	for i := 0; i < len(value); i++ {
		c := value[i]
		if !((c >= '0' && c <= '9') || (c >= 'a' && c <= 'f')) {
			return false
		}
	}
	return true
}

func validDecision(value string) bool {
	return value == "review" || value == "no_review"
}

func Fulfill(cur realm, requestID int, digests string, generatedMillis string, promptDigest string, sourceMode string, expected string, observed string, citationCount int, answer string) {
	caller := requireUserCall(cur)
	index := indexOf(requestID)
	meta := reg.Get(requestID)
	if meta.Fulfiller != caller {
		panic("unauthorized fulfiller")
	}
	if meta.State != jobrepo.Pending {
		panic("request is not pending")
	}
	if runtime.ChainHeight() > meta.DeadlineHeight {
		panic("deadline passed")
	}
	parts := strings.Split(digests, ",")
	if len(parts) != len(payloads[index].Sources) {
		panic("digest count does not match sources")
	}
	pinned := []string{}
	for i := 0; i < len(parts); i++ {
		digest := strings.TrimSpace(parts[i])
		if len(digest) != 64 || !validHex(digest) {
			panic("invalid digest")
		}
		pinned = append(pinned, digest)
	}
	if len(promptDigest) != 64 || !validHex(promptDigest) {
		panic("invalid digest")
	}
	if len(generatedMillis) != 13 {
		panic("invalid source timestamp")
	}
	for i := 0; i < len(generatedMillis); i++ {
		if generatedMillis[i] < '0' || generatedMillis[i] > '9' {
			panic("invalid source timestamp")
		}
	}
	if !validDecision(expected) || !validDecision(observed) {
		panic("invalid decision")
	}
	if sourceMode != "fixture" && sourceMode != "live" {
		panic("invalid source mode")
	}
	if citationCount < 1 || citationCount > len(payloads[index].Sources) {
		panic("invalid citation count")
	}
	if len(answer) == 0 || len(answer) > 4096 || len(answer)%2 != 0 || !validHex(answer) {
		panic("invalid answer encoding")
	}
	payloads[index].Digests = pinned
	payloads[index].GeneratedMs = generatedMillis
	payloads[index].PromptDigest = promptDigest
	payloads[index].Mode = sourceMode
	payloads[index].Independent = expected
	payloads[index].ModelDecision = observed
	payloads[index].Citations = citationCount
	payloads[index].AnswerHex = answer
	outcome := "disputed"
	if expected == observed {
		outcome = "fulfilled"
		accepted++
	}
	reg.Fulfill(requestID, caller, strings.Join(pinned, ","), runtime.ChainHeight(), outcome)
}

func renderJob(meta jobrepo.Job, payload Payload) string {
	out := "id=" + strconv.Itoa(meta.ID) + "\nstate=" + meta.State +
		"\nkey=" + meta.Key +
		"\nrequester=" + meta.Requester.String() +
		"\nrequester_kind=" + meta.RequesterKind +
		"\nfulfiller=" + meta.Fulfiller.String() +
		"\ndeadline_height=" + strconv.FormatInt(meta.DeadlineHeight, 10) +
		"\nclause=" + clause +
		"\nsource_count=" + strconv.Itoa(len(payload.Sources)) +
		"\ngenerated_ms=" + payload.GeneratedMs +
		"\nprompt_sha256=" + payload.PromptDigest +
		"\nmode=" + payload.Mode +
		"\nmodel=" + model +
		"\nindependent=" + payload.Independent +
		"\nmodel_decision=" + payload.ModelDecision +
		"\ncitation_count=" + strconv.Itoa(payload.Citations) +
		"\nanswer_hex=" + payload.AnswerHex +
		"\naccepted=" + strconv.Itoa(accepted)
	for i := 0; i < len(payload.Sources); i++ {
		number := strconv.Itoa(i + 1)
		digest := ""
		if i < len(payload.Digests) {
			digest = payload.Digests[i]
		}
		out += "\nsource_" + number + "=" + payload.Sources[i] +
			"\nsource_sha256_" + number + "=" + digest
	}
	return out
}

func Render(path string) string {
	total := reg.Count()
	if path == "" {
		if total == 0 {
			return renderJob(jobrepo.Job{}, Payload{}) + "\nrequests=0"
		}
		return renderJob(reg.Get(total), payloads[total-1]) + "\nrequests=" + strconv.Itoa(total)
	}
	id, err := strconv.Atoi(path)
	if err != nil || id < 1 || id > total {
		return "not found"
	}
	return renderJob(reg.Get(id), payloads[id-1]) + "\nrequests=" + strconv.Itoa(total)
}
