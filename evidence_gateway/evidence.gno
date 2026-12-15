package evidence

import (
	"strconv"

	"chain/runtime"
)

const sourceM45 = "https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/4.5_day.geojson"
const sourceM25 = "https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/2.5_day.geojson"
const clauseM45 = "Review if the USGS worldwide past-day feed contains an earthquake of magnitude 5.5 or greater."
const clauseM25 = "Review if the USGS worldwide past-day M2.5+ feed contains an earthquake of magnitude 5.5 or greater."
const model = "openai/gpt-4.1-nano"

// resolveSource maps an allowlisted source to its fixed clause. Clauses are
// not accepted from callers, so a job can never carry arbitrary prompt text.
func resolveSource(source string) (string, bool) {
	switch source {
	case sourceM45:
		return clauseM45, true
	case sourceM25:
		return clauseM25, true
	}
	return "", false
}

type Job struct {
	ID             int
	State          string
	Key            string
	Requester      address
	RequesterKind  string
	Fulfiller      address
	DeadlineHeight int64
	Source         string
	Clause         string
	SourceDigest   string
	GeneratedMs    string
	PromptDigest   string
	Mode           string
	Independent    string
	ModelDecision  string
	AnswerHex      string
}

type JobStatus struct {
	ID            int
	State         string
	Independent   string
	ModelDecision string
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

func newJob(requester address, requesterKind string, key string, source string, fulfiller string, deadlineBlocks int) int {
	clause, ok := resolveSource(source)
	if !ok {
		panic("source not allowed")
	}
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
		Source:         source,
		Clause:         clause,
	})
	return lastID
}

func Request(cur realm, key string, source string, fulfiller string, deadlineBlocks int) int {
	return newJob(requireUserCall(cur), "user", key, source, fulfiller, deadlineBlocks)
}

// RequestFromRealm lets a realm create a job on its own behalf, so a consumer
// realm can request evidence without a user key holding the requester role.
func RequestFromRealm(cur realm, key string, source string, fulfiller string, deadlineBlocks int) int {
	caller := cur.Previous()
	if !caller.IsCode() {
		panic("caller must be a realm")
	}
	return newJob(caller.Address(), "realm", key, source, fulfiller, deadlineBlocks)
}

// Status is a read-only crossing entry point for realms that consume a job.
func Status(cur realm, requestID int) JobStatus {
	index := indexOf(requestID)
	return JobStatus{
		ID:            jobs[index].ID,
		State:         jobs[index].State,
		Independent:   jobs[index].Independent,
		ModelDecision: jobs[index].ModelDecision,
		SourceDigest:  jobs[index].SourceDigest,
	}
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

func Fulfill(cur realm, requestID int, sourceDigest string, generatedMillis string, promptDigest string, sourceMode string, expected string, observed string, answer string) {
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
	if len(sourceDigest) != 64 || !validHex(sourceDigest) || len(promptDigest) != 64 || !validHex(promptDigest) {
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
	if len(answer) == 0 || len(answer) > 1024 || len(answer)%2 != 0 || !validHex(answer) {
		panic("invalid answer encoding")
	}
	jobs[index].SourceDigest = sourceDigest
	jobs[index].GeneratedMs = generatedMillis
	jobs[index].PromptDigest = promptDigest
	jobs[index].Mode = sourceMode
	jobs[index].Independent = expected
	jobs[index].ModelDecision = observed
	jobs[index].AnswerHex = answer
	if expected == observed {
		jobs[index].State = "fulfilled"
		accepted++
	} else {
		jobs[index].State = "disputed"
	}
}

func renderJob(job Job) string {
	return "id=" + strconv.Itoa(job.ID) + "\nstate=" + job.State +
		"\nkey=" + job.Key +
		"\nrequester=" + job.Requester.String() +
		"\nrequester_kind=" + job.RequesterKind +
		"\nfulfiller=" + job.Fulfiller.String() +
		"\ndeadline_height=" + strconv.FormatInt(job.DeadlineHeight, 10) +
		"\nsource=" + job.Source +
		"\nclause=" + job.Clause +
		"\nsource_sha256=" + job.SourceDigest +
		"\ngenerated_ms=" + job.GeneratedMs +
		"\nprompt_sha256=" + job.PromptDigest +
		"\nmode=" + job.Mode +
		"\nmodel=" + model +
		"\nindependent=" + job.Independent +
		"\nmodel_decision=" + job.ModelDecision +
		"\nanswer_hex=" + job.AnswerHex +
		"\naccepted=" + strconv.Itoa(accepted)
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
