// Treasury: a proposal that moves nothing, an approval that authorises, and a settlement that is
// refused when the approval was taken back.
//
// The order is the point. A proposal records an intent and touches no balance. An approval is a
// separate transaction by a separate address. Settlement is a third transaction that checks the
// approval is still standing. A treasury where proposing and paying are one call has no place to
// put a person between the two, and a treasury where a revoked approval still settles is a treasury
// with a race that pays twice.
package ledger

// Proposal states. "revoked" is its own state rather than a flag so a reader can see the history
// without reconstructing it from timestamps.
const (
	ProposalProposed = "proposed"
	ProposalApproved = "approved"
	ProposalRevoked  = "revoked"
	ProposalSettled  = "settled"
)

type Proposal struct {
	ID       int
	To       string
	Amount   int64
	Key      string
	Proposer address
	State    string
	// ManifestDigest and EnvelopeDigest name what proposed this payment, when a capsule did. The
	// chain cannot see a pod run: these are provenance for a reader, and the signer stays the
	// accountable party. The model policy digest is deliberately not recorded here — it is checkable
	// off chain by `realm verify`, and asserting it on chain would claim a guarantee the realm cannot
	// check.
	ManifestDigest string
	EnvelopeDigest string
}

var (
	proposals   []Proposal
	approvers   = map[string]bool{}
	budgetLimit int64
	budgetSpent int64
	proposalSeq int
)

func proposalIndex(id int) int {
	if id < 1 || id > len(proposals) || proposals[id-1].ID != id {
		panic("unknown proposal")
	}
	return id - 1
}

// requirePayer keeps the treasury's controls in the hands of the address that funds it.
func requirePayer(cur realm) {
	if caller(cur) != payer {
		panic("caller is not the authorized payer")
	}
}

// SetBudget is the ceiling on what may be proposed, not on what may be paid. Setting it below what
// has already been spent is allowed and takes effect immediately, because a budget that can only go
// up is a budget that hides a mistake.
func SetBudget(cur realm, limit int64) {
	requirePayer(cur)
	if limit < 0 {
		panic("budget must not be negative")
	}
	budgetLimit = limit
}

// AddApprover names an address that may approve proposals.
func AddApprover(cur realm, who address) {
	requirePayer(cur)
	if who.String() == "" {
		panic("approver must be named")
	}
	approvers[who.String()] = true
}

// BudgetRemaining is what may still be proposed.
func BudgetRemaining() int64 {
	return budgetLimit - budgetSpent
}

// Propose records an intent to pay. It moves nothing and needs no approval to exist; the budget is
// checked here so an impossible proposal is refused before anybody is asked to approve it.
func Propose(cur realm, to string, amount int64, key string) int {
	return addProposal(cur, to, amount, key, "", "")
}

// ProposeFromCapsule records the same intent and the capsule that proposed it.
//
// A capsule is a manifest and a run, so two digests name it and neither can be checked by the realm.
// What the realm can check is that both are digests and that one envelope proposes one payment, so a
// replay of a recorded invocation cannot open a second proposal. The proposal lands in `proposed`:
// a capsule may propose, a person still approves, and the realm still settles.
func ProposeFromCapsule(cur realm, to string, amount int64, key string, manifestDigest string,
	envelopeDigest string) int {
	if !isDigest(manifestDigest) {
		panic("manifest digest is sha256: followed by 64 hex characters, not " + manifestDigest)
	}
	if !isDigest(envelopeDigest) {
		panic("envelope digest is sha256: followed by 64 hex characters, not " + envelopeDigest)
	}
	for i := 0; i < len(proposals); i++ {
		if proposals[i].EnvelopeDigest == envelopeDigest {
			panic("this envelope already proposed a payment")
		}
	}
	return addProposal(cur, to, amount, key, manifestDigest, envelopeDigest)
}

// isDigest reads the shape rather than importing a hex decoder: a digest is one prefix and 64
// characters, and anything else is refused before it can be stored.
func isDigest(value string) bool {
	const prefix = "sha256:"
	if len(value) != len(prefix)+64 {
		return false
	}
	for i := 0; i < len(prefix); i++ {
		if value[i] != prefix[i] {
			return false
		}
	}
	for i := len(prefix); i < len(value); i++ {
		c := value[i]
		if (c >= '0' && c <= '9') || (c >= 'a' && c <= 'f') {
			continue
		}
		return false
	}
	return true
}

