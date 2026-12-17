"""The application patterns a project can be scaffolded from.

PRODUCT.md lists the applications builders could create. Each is a business rule plus the
decisions it leaves to the application, not a different machine: the realm takes a job, a named
worker reports a measured value, the realm compares it to a threshold and records the outcome.
That shape is the starter's, and it is the same for every pattern on purpose — what changes is the
rule, the units, and the list of decisions the application still owns.

Every pattern also ships the same three shared authorities, because a job with one reporter and one
final answer is a job that cannot be staffed or argued with: the named fulfiller may delegate the act
under a grant that expires, a delegated report needs the countersigners the delegation named, and
either party may contest a decision once, before a named adjudicator, inside a window. The starter
ships the mechanism; naming the people is still the application's decision.

Adding a pattern is one entry here. Nothing else branches on the key.
"""

import collections

Pattern = collections.namedtuple(
    "Pattern",
    "key title purpose clause limit source roles decisions rejected_accept rejected_reject",
)


PATTERNS = collections.OrderedDict((pattern.key, pattern) for pattern in [
    Pattern(
        key="agreement",
        title="Measured value against a clause",
        purpose="Report one measured value against the agreement clause and let the realm decide "
                "the outcome.",
        clause="Accept the report if the measured value is at most 100.",
        limit=100,
        source="A named worker reports a measured value; nothing is fetched and no model is called.",
        roles={"requester": "opens the job", "worker": "the named fulfiller",
               "outsider": "proves refusal"},
        decisions=[
            "What the measured value actually is, and who is qualified to report it.",
            "Who adjudicates a contested decision, how long the contest window is worth, and what "
            "evidence the adjudicator accepts.",
            "Who countersigns a delegated report, how many of them must agree, and how long a "
            "delegation lasts.",
            "Whether a rejected or overturned report can be re-reported, and by whom.",
        ],
        rejected_accept="Sensor read {observed} units, within the clause limit of {limit}.",
        rejected_reject="Sensor read {observed} units, over the clause limit of {limit}.",
    ),
    Pattern(
        key="milestone-payout",
        title="Evidence-backed milestone payout",
        purpose="Hold a milestone open until evidence meets the clause, then let the application "
                "settle by its own rule.",
        clause="Release the milestone if the verified completion is at least 90 percent.",
        limit=90,
        source="A verifier reports the verified completion percentage for one milestone.",
        roles={"requester": "owns the milestone", "worker": "the verifying fulfiller",
               "outsider": "proves refusal"},
        decisions=[
            "Who adjudicates a contested completion, on what evidence, and how long after the "
            "decision a contest is still allowed.",
            "Which asset settles, who may withdraw, and what the refund rule is.",
            "Whether partial completion releases anything, and whether approvals can be revoked.",
            "What happens if the verifier is unavailable before the deadline.",
        ],
        rejected_accept="Verified completion {observed} percent, at or above the 90 percent clause.",
        rejected_reject="Verified completion {observed} percent, below the 90 percent clause.",
    ),
    Pattern(
        key="treasury",
        title="Policy-checked treasury proposal",
        purpose="Let a capsule prepare a policy-checked proposal and require an approver before "
                "anything settles.",
        clause="Approve the proposal if the requested amount is at most 5000 in budget units.",
        limit=5000,
        source="A capsule reports the requested amount for one proposal; the approver's decision is "
               "a separate step the starter does not model.",
        roles={"requester": "prepares the proposal", "worker": "the policy-checking capsule",
               "outsider": "proves refusal"},
        decisions=[
            "Who approves, with what threshold, and whether two approvals are required.",
            "What the budget limit is, and what happens when it is exhausted.",
            "Who holds custody, and how revocation and emergency stop work.",
        ],
        rejected_accept="Requested {observed} units, inside the 5000 unit policy limit.",
        rejected_reject="Requested {observed} units, outside the 5000 unit policy limit.",
    ),
    Pattern(
        key="fact-dashboard",
        title="Public fact or risk dashboard",
        purpose="Report a public measurement on a schedule so a reader can see the value, its "
                "freshness and whether an action is gated.",
        clause="Gate the action if the reported risk index is at most 60.",
        limit=60,
        source="A scheduled job reads one public feed and reports the risk index it measured.",
        roles={"requester": "schedules the window", "worker": "the fetching fulfiller",
               "outsider": "proves refusal"},
        decisions=[
            "Which publishers are trusted, and how many sources must corroborate a value.",
            "How stale a value may be before it blocks an action.",
            "Whether a source outage blocks, warns, or passes through.",
        ],
        rejected_accept="Risk index {observed}, at or under the gate of 60.",
        rejected_reject="Risk index {observed}, over the gate of 60.",
    ),
    Pattern(
        key="review-workflow",
        title="Research and review workflow",
        purpose="Record a typed decision over submitted artefacts, with the evidence kept beside "
                "the decision.",
        clause="Accept the review if the number of open findings is at most 2.",
        limit=2,
        source="A reviewer reports the open-finding count for one submission.",
        roles={"requester": "submits the artefact", "worker": "the reviewing fulfiller",
               "outsider": "proves refusal"},
        decisions=[
            "Which decisions are advisory and which are binding.",
            "Who may override a decision, and what is retained as evidence.",
            "Whether a follow-up job is opened automatically on rejection.",
        ],
        rejected_accept="Review found {observed} open findings, inside the limit of 2.",
        rejected_reject="Review found {observed} open findings, over the limit of 2.",
    ),
])


