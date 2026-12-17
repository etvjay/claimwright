// Package jobs is the job state machine every realm in this lab was starting to reimplement:
// request, fulfil, cancel, expire, and the refusals that make those five mean something.
//
// It owns no domain. Sources, digests, prompts, citations, answers and money are the calling
// realm's business, and the payload it stores here is opaque to it. State lives in the realm that
// imports this package (a package cannot hold its own), so authority checks and refusal messages
// happen inside that realm and a caller sees the same abort it would see from hand-written code.
package jobs

// Job is one request for work. The fields are the state machine's, not a domain's.
type Job struct {
	ID             int
	State          string
	Key            string
	Requester      address
	RequesterKind  string
	Fulfiller      address
	DeadlineHeight int64
	PayloadDigest  string
}

// States this package names itself. A fulfil carries the caller's own terminal word (see
// Fulfill); these four are the ones the state machine has to know to refuse the wrong caller.
const (
	Pending  = "pending"
	Accepted = "accepted"
	Canceled = "canceled"
	Expired  = "expired"
)

// Registry is held by the realm that imports the package:
//
//	var reg impl.Registry
//
// Thousands of jobs are expected, not millions, so an indexed slice beats a map here and keeps
// the state readable from Render in insertion order.
type Registry struct {
	LastID int
	Jobs   []Job
}

func (r *Registry) index(id int) int {
	if id < 1 || id > len(r.Jobs) || r.Jobs[id-1].ID != id {
		panic("unknown request")
	}
	return id - 1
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

// Request creates a pending job for requester and returns its id.
//
// The requester is a parameter rather than cur.Previous() because a package cannot mint realm
// context: the calling realm passes the address it has already established, and it is the realm's
// job to establish it from cur rather than from an argument.
//
// Repeating a request with the same key from the same requester returns the existing id and
// creates nothing. The same key from a different requester is a different request.
func (r *Registry) Request(requester address, kind, key string, fulfiller address, deadlineHeight int64) int {
	if fulfiller.String() == "" {
		panic("fulfiller must be named")
	}
	if deadlineHeight <= 0 {
		panic("deadline must be in the future")
	}
	if !validKey(key) {
		panic("invalid idempotency key")
	}
	if key != "" {
		for i := 0; i < len(r.Jobs); i++ {
			j := r.Jobs[i]
			if j.Key == key && j.Requester == requester && j.RequesterKind == kind {
				return j.ID
			}
		}
	}
	r.LastID++
	r.Jobs = append(r.Jobs, Job{
		ID:             r.LastID,
		State:          Pending,
		Key:            key,
		Requester:      requester,
		RequesterKind:  kind,
		Fulfiller:      fulfiller,
		DeadlineHeight: deadlineHeight,
	})
	return r.LastID
}

// KeyReused reports whether key was already spent by this requester on a different fulfiller or
// deadline. A caller that wants to refuse a replay with its own message asks this first; Request
// cannot tell a retry from a mistake, and refusing every repeat would break retries.
func (r *Registry) KeyReused(requester address, kind, key string, fulfiller address, deadlineHeight int64) bool {
	if key == "" {
		return false
	}
	for i := 0; i < len(r.Jobs); i++ {
		j := r.Jobs[i]
		if j.Key == key && j.Requester == requester && j.RequesterKind == kind {
			return j.Fulfiller != fulfiller || j.DeadlineHeight != deadlineHeight
		}
	}
	return false
}

// Fulfill records the caller's payload digest against a pending job and moves it to outcome.
//
// The outcome is the caller's word, not this package's: an evidence job ends "fulfilled" or
// "disputed", a payment ends "paid", and a registry that fixed the vocabulary would be a registry
// with a domain. It must not be Pending and must not be empty; that is the whole rule.
//
// Authority is checked before state: a stranger learns nothing about a job by probing it, and
// every refusal names one fact. The payload is opaque — what it means is the realm's business.
func (r *Registry) Fulfill(id int, caller address, payloadDigest string, height int64, outcome string) {
	i := r.index(id)
	j := &r.Jobs[i]
	if caller != j.Fulfiller {
		panic("unauthorized fulfiller")
	}
	if j.State != Pending {
		panic("job is not pending")
	}
	if height > j.DeadlineHeight {
		panic("deadline passed")
	}
	if outcome == "" || outcome == Pending {
		panic("outcome must be a terminal state")
	}
	j.State = outcome
	j.PayloadDigest = payloadDigest
}

// Cancel is the requester's own escape from a pending job, and nobody else's.
func (r *Registry) Cancel(id int, caller address) {
	i := r.index(id)
	j := &r.Jobs[i]
	if caller != j.Requester {
		panic("unauthorized requester")
	}
	if j.State != Pending {
		panic("job is not pending")
	}
	j.State = Canceled
}

// Expire records that a deadline passed. Anyone may call it: expiry is a fact about the chain
// rather than an authority, and a job that nobody should fulfil is better expired than pending
// forever. A caller that skips it has simply left the job pending, which Fulfill still refuses.
func (r *Registry) Expire(id int, height int64) {
	i := r.index(id)
	j := &r.Jobs[i]
	if j.State != Pending {
		panic("job is not pending")
	}
	if height <= j.DeadlineHeight {
		panic("deadline not reached")
	}
	j.State = Expired
}

// Get returns one job by id. The value is a copy: handing out a pointer to stored state would let
// a caller write it under its own authority.
func (r *Registry) Get(id int) Job {
	return r.Jobs[r.index(id)]
}

// Count returns how many jobs exist. Render uses it, and so does a realm that pages.
func (r *Registry) Count() int {
	return len(r.Jobs)
}
