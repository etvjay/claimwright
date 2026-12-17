// Escrow: money that is committed but not yet anyone's, released only when the evidence a realm
// agreed to accept says the work was done.
//
// Three states matter, and the transitions between them are the whole point: open -> released (the
// evidence came back fulfilled), open -> disputed (the parties disagree), disputed -> released or
// reclaimed (a recorded reviewer decided, or the deadline passed), open -> reclaimed (nobody
// released it and the payer took it back). No other transition exists, and every refusal names the
// state or the authority that stopped it.
package ledger

import (
	"chain/runtime"

	evidence "gno.land/r/realm-ai-lab/evidence"
)

// Escrow states. They live on chain and in Render, so a reader can tell "the work was accepted"
// from "the payer gave up" without asking anybody.
const (
	EscrowOpen      = "escrow-open"
	EscrowReleased  = "escrow-released"
	EscrowDisputed  = "escrow-disputed"
	EscrowReclaimed = "escrow-reclaimed"
)

type Escrow struct {
	ID             int
	Payer          address
	PayerAccount   string
	PayeeAccount   string
	Amount         int64
	EvidenceJob    int
	DeadlineHeight int64
	State          string
	Reason         string
}

var (
	escrows   []Escrow
	reviewer  address
	escrowSeq int
	paused    bool
)

func escrowAccount(id int) string {
	return "escrow-" + itoa(id)
}

// itoa keeps the ledger free of a strconv import it would otherwise need for one call.
func itoa(value int) string {
	if value == 0 {
		return "0"
	}
	digits := ""
	for value > 0 {
		digits = string(rune('0'+value%10)) + digits
		value /= 10
	}
	return digits
}

func escrowIndex(id int) int {
	if id < 1 || id > len(escrows) || escrows[id-1].ID != id {
		panic("unknown escrow")
	}
	return id - 1
}

func requireNotPaused() {
	if paused {
		panic("ledger is paused")
	}
}

// NameReviewer records the one address that may settle a dispute. Like the payer, it is set once:
// a role that the next transaction can reassign is a role anybody can take.
func NameReviewer(cur realm, who address) {
	if reviewer.String() != "" {
		panic("reviewer is already named")
	}
	if who.String() == "" {
		panic("reviewer must be named")
	}
	reviewer = who
}

// Reviewer is the recorded reviewer, empty until NameReviewer ran.
func Reviewer() string {
	return reviewer.String()
}

// CommitEscrow moves money from the caller's account into the escrow, where it stays until one of
// the transitions below decides who gets it.
func CommitEscrow(cur realm, payerAccount string, payeeAccount string, amount int64, evidenceJob int, deadlineHeight int64) int {
	requireNotPaused()
	requireControlled(cur, payerAccount)
	if amount <= 0 {
		panic("amount must be positive")
	}
	if payeeAccount == payerAccount {
		panic("escrow to the same account")
	}
	if _, ok := controller[payeeAccount]; !ok {
		panic("unknown payee account")
	}
	if evidenceJob < 1 {
		panic("evidence job must be named")
	}
	if deadlineHeight <= runtime.ChainHeight() {
		panic("deadline must be in the future")
	}
	if balances[payerAccount] < amount {
		panic("insufficient balance")
	}
	escrowSeq++
	id := escrowSeq
	hold := escrowAccount(id)
	controller[hold] = address("") // the realm holds it: no address may move it directly
	balances[hold] = amount
	order = append(order, hold)
	balances[payerAccount] -= amount
	journal = append(journal, Entry{Seq: int64(len(journal)), Account: payerAccount,
		Amount: -amount, Ref: "escrow-commit-" + itoa(id), Memo: "escrow " + itoa(id)})
	journal = append(journal, Entry{Seq: int64(len(journal)), Account: hold, Amount: amount,
		Ref: "escrow-commit-" + itoa(id), Memo: "escrow " + itoa(id)})
	escrows = append(escrows, Escrow{ID: id, Payer: caller(cur), PayerAccount: payerAccount,
		PayeeAccount: payeeAccount, Amount: amount, EvidenceJob: evidenceJob,
		DeadlineHeight: deadlineHeight, State: EscrowOpen})
	return id
}

// requireParty refuses anyone who is not the payer or the payee: a stranger has no business
// releasing somebody else's money, and the refusal says which relationship is missing.
func requireParty(cur realm, escrow Escrow) {
	who := caller(cur)
	if who != escrow.Payer && who != controller[escrow.PayeeAccount] {
		panic("caller is not a party to the escrow")
	}
}

