// Payouts: a payment is a job. The payer authorizes once, asks for a payout by payee, amount,
// idempotency key and deadline, and settlement posts exactly one pair of journal legs under that
// key. Everything here goes through the registry in gno.land/p/realm-ai-lab/jobs — the ledger is
// the module's second consumer, and if the state machine were wrong for money it would have shown
// up in the evidence realm first.
package ledger

import (
	"fmt"

	jobrepo "gno.land/p/realm-ai-lab/jobs"
)

// Paid is the terminal word a payout carries. The registry keeps the vocabulary open on purpose;
// this is the one word money ends in.
const Paid = "paid"

const kindPayout = "payout"

// Payout is the money-shaped record beside the registry's state. The registry holds who may settle
// and whether they still may; this holds what the payer promised to the payee and where it goes.
type Payout struct {
	ID             int
	Payee          address
	PayeeAccount   string
	Amount         int64
	Key            string
	DeadlineHeight int64
}

var (
	payments    jobrepo.Registry
	payer       address
	payerAcct   string
	payoutTable []Payout
)

// AuthorizePayer names the one address allowed to request payouts, and the account it pays from.
//
// It is a one-time act: the first caller that controls account becomes the payer, and a second
// attempt is refused rather than quietly replacing them. A payout system whose payer can be
// reassigned by the next transaction is a payout system anybody can drain.
func AuthorizePayer(cur realm, account string) {
	if payer.String() != "" {
		panic("payer is already authorized")
	}
	requireControlled(cur, account)
	payer = caller(cur)
	payerAcct = account
}

// AuthorizedPayer is the recorded payer and its funding account, empty until AuthorizePayer ran.
func AuthorizedPayer() (string, string) {
	return payer.String(), payerAcct
}

func payoutIndex(id int) int {
	if id < 1 || id > len(payoutTable) || payoutTable[id-1].ID != id {
		panic("unknown payment")
	}
	return id - 1
}

// RequestPayout asks for money to move to payee, later, if the payee settles inside the deadline.
//
// Only the authorized payer may ask, and the refusal names the authority rather than reporting a
// generic abort — the difference between "you are not allowed" and "you are not the payer" is the
// difference between a dead end and an instruction.
func RequestPayout(cur realm, payee address, payeeAccount string, amount int64, key string, deadlineHeight int64) int {
	if caller(cur) != payer {
		panic("caller is not the authorized payer")
	}
	if payee.String() == "" {
		panic("payee must be named")
	}
	if payeeAccount == "" {
		panic("payee account must be named")
	}
	if amount <= 0 {
		panic("amount must be positive")
	}
	if deadlineHeight <= 0 {
		panic("deadline must be in the future")
	}
	// A retry returns the job it already made. The same key carrying a different promise is a
	// mistake, and paying it silently would pay an amount the payer never agreed to.
	for i := 0; i < len(payoutTable); i++ {
		p := payoutTable[i]
		if p.Key != key {
			continue
		}
		if p.Payee != payee || p.PayeeAccount != payeeAccount || p.Amount != amount ||
			p.DeadlineHeight != deadlineHeight {
			panic("idempotency key reused for a different payout")
		}
		return p.ID
	}
	id := payments.Request(payer, kindPayout, key, payee, deadlineHeight)
	payoutTable = append(payoutTable, Payout{ID: id, Payee: payee, PayeeAccount: payeeAccount,
		Amount: amount, Key: key, DeadlineHeight: deadlineHeight})
	return id
}

// SettlePayout posts the payment. The payee settles it; the payer never needs to be online for
// money it already promised, and nobody else can spend the payer's balance.
//
// The idempotency key is spent in the journal as well as in the registry, so a replayed
// transaction cannot post a second pair of legs even if the registry were bypassed.
func SettlePayout(cur realm, id int, height int64) {
	job := payments.Get(id)
	if caller(cur) != job.Fulfiller {
		panic("caller is not the payee")
	}
	if job.State != jobrepo.Pending {
		panic("payment is not pending")
	}
	if height > job.DeadlineHeight {
		panic("deadline passed")
	}
	p := payoutTable[payoutIndex(id)]
	if _, ok := controller[p.PayeeAccount]; !ok {
		panic("unknown payee account")
	}
	if balances[payerAcct] < p.Amount {
		panic("insufficient balance")
	}
	requireFresh(p.Key)
	credit(payerAcct, -p.Amount, p.Key, "payout")
	// The payee leg shares the key with the payer leg, exactly as Transfer does.
	journal = append(journal, Entry{Seq: int64(len(journal)), Account: p.PayeeAccount,
		Amount: p.Amount, Ref: p.Key, Memo: "payout"})
	balances[p.PayeeAccount] += p.Amount
	payments.Fulfill(id, caller(cur), p.Key, height, Paid)
}

// CancelPayout is the payer's own escape from a promise it no longer wants to keep.
func CancelPayout(cur realm, id int) {
	payments.Cancel(id, caller(cur))
}

// ExpirePayout records that the deadline went by.
//
// It is a separate call because a refusal reverts the transaction that produced it: a SettlePayout
// past the deadline can refuse or it can record the expiry, never both. Refusing is the safer half
// to give the caller who submitted late, because it tells them what happened.
func ExpirePayout(cur realm, id int, height int64) {
	payments.Expire(id, height)
}

// PayoutState is the registry's word for this payment: pending, paid, canceled or expired.
func PayoutState(id int) string {
	return payments.Get(id).State
}

// PayoutInfo returns what the payer promised. The value is a copy.
func PayoutInfo(id int) Payout {
	return payoutTable[payoutIndex(id)]
}

// PayoutCount is how many payment requests exist, retries included once.
func PayoutCount() int {
	return len(payoutTable)
}

// PaymentLegs are the journal entries that settled one payment, found by the key they share.
func PaymentLegs(id int) []Entry {
	key := payoutTable[payoutIndex(id)].Key
	legs := []Entry{}
	for i := 0; i < len(journal); i++ {
		if journal[i].Ref == key {
			legs = append(legs, journal[i])
		}
	}
	return legs
}

// ReconcilePayments answers two questions at once: whether every paid payment has its pair of legs,
// and whether any payment that is not paid has legs anyway. A settlement that appears twice, or not
// at all, makes unpaired non-zero.
func ReconcilePayments() string {
	paid := 0
	legs := 0
	unpaired := 0
	for i := 0; i < len(payoutTable); i++ {
		id := payoutTable[i].ID
		found := len(PaymentLegs(id))
		if payments.Get(id).State == Paid {
			paid++
			legs += found
			if found != 2 {
				unpaired++
			}
			continue
		}
		if found != 0 {
			unpaired++
		}
	}
	return fmt.Sprintf("payments=%d paid=%d legs=%d unpaired=%d", len(payoutTable), paid, legs, unpaired)
}
