// Package ledger is the append-only ledger primitive: accounted balances, a journal that is
// never edited, and a reconciliation check that recomputes every balance from the journal.
//
// What it proves: that every balance equals the sum of the entries recorded for it, that no
// posting is applied twice, and that only the controller of an account can move its balance.
//
// What it does not prove: that an entry describes something that happened in the world. A
// ledger is a record, not an oracle. Deposits are credits the caller asserts; nothing here
// validates a bank transfer, a chain transfer, or a unit of money.
package ledger

import (
	"strconv"
	"strings"
)

// Entry is one posting. Entries are appended, never modified or removed: a correction is
// another entry, and a reader can always see what was believed before the correction.
type Entry struct {
	Seq     int64
	Account string
	Amount  int64 // minor units; positive credits, negative debits
	Ref     string
	Memo    string
}

var (
	// controller is who may move an account's balance. Set once, when the account is opened.
	controller = map[string]address{}
	// journal is the source of truth: every posting, in the order it was accepted.
	journal = []Entry{}
	// balances is the derived view, maintained incrementally and checked against the journal.
	balances = map[string]int64{}
	// order keeps Render deterministic: map iteration order is not.
	order = []string{}
	// applied holds every posting key ever used, which is what makes a retry safe.
	applied = map[string]bool{}
)

const maxNameLen = 48
const maxRefLen = 96

