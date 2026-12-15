import json
import unittest

import evidence_worker as worker


NOW = 1797276000000
STATE = {"id": "1", "state": "pending", "clause": worker.CLAUSE, "source": worker.SOURCE}


def fixture(magnitudes, generated=NOW):
    return json.dumps({
        "type": "FeatureCollection",
        "metadata": {"generated": generated, "count": len(magnitudes),
                     "url": worker.SOURCE, "status": 200},
        "features": [{"properties": {"mag": mag, "time": generated - 1000}}
                     for mag in magnitudes],
    }).encode()


def response(decision):
    return {"outcome": "response", "model": worker.MODEL,
            "content": json.dumps({"decision": decision, "reason": "USGS feed supports this."})}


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

    def test_prompt_and_snapshot_bindings(self):
        raw = fixture([5.5])
        facts = worker.validate_source(raw, worker.SOURCE, NOW)
        prompt = worker.make_prompt(worker.CLAUSE, worker.SOURCE, facts)
        calls = []
        for source_sha, prompt_sha in [("0" * 64, worker.digest(prompt.encode())),
                                       (worker.digest(raw), "0" * 64)]:
            with self.assertRaises(worker.EvidenceError):
                worker.relay(STATE, source_sha, prompt_sha, raw, NOW, "fixture",
                             lambda p: calls.append("inference"), lambda *a: calls.append("submit"))
        self.assertEqual(calls, [])

    def test_failures_never_submit(self):
        raw = fixture([5.5])
        prompt = worker.make_prompt(worker.CLAUSE, worker.SOURCE, worker.validate_source(raw, worker.SOURCE, NOW))
        for answer in ({"outcome": "timeout"}, {"outcome": "provider_error"},
                       {"outcome": "refusal"}, {"outcome": "response", "model": worker.MODEL,
                                                "content": "invalid JSON"}):
            with self.subTest(answer=answer):
                calls = []
                result = worker.relay(STATE, worker.digest(raw), worker.digest(prompt.encode()),
                                      raw, NOW, "fixture", lambda p: answer,
                                      lambda *args: calls.append(args))
                self.assertNotEqual(result["outcome"], "response")
                self.assertEqual(calls, [])

    def test_mismatch_is_recorded_not_rewritten(self):
        raw = fixture([5.5])
        prompt = worker.make_prompt(worker.CLAUSE, worker.SOURCE, worker.validate_source(raw, worker.SOURCE, NOW))
        calls = []
        result = worker.relay(STATE, worker.digest(raw), worker.digest(prompt.encode()), raw,
                              NOW, "fixture", lambda p: response("no_review"),
                              lambda *args: calls.append(args) or {"height": 5})
        self.assertFalse(result["match"])
        self.assertEqual(calls[0][5:7], ("review", "no_review"))
        self.assertEqual(json.loads(calls[0][7])["decision"], "no_review")

    def test_matching_result_preserves_source_and_prompt(self):
        raw = fixture([5.6])
        facts = worker.validate_source(raw, worker.SOURCE, NOW)
        prompt = worker.make_prompt(worker.CLAUSE, worker.SOURCE, facts)
        prompts, submissions = [], []
        def infer(value):
            prompts.append(value)
            return response("review")
        result = worker.relay(STATE, worker.digest(raw), worker.digest(prompt.encode()), raw,
                              NOW, "fixture", infer,
                              lambda *args: submissions.append(args) or {"height": 5})
        self.assertEqual(prompts, [prompt])
        self.assertTrue(result["match"])
        self.assertEqual(submissions[0][1], worker.digest(raw))
        self.assertEqual(submissions[0][3], worker.digest(prompt.encode()))


if __name__ == "__main__":
    unittest.main()
