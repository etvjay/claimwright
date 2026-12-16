package evidence

import (
	"strconv"
	"strings"

	"chain/runtime"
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

type Job struct {
	ID             int
	State          string
	Key            string
	Requester      address
	RequesterKind  string
	Fulfiller      address
	DeadlineHeight int64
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
	Independent   string
	ModelDecision string
	Citations     int
	SourceDigest  string
}

var (
	lastID   int
	accepted int
	jobs     []Job
)

func indexOf(id int) int {
	if id < 1 || id > len(jobs) || jobs[id-1].ID != id {
		panic("unknown request")
	}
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
	for i := 0; i < len(jobs); i++ {
		if jobs[i].Key == key {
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
	lastID++
	jobs = append(jobs, Job{
		ID:             lastID,
		State:          "pending",
		Key:            key,
		Requester:      requester,
		RequesterKind:  requesterKind,
		Fulfiller:      addr,
		DeadlineHeight: runtime.ChainHeight() + int64(deadlineBlocks),
		Sources:        list,
	})
	return lastID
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
	return JobStatus{
		ID:            jobs[index].ID,
		State:         jobs[index].State,
		Independent:   jobs[index].Independent,
		ModelDecision: jobs[index].ModelDecision,
		Citations:     jobs[index].Citations,
		SourceDigest:  firstDigest(jobs[index]),
	}
}

// firstDigest is the digest a status read reports. A job may name up to three
// sources; the status struct carries the first so the common single-source job
// needs no second read, and Render lists every digests with its URL.
func firstDigest(job Job) string {
	if len(job.Digests) == 0 {
		return ""
	}
	return job.Digests[0]
}

func Cancel(cur realm, requestID int) {
	caller := requireUserCall(cur)
	index := indexOf(requestID)
	if jobs[index].Requester != caller {
		panic("only the requester may cancel")
	}
	if jobs[index].State != "pending" {
		panic("request is not pending")
	}
	jobs[index].State = "canceled"
}

func Expire(cur realm, requestID int) {
	requireUserCall(cur)
	index := indexOf(requestID)
	if jobs[index].State != "pending" {
		panic("request is not pending")
	}
	if runtime.ChainHeight() <= jobs[index].DeadlineHeight {
		panic("deadline not reached")
	}
	jobs[index].State = "expired"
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
	if jobs[index].Fulfiller != caller {
		panic("unauthorized fulfiller")
	}
	if jobs[index].State != "pending" {
		panic("request is not pending")
	}
	if runtime.ChainHeight() > jobs[index].DeadlineHeight {
		panic("deadline passed")
	}
	parts := strings.Split(digests, ",")
	if len(parts) != len(jobs[index].Sources) {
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
	if citationCount < 1 || citationCount > len(jobs[index].Sources) {
		panic("invalid citation count")
	}
	if len(answer) == 0 || len(answer) > 4096 || len(answer)%2 != 0 || !validHex(answer) {
		panic("invalid answer encoding")
	}
	jobs[index].Digests = pinned
	jobs[index].GeneratedMs = generatedMillis
	jobs[index].PromptDigest = promptDigest
	jobs[index].Mode = sourceMode
	jobs[index].Independent = expected
	jobs[index].ModelDecision = observed
	jobs[index].Citations = citationCount
	jobs[index].AnswerHex = answer
	if expected == observed {
		jobs[index].State = "fulfilled"
		accepted++
	} else {
		jobs[index].State = "disputed"
	}
}

func renderJob(job Job) string {
	out := "id=" + strconv.Itoa(job.ID) + "\nstate=" + job.State +
		"\nkey=" + job.Key +
		"\nrequester=" + job.Requester.String() +
		"\nrequester_kind=" + job.RequesterKind +
		"\nfulfiller=" + job.Fulfiller.String() +
		"\ndeadline_height=" + strconv.FormatInt(job.DeadlineHeight, 10) +
		"\nclause=" + clause +
		"\nsource_count=" + strconv.Itoa(len(job.Sources)) +
		"\ngenerated_ms=" + job.GeneratedMs +
		"\nprompt_sha256=" + job.PromptDigest +
		"\nmode=" + job.Mode +
		"\nmodel=" + model +
		"\nindependent=" + job.Independent +
		"\nmodel_decision=" + job.ModelDecision +
		"\ncitation_count=" + strconv.Itoa(job.Citations) +
		"\nanswer_hex=" + job.AnswerHex +
		"\naccepted=" + strconv.Itoa(accepted)
	for i := 0; i < len(job.Sources); i++ {
		number := strconv.Itoa(i + 1)
		digest := ""
		if i < len(job.Digests) {
			digest = job.Digests[i]
		}
		out += "\nsource_" + number + "=" + job.Sources[i] +
			"\nsource_sha256_" + number + "=" + digest
	}
	return out
}

func Render(path string) string {
	if path == "" {
		if lastID == 0 {
			return renderJob(Job{}) + "\nrequests=0"
		}
		return renderJob(jobs[lastID-1]) + "\nrequests=" + strconv.Itoa(lastID)
	}
	id, err := strconv.Atoi(path)
	if err != nil || id < 1 || id > lastID {
		return "not found"
	}
	return renderJob(jobs[id-1]) + "\nrequests=" + strconv.Itoa(lastID)
}
