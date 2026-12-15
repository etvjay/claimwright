import json
import unittest

import evidence_worker as worker


NOW = 1797276000000
QUOTE = '"mag": 5.5'


def fixture(magnitudes, generated=NOW):
    return json.dumps({
        "type": "FeatureCollection",
        "metadata": {"generated": generated, "count": len(magnitudes),
                     "url": worker.SOURCE, "status": 200},
        "features": [{"properties": {"mag": mag, "time": generated - 1000}}
                     for mag in magnitudes],
    }).encode()


def state(sources=(worker.SOURCE,)):
    value = {"id": "1", "state": "pending", "clause": worker.CLAUSE,
             "source_count": str(len(sources))}
    for index, source in enumerate(sources, start=1):
        value["source_" + str(index)] = source
        value["source_sha256_" + str(index)] = ""
    return value


def answer(decision, citations=None):
    return {"outcome": "response", "model": worker.MODEL,
            "content": json.dumps({
                "decision": decision,
                "reason": "USGS feed supports this.",
                "citations": [{"id": "S1", "quote": QUOTE}] if citations is None else citations,
            })}


def prompt_for(raws, sources=(worker.SOURCE,)):
    items = worker.evidence_items(list(sources), raws, NOW)
    return worker.make_prompt(items)


def bindings(raw):
    return [worker.digest(raw)]


