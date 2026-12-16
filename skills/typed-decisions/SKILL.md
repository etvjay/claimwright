---
name: typed-decisions
description: Record a decision as a value a realm can act on — a class, a score, or a refusal — instead of prose a realm cannot parse. Use when a worker or an in-VM scorer returns a judgment, when a reviewer asks which number the decision came from, or when "it refused" and "it scored low" are being treated as the same failed call.
---

# typed-decisions

A decision has three shapes, and they are not interchangeable: a **class** (which side of a
threshold), a **score** (how far from it), and a **refusal** (no decision was made). A realm can
compare integers and store a class. It cannot read a paragraph, and it cannot tell a model's
refusal from a model's low score unless the worker says which happened.

The discipline is smaller than it sounds: pin the scoring function, publish golden vectors, keep
the threshold visible, and make refusal its own outcome rather than a zero.

## Pinned reference

- [`inference/inference.gno`](../../inference/inference.gno) — `Score(x [8]int64) int64` and
  `Classify(x) bool`. The weights are fixed in code; an input outside `[-8192, 8192]` panics with
  `input out of range` instead of being clipped or scored.
- [`inference/inference_test.gno`](../../inference/inference_test.gno) — the four golden vectors,
  run by the pinned test entry point.
- [`CRITERIA.md`](../../CRITERIA.md), section *In-VM model inference* — the classifier is
  explicitly labelled synthetic, the result must come from the Gno test entry point and not a
  reimplementation, and it is never a claim about model quality.
- `verify.py`'s `offline-fixture` gate records the same vectors in the rebuild read.

## Working example

[`examples/golden-vectors.sh`](examples/golden-vectors.sh) runs the shipped package's own test in
the pinned VM. The number that matters is the boundary: the score is `-256*1024 + w·x`, and a
score of exactly `0` classifies as true.

```sh
sh skills/typed-decisions/examples/golden-vectors.sh
```

Observed (exit 0):

```text
zero score=-262144 class=false
positive score=786432 class=true
threshold score=0 class=true
negative weight score=-786432 class=false
```

Why these four: all-zero input proves the bias term alone; `[1024]` proves the first weight;
`[256]` lands exactly on the threshold, which is where two implementations usually disagree;
`[0, 1024]` proves the second weight is negative. A classifier with one vector is a classifier
nobody can re-derive.

## Failing example

[`examples/out-of-range-refused.sh`](examples/out-of-range-refused.sh) calls the same shipped
`Score` with `8193`, one past the declared range.

```sh
sh skills/typed-decisions/examples/out-of-range-refused.sh
```

Observed (exit 1):

```text
refused: input out of range
no class and no score were produced for 8193; the caller got a refusal
```

The refusal is a panic, and it is deliberate: clipping `8193` to the range would invent a value
nobody chose, and returning `0` would make "outside the domain" indistinguishable from "exactly at
the threshold". A caller that receives a refusal has to handle it; there is no default to fall
into.

## In a realm

A worker that runs this classifier submits `{"class": true, "score": 786432}` — two integers and
a boolean, each traceable to the input. The realm stores the class, the score, the input digest and
the source, so a reviewer recomputes the score from the submitted input and compares. The prose
reason, if any, is evidence text, never the decision.

| Worker sends | Realm records | Reviewer can check |
| --- | --- | --- |
| class + score + input digest | the class it acted on | the score, by rerunning the pinned function |
| class only | a claim | nothing about how far from the threshold it was |
| a refusal | no decision, with the reason | that the input was outside the domain |
| free text | nothing usable | not that a decision was made at all |

## What this does not prove

- That the classifier is good. The weights are constants in a demo package; the score is not a
  probability, is not calibrated, and says nothing about accuracy on your data.
- That a model was involved. This is an in-VM linear classifier, and the live-provider path is a
  separate, labelled case in `CRITERIA.md`.
- That the input is true. The classifier scores the bytes it is given; projection and source
  digests are what tie those bytes to a document, and they are a different tool.
- That a typed LLM adapter exists. `PRODUCT.md` describes one (choice, score, refusal, citations as
  evidence references); it is not built. This skill documents the contract that adapter has to
  honor, with the shipped classifier as the runnable case.
