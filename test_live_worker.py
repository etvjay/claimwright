import socket
import unittest
from unittest.mock import patch

import live_worker as worker


STATE = {"id": "9", "state": "pending", "prompt": "A prompt from realm"}
GOOD = {"model": worker.MODEL, "provider": "Azure",
        "usage": {"prompt_tokens": 12, "completion_tokens": 3, "cost": 0.000003},
        "choices": [{"finish_reason": "stop", "message": {"content": "actual answer"}}]}


class WorkerTests(unittest.TestCase):
    def test_relay_uses_realm_prompt_and_submits_actual_answer(self):
        observed = []
        def infer(prompt):
            observed.append(("prompt", prompt))
            return {"outcome": "response", "model": worker.MODEL, "content": "actual answer"}
        def submit(request_id, model, answer):
            observed.append(("submit", request_id, model, answer))
            return {"height": 7}
        result = worker.relay(STATE, infer, submit)
        self.assertEqual(observed, [("prompt", "A prompt from realm"),
                                    ("submit", "9", worker.MODEL, "actual answer".encode().hex())])
        self.assertEqual(result["transaction"]["height"], 7)

    def test_failed_outcomes_do_not_submit(self):
        for outcome in ("provider_error", "refusal", "timeout", "invalid_response"):
            with self.subTest(outcome=outcome):
                calls = []
                result = worker.relay(STATE, lambda prompt: {"outcome": outcome},
                                      lambda *args: calls.append(args))
                self.assertEqual(result["outcome"], outcome)
                self.assertEqual(calls, [])

    def test_openrouter_request_uses_prompt_and_limits(self):
        with patch.object(worker, "request", return_value=(200, GOOD)) as request:
            response = worker.provider_result(STATE["prompt"], "fake-key")
        self.assertEqual(response["outcome"], "response")
        payload = request.call_args.args[3]
        self.assertEqual(payload["messages"][0]["content"], STATE["prompt"])
        self.assertEqual(payload["max_completion_tokens"], 64)
        self.assertEqual(payload["provider"]["max_price"]["completion"], 0.40)
        self.assertFalse(payload["provider"]["allow_fallbacks"])
        self.assertEqual(request.call_count, 1)

    def test_provider_failures_are_distinct(self):
        cases = [
            ((429, {"error": {"code": 429}}), "provider_error"),
            ((200, {"choices": [{"finish_reason": "content_filter",
                                 "message": {"refusal": "no"}}]}), "refusal"),
            ((200, {"model": "wrong", "choices": GOOD["choices"]}), "invalid_response"),
        ]
        for response, expected in cases:
            with self.subTest(expected=expected), patch.object(worker, "request", return_value=response):
                self.assertEqual(worker.provider_result("hello", "fake-key")["outcome"], expected)
        with patch.object(worker, "request", side_effect=socket.timeout):
            self.assertEqual(worker.provider_result("hello", "fake-key")["outcome"], "timeout")

    def test_key_echo_is_rejected(self):
        body = dict(GOOD, choices=[{"finish_reason": "stop", "message": {"content": "fake-key"}}])
        with patch.object(worker, "request", return_value=(200, body)):
            self.assertEqual(worker.provider_result("hello", "fake-key")["outcome"], "invalid_response")

    def test_provider_field_does_not_echo_key(self):
        body = dict(GOOD, provider="fake-key")
        with patch.object(worker, "request", return_value=(200, body)):
            self.assertIsNone(worker.provider_result("hello", "fake-key")["upstream_provider"])

    def test_not_pending_never_calls_model(self):
        with self.assertRaises(worker.RelayError):
            worker.relay({"id": "1", "state": "fulfilled"}, lambda p: self.fail(), lambda *a: self.fail())


if __name__ == "__main__":
    unittest.main()