func validName(name string) bool {
	if len(name) == 0 || len(name) > maxNameLen {
		return false
	}
	for i := 0; i < len(name); i++ {
		c := name[i]
		ascii := (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') || (c >= '0' && c <= '9')
		if !ascii && c != '-' && c != '_' {
			return false
		}
	}
	return true
}

func validKey(key string) bool {
	if len(key) == 0 || len(key) > maxRefLen {
		return false
	}
	for i := 0; i < len(key); i++ {
		if key[i] < 0x21 || key[i] > 0x7e {
			return false
		}
	}
	return true
}

// validMemo keeps a memo from forging a row in Render's table: a pipe, a newline or a control
// byte would let a caller write a line the ledger did not post.
func validMemo(memo string) bool {
	if len(memo) > maxRefLen {
		return false
	}
	for i := 0; i < len(memo); i++ {
		if memo[i] < 0x20 || memo[i] > 0x7e || memo[i] == '|' {
			return false
		}
	}
	return true
}

// caller is the transaction's previous realm: the user who signed, unless another realm
// relayed the call, in which case it is that realm. Authority is never inferred from a name.
func caller(cur realm) address {
	return cur.Previous().Address()
}

func credit(account string, amount int64, key, memo string) {
	journal = append(journal, Entry{Seq: int64(len(journal)), Account: account, Amount: amount,
		Ref: key, Memo: memo})
	balances[account] += amount
	applied[key] = true
}

// Open creates an account controlled by the caller. Opening an account twice by the same
// controller is a no-op; opening one somebody else controls is refused.
func Open(cur realm, name string) {
	if !validName(name) {
		panic("account name not allowed")
	}
	who := caller(cur)
	if existing, ok := controller[name]; ok {
		if existing != who {
			panic("account is controlled by another address")
		}
		return
	}
	controller[name] = who
	balances[name] = 0
	order = append(order, name)
}

// Deposit credits an account from outside the ledger. The caller must control the account. It
// records a claim, not a transfer: nothing here checks that the unit of money exists.
func Deposit(cur realm, name string, amount int64, key, memo string) {
	post(cur, name, amount, key, memo)
}

// Withdraw debits an account to outside the ledger, and refuses to go below zero.
func Withdraw(cur realm, name string, amount int64, key, memo string) {
	if amount <= 0 {
		panic("amount must be positive")
	}
	post(cur, name, -amount, key, memo)
}

// Transfer moves a balance between two accounted accounts in one transaction: either both legs
// are recorded or neither is, because a panic reverts the whole call.
func Transfer(cur realm, from, to string, amount int64, key, memo string) {
	requireNotPaused()
	if amount <= 0 {
		panic("amount must be positive")
	}
	if !validMemo(memo) {
		panic("memo not allowed")
	}
	requireControlled(cur, from)
	requireControlled(cur, to)
	if from == to {
		panic("transfer to the same account")
	}
	requireFresh(key)
	if balances[from] < amount {
		panic("insufficient balance")
	}
	credit(from, -amount, key, memo)
	// The destination leg shares the key, so a retry of the same transfer cannot post either leg.
	journal = append(journal, Entry{Seq: int64(len(journal)), Account: to, Amount: amount,
		Ref: key, Memo: memo})
	balances[to] += amount
}

func post(cur realm, name string, amount int64, key, memo string) {
	requireNotPaused()
	if amount == 0 {
		panic("amount must not be zero")
	}
	if !validMemo(memo) {
		panic("memo not allowed")
	}
	requireControlled(cur, name)
	requireFresh(key)
	if amount < 0 && balances[name] < -amount {
		panic("insufficient balance")
	}
	credit(name, amount, key, memo)
}

func requireControlled(cur realm, name string) {
	who, ok := controller[name]
	if !ok {
		panic("unknown account")
	}
	if who != caller(cur) {
		panic("caller does not control the account")
	}
}

func requireFresh(key string) {
	if !validKey(key) {
		panic("posting key not allowed")
	}
	if applied[key] {
		panic("duplicate key")
	}
}

// Balance is the recorded balance of one account.
func Balance(name string) int64 {
	return balances[name]
}

// Supply is the sum of every entry ever recorded: the credits that entered the ledger minus the
// debits that left it.
func Supply() int64 {
	var total int64
	for i := 0; i < len(journal); i++ {
		total += journal[i].Amount
	}
	return total
}

// SumBalances is the sum of the maintained balances. Audit compares it with the journal; the
// two are independent representations, and a disagreement is a bug, not a rounding question.
func SumBalances() int64 {
	var total int64
	for i := 0; i < len(order); i++ {
		total += balances[order[i]]
	}
	return total
}

// Audit recomputes every balance from the journal and refuses to agree with a derived balance
// that has drifted. It returns the number of entries it walked.
func Audit() int64 {
	recomputed := map[string]int64{}
	for i := 0; i < len(journal); i++ {
		recomputed[journal[i].Account] += journal[i].Amount
	}
	for i := 0; i < len(order); i++ {
		name := order[i]
		if recomputed[name] != balances[name] {
			panic("audit refused: balance disagrees with the journal for " + name)
		}
	}
	if len(recomputed) != len(order) {
		panic("audit refused: journal names an account that was never opened")
	}
	return int64(len(journal))
}

func Render(path string) string {
	var b strings.Builder
	if path == "" {
		b.WriteString("# Realm AI ledger\n\n")
		b.WriteString("entries=" + strconv.Itoa(len(journal)) + "\n")
		b.WriteString("accounts=" + strconv.Itoa(len(order)) + "\n")
		b.WriteString("supply=" + strconv.FormatInt(Supply(), 10) + "\n")
		b.WriteString("sum_of_balances=" + strconv.FormatInt(SumBalances(), 10) + "\n\n")
		for i := 0; i < len(order); i++ {
			name := order[i]
			b.WriteString(name + " balance=" + strconv.FormatInt(balances[name], 10) +
				" controller=" + controller[name].String() + "\n")
		}
		return b.String()
	}
	if _, ok := controller[path]; !ok {
		return "account not found: " + path + "\n"
	}
	b.WriteString("# " + path + "\n\n")
	b.WriteString("balance=" + strconv.FormatInt(balances[path], 10) + "\n")
	b.WriteString("controller=" + controller[path].String() + "\n\n")
	b.WriteString("| seq | amount | key | memo |\n|---|---|---|---|\n")
	for i := 0; i < len(journal); i++ {
		entry := journal[i]
		if entry.Account != path {
			continue
		}
		b.WriteString("| " + strconv.FormatInt(entry.Seq, 10) + " | " +
			strconv.FormatInt(entry.Amount, 10) + " | " + entry.Ref + " | " + entry.Memo + " |\n")
	}
	return b.String()
}