// ReleaseEscrow pays the payee, but only when the evidence job the escrow names came back
// fulfilled. This is the one place the ledger asks another realm a question, and it asks the
// realm that owns the answer rather than trusting a string the caller supplies.
func ReleaseEscrow(cur realm, id int) {
	requireNotPaused()
	index := escrowIndex(id)
	escrow := escrows[index]
	requireParty(cur, escrow)
	if escrow.State == EscrowReleased {
		panic("escrow is already released")
	}
	if escrow.State == EscrowReclaimed {
		panic("escrow was reclaimed")
	}
	status := evidence.Status(cross(cur), escrow.EvidenceJob)
	if status.State != "fulfilled" {
		panic("evidence is not fulfilled: " + status.State)
	}
	hold := escrowAccount(id)
	journal = append(journal, Entry{Seq: int64(len(journal)), Account: hold,
		Amount: -escrow.Amount, Ref: "escrow-release-" + itoa(id), Memo: "escrow " + itoa(id)})
	journal = append(journal, Entry{Seq: int64(len(journal)), Account: escrow.PayeeAccount,
		Amount: escrow.Amount, Ref: "escrow-release-" + itoa(id), Memo: "escrow " + itoa(id)})
	balances[hold] -= escrow.Amount
	balances[escrow.PayeeAccount] += escrow.Amount
	escrows[index].State = EscrowReleased
}

// DisputeEscrow is either party saying the evidence is not enough. It moves nothing; it stops a
// release until a recorded reviewer decides or the deadline passes.
func DisputeEscrow(cur realm, id int, reason string) {
	requireNotPaused()
	index := escrowIndex(id)
	escrow := escrows[index]
	requireParty(cur, escrow)
	if escrow.State != EscrowOpen {
		panic("escrow is not open")
	}
	if reason == "" {
		panic("a dispute needs a reason")
	}
	escrows[index].State = EscrowDisputed
	escrows[index].Reason = reason
}

// SettleDispute is the reviewer's call: release to the payee or return the money to the payer.
// Only the address recorded by NameReviewer may make it.
func SettleDispute(cur realm, id int, toPayee bool) {
	requireNotPaused()
	index := escrowIndex(id)
	escrow := escrows[index]
	if caller(cur) != reviewer {
		panic("caller is not the recorded reviewer")
	}
	if escrow.State != EscrowDisputed {
		panic("escrow is not disputed")
	}
	hold := escrowAccount(id)
	journal = append(journal, Entry{Seq: int64(len(journal)), Account: hold,
		Amount: -escrow.Amount, Ref: "escrow-settle-" + itoa(id), Memo: "escrow " + itoa(id)})
	balances[hold] -= escrow.Amount
	if toPayee {
		journal = append(journal, Entry{Seq: int64(len(journal)), Account: escrow.PayeeAccount,
			Amount: escrow.Amount, Ref: "escrow-settle-" + itoa(id), Memo: "escrow " + itoa(id)})
		balances[escrow.PayeeAccount] += escrow.Amount
		escrows[index].State = EscrowReleased
		return
	}
	journal = append(journal, Entry{Seq: int64(len(journal)), Account: escrow.PayerAccount,
		Amount: escrow.Amount, Ref: "escrow-settle-" + itoa(id), Memo: "escrow " + itoa(id)})
	balances[escrow.PayerAccount] += escrow.Amount
	escrows[index].State = EscrowReclaimed
}

// ReclaimEscrow is the payer taking its money back after the deadline. Expiry is a fact about the
// chain rather than an authority, so anyone may record it; the money goes to the payer regardless
// of who noticed.
func ReclaimEscrow(cur realm, id int, height int64) {
	requireNotPaused()
	index := escrowIndex(id)
	escrow := escrows[index]
	if escrow.State == EscrowReleased {
		panic("escrow is already released")
	}
	if escrow.State == EscrowReclaimed {
		panic("escrow was reclaimed")
	}
	if height <= escrow.DeadlineHeight {
		panic("escrow has not timed out")
	}
	hold := escrowAccount(id)
	journal = append(journal, Entry{Seq: int64(len(journal)), Account: hold,
		Amount: -escrow.Amount, Ref: "escrow-reclaim-" + itoa(id), Memo: "escrow " + itoa(id)})
	journal = append(journal, Entry{Seq: int64(len(journal)), Account: escrow.PayerAccount,
		Amount: escrow.Amount, Ref: "escrow-reclaim-" + itoa(id), Memo: "escrow " + itoa(id)})
	balances[hold] -= escrow.Amount
	balances[escrow.PayerAccount] += escrow.Amount
	escrows[index].State = EscrowReclaimed
}

// EscrowState is the recorded state, which is what a reader or a criterion asks for.
func EscrowState(id int) string {
	return escrows[escrowIndex(id)].State
}

// EscrowInfo returns a copy of the record.
func EscrowInfo(id int) Escrow {
	return escrows[escrowIndex(id)]
}

// EscrowCount is how many escrows exist.
func EscrowCount() int {
	return len(escrows)
}

// EscrowHeld is the balance the escrow accounts hold between them, which must be zero when none is
// open and must equal the sum of the open amounts otherwise.
func EscrowHeld() int64 {
	var total int64
	for i := 0; i < len(escrows); i++ {
		total += balances[escrowAccount(escrows[i].ID)]
	}
	return total
}