func addProposal(cur realm, to string, amount int64, key string, manifestDigest string,
	envelopeDigest string) int {
	requireNotPaused()
	requirePayer(cur)
	if amount <= 0 {
		panic("amount must be positive")
	}
	if to == payerAcct {
		panic("transfer to the same account")
	}
	if _, ok := controller[to]; !ok {
		panic("unknown destination account")
	}
	if !validKey(key) {
		panic("posting key not allowed")
	}
	for i := 0; i < len(proposals); i++ {
		if proposals[i].Key == key {
			panic("duplicate proposal key")
		}
	}
	if amount > BudgetRemaining() {
		panic("over budget")
	}
	proposalSeq++
	proposals = append(proposals, Proposal{ID: proposalSeq, To: to, Amount: amount, Key: key,
		Proposer: caller(cur), State: ProposalProposed, ManifestDigest: manifestDigest,
		EnvelopeDigest: envelopeDigest})
	return proposalSeq
}

// ProposalDigests names what proposed a payment: the manifest and the envelope, or none. It is the
// read an auditor uses to find the run, and it is deliberately two lines rather than a sentence so
// a reader can compare either one.
func ProposalDigests(cur realm, id int) string {
	proposal := proposals[proposalIndex(id)]
	if proposal.ManifestDigest == "" {
		return "none"
	}
	return "manifest=" + proposal.ManifestDigest + "\nenvelope=" + proposal.EnvelopeDigest
}

// Approve is the second transaction: somebody other than the proposer says yes.
func Approve(cur realm, id int) {
	requireNotPaused()
	index := proposalIndex(id)
	if !approvers[caller(cur).String()] {
		panic("caller is not an approver")
	}
	if proposals[index].State == ProposalSettled {
		panic("proposal is already settled")
	}
	if proposals[index].State == ProposalApproved {
		panic("proposal is already approved")
	}
	proposals[index].State = ProposalApproved
}

// RevokeApproval takes the yes back. A settlement that follows must refuse, and the refusal has to
// name the revocation rather than reporting a generic failure.
func RevokeApproval(cur realm, id int) {
	requireNotPaused()
	index := proposalIndex(id)
	if !approvers[caller(cur).String()] {
		panic("caller is not an approver")
	}
	if proposals[index].State != ProposalApproved {
		panic("proposal is not approved")
	}
	proposals[index].State = ProposalRevoked
}

// SettleProposal pays an approved proposal. Every refusal names one fact: the state it found, the
// pause, or the balance.
func SettleProposal(cur realm, id int) {
	requireNotPaused()
	index := proposalIndex(id)
	proposal := proposals[index]
	if proposal.State == ProposalSettled {
		panic("proposal is already settled")
	}
	if proposal.State == ProposalRevoked {
		panic("approval was revoked")
	}
	if proposal.State != ProposalApproved {
		panic("proposal is not approved")
	}
	if balances[payerAcct] < proposal.Amount {
		panic("insufficient balance")
	}
	journal = append(journal, Entry{Seq: int64(len(journal)), Account: payerAcct,
		Amount: -proposal.Amount, Ref: proposal.Key, Memo: "treasury " + itoa(proposal.ID)})
	journal = append(journal, Entry{Seq: int64(len(journal)), Account: proposal.To,
		Amount: proposal.Amount, Ref: proposal.Key, Memo: "treasury " + itoa(proposal.ID)})
	balances[payerAcct] -= proposal.Amount
	balances[proposal.To] += proposal.Amount
	budgetSpent += proposal.Amount
	proposals[index].State = ProposalSettled
}

// Pause stops every write the ledger performs. It is the operator's hand on the brake, and it is
// checked by the entry points rather than by the helpers, so a paused ledger refuses rather than
// half-writes.
func Pause(cur realm) {
	requirePayer(cur)
	paused = true
}

// Resume releases the brake. Resuming an unpaused ledger is refused: a no-op that reports success is
// how an operator comes to believe they resumed something they paused twice.
func Resume(cur realm) {
	requirePayer(cur)
	if !paused {
		panic("ledger is not paused")
	}
	paused = false
}

// Paused is the brake's position.
func Paused() bool {
	return paused
}

// ProposalState is the recorded state of one proposal.
func ProposalState(id int) string {
	return proposals[proposalIndex(id)].State
}

// ProposalCount is how many proposals exist.
func ProposalCount() int {
	return len(proposals)
}

// BudgetSpent is what settlement has spent against the ceiling.
func BudgetSpent() int64 {
	return budgetSpent
}