class EvidenceTests(unittest.TestCase):
    def test_both_sides_equality_and_empty(self):
        for mags, expected, count in [([5.4], "no_review", 0), ([5.5], "review", 1),
                                      ([5.6], "review", 1), ([], "no_review", 0)]:
            with self.subTest(mags=mags):
                facts = worker.validate_source(fixture(mags), worker.SOURCE, NOW)
                self.assertEqual((facts["decision"], facts["qualifying_count"]), (expected, count))

    def test_malformed_missing_and_count_mismatch(self):
        for raw in (b"not json", fixture([None]),
                    fixture([5.5]).replace(b'"count": 1', b'"count": 2'),
                    fixture([5.5]).replace(worker.SOURCE.encode(), b"https://example.com")):
            with self.subTest(raw=raw[:30]), self.assertRaises(worker.EvidenceError):
                worker.validate_source(raw, worker.SOURCE, NOW)

    def test_stale_future_and_outside_window(self):
        bad = [fixture([5.5], NOW - worker.MAX_AGE_MS - 1),
               fixture([5.5], NOW + 60001)]
        item = json.loads(fixture([5.5]))
        item["features"][0]["properties"]["time"] = NOW - 86_400_001
        bad.append(json.dumps(item).encode())
        for raw in bad:
            with self.subTest(raw=raw[:30]), self.assertRaises(worker.EvidenceError):
                worker.validate_source(raw, worker.SOURCE, NOW)

    def test_source_allowlist(self):
        with self.assertRaises(worker.EvidenceError):
            worker.validate_source(fixture([5.5]), "https://example.com/feed.json", NOW)
        with self.assertRaises(worker.EvidenceError):
            worker.parse_sources("https://example.com/feed.json")
        with self.assertRaises(worker.EvidenceError):
            worker.parse_sources(",".join([worker.SOURCE] * 4))
        with self.assertRaises(worker.EvidenceError):
            worker.parse_sources(worker.SOURCE + "," + worker.SOURCE)
        self.assertEqual(worker.parse_sources(worker.SOURCE + "," + worker.SOURCE_M25),
                         [worker.SOURCE, worker.SOURCE_M25])

    def test_prompt_and_snapshot_bindings(self):
        raw = fixture([5.5])
        prompt = prompt_for([raw])
        calls = []
        bad_cases = [(["0" * 64], worker.digest(prompt.encode())),
                     (bindings(raw), "0" * 64)]
        for digests, prompt_digest in bad_cases:
            with self.subTest(digests=digests), self.assertRaises(worker.EvidenceError):
                worker.relay(state(), digests, prompt_digest, [raw], NOW, "fixture",
                             lambda p: calls.append("inference"), lambda *a: calls.append("submit"))
        self.assertEqual(calls, [])

    def test_failures_never_submit(self):
        raw = fixture([5.5])
        prompt = prompt_for([raw])
        rejected = [
            {"outcome": "timeout"}, {"outcome": "provider_error"}, {"outcome": "refusal"},
            {"outcome": "response", "model": worker.MODEL, "content": "invalid JSON"},
            answer("review", citations=[]),
            answer("review", citations=[{"id": "S9", "quote": QUOTE}]),
            answer("review", citations=[{"id": "S1", "quote": "mag 9.9"}]),
            answer("review", citations=[{"id": "S1", "quote": QUOTE}, {"id": "S1", "quote": QUOTE}]),
            answer("review", citations=[{"id": "S1", "quote": "abc"}]),
            # whitespace is not evidence: normalize() removes it, and "" is a
            # substring of every source, so a blank quote would verify anywhere
            answer("review", citations=[{"id": "S1", "quote": "     "}]),
            answer("review", citations=[{"id": "S1", "quote": " \t\n  "}]),
        ]
        for response in rejected:
            with self.subTest(response=str(response)[:60]):
                calls = []
                result = worker.relay(state(), bindings(raw), worker.digest(prompt.encode()),
                                      [raw], NOW, "fixture", lambda p: response,
                                      lambda *args: calls.append(args))
                self.assertNotEqual(result["outcome"], "response")
                self.assertEqual(calls, [])

    def test_prepare_takes_the_feeds_it_is_asked_for(self):
        self.assertEqual(worker.requested_sources([]), [worker.SOURCE])
        self.assertEqual(worker.requested_sources([worker.SOURCE_M25]), [worker.SOURCE_M25])
        raw = fixture([5.5])
        quiet = json.dumps({
            "type": "FeatureCollection",
            "metadata": {"generated": NOW, "count": 1, "url": worker.SOURCE_M25, "status": 200},
            "features": [{"properties": {"mag": 2.6, "time": NOW - 1000}}],
        }).encode()
        prepared = worker.prepare([worker.SOURCE, worker.SOURCE_M25], [raw, quiet], NOW)
        self.assertEqual(prepared["sources"], [worker.SOURCE, worker.SOURCE_M25])
        self.assertEqual(len(prepared["source_sha256"]), 2)

    def test_multi_source_decision_and_citations(self):
        raw = fixture([5.5])
        quiet = json.dumps({
            "type": "FeatureCollection",
            "metadata": {"generated": NOW, "count": 1, "url": worker.SOURCE_M25, "status": 200},
            "features": [{"properties": {"mag": 2.6, "time": NOW - 1000}}],
        }).encode()
        items = worker.evidence_items([worker.SOURCE, worker.SOURCE_M25], [raw, quiet], NOW)
        self.assertEqual(worker.combined_decision(items), "review")
        self.assertEqual([item["id"] for item in items], ["S1", "S2"])
        response = answer("review", citations=[
            {"id": "S1", "quote": QUOTE}, {"id": "S2", "quote": '"mag": 2.6'}])
        validated = worker.validate_answer(response, items)
        self.assertEqual(validated["citations"], 2)

    def test_mismatch_is_recorded_not_rewritten(self):
        raw = fixture([5.5])
        prompt = prompt_for([raw])
        calls = []
        result = worker.relay(state(), bindings(raw), worker.digest(prompt.encode()), [raw],
                              NOW, "fixture", lambda p: answer("no_review"),
                              lambda *args: calls.append(args) or {"height": 5})
        self.assertFalse(result["match"])
        self.assertEqual(calls[0][5:7], ("review", "no_review"))
        self.assertEqual(calls[0][7], 1)
        self.assertEqual(json.loads(calls[0][8])["decision"], "no_review")

    def test_matching_result_preserves_source_and_prompt(self):
        raw = fixture([5.6])
        prompt = prompt_for([raw])
        prompts, submissions = [], []
        def infer(value):
            prompts.append(value)
            return answer("review", citations=[{"id": "S1", "quote": '"mag": 5.6'}])
        result = worker.relay(state(), bindings(raw), worker.digest(prompt.encode()), [raw],
                              NOW, "fixture", infer,
                              lambda *args: submissions.append(args) or {"height": 5})
        self.assertEqual(prompts, [prompt])
        self.assertTrue(result["match"])
        self.assertEqual(submissions[0][1], [worker.digest(raw)])
        self.assertEqual(submissions[0][3], worker.digest(prompt.encode()))


if __name__ == "__main__":
    unittest.main()