def get(key):
    """Return one pattern, or None when the key is not in the catalogue."""
    return PATTERNS.get(key)


def observed_values(pattern):
    """The two values the starter uses to prove the rule both ways.

    Half the threshold is inside it for every pattern, and one above is outside it, so the realm
    test, the fixtures and the chain assertion agree whatever threshold the pattern sets.
    """
    accept = max(1, pattern.limit // 2)
    return accept, pattern.limit + 1


def values(pattern):
    """The template values one pattern contributes to a scaffolded project."""
    accept, reject = observed_values(pattern)
    return {
        "__ACCEPT_OBSERVED__": str(accept),
        "__REJECT_OBSERVED__": str(reject),
        "__PATTERN_KEY__": pattern.key,
        "__PATTERN_TITLE__": pattern.title,
        "__PURPOSE__": pattern.purpose,
        "__CLAUSE__": pattern.clause,
        "__LIMIT__": str(pattern.limit),
        "__SOURCE__": pattern.source,
        "__DECISIONS__": "\n".join("- " + item for item in pattern.decisions),
        "__ACCEPT_ANSWER__": pattern.rejected_accept.format(observed=accept, limit=pattern.limit),
        "__REJECT_ANSWER__": pattern.rejected_reject.format(observed=reject, limit=pattern.limit),
    }


def render_show(pattern):
    """The text `realm patterns show <key>` prints: everything a reader needs to judge the fit."""
    roles = "\n".join(f"  {name}: {role}" for name, role in pattern.roles.items())
    decisions = "\n".join(f"  - {item}" for item in pattern.decisions)
    return (
        f"{pattern.key} — {pattern.title}\n"
        f"purpose: {pattern.purpose}\n"
        f"clause: {pattern.clause}\n"
        f"threshold: {pattern.limit}\n"
        f"source: {pattern.source}\n"
        f"roles:\n{roles}\n"
        f"the application must still decide:\n{decisions}\n"
        "the starter's rule is deterministic and identical in shape for every pattern: a measured\n"
        "value against a threshold. It moves no value, holds no custody and calls no model.\n"
        "it ships three shared authorities: a grant that lets a delegate report without deciding,\n"
        "a countersignature set a delegated report must satisfy, and one contest per decision\n"
        "before a named adjudicator and a deadline. Naming those people is the application's call.\n"
        "the worker that submits is an authorized relay, not an attested one.\n"
    )


def render_list():
    lines = ["patterns:"]
    for pattern in PATTERNS.values():
        lines.append(f"  {pattern.key:<18} {pattern.title}")
        lines.append(f"  {'':<18} {pattern.purpose}")
    lines.append("scaffold one with: realm init <dir> --pattern <key>")
    return "\n".join(lines) + "\n"
