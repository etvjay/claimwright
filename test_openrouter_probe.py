import io
import json
import socket
import unittest
from unittest.mock import patch

import openrouter_probe as probe


class Response:
    status = 200

    def __init__(self, body):
        self.body = io.BytesIO(json.dumps(body).encode())

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.body.close()

    def read(self, *args):
        return self.body.read(*args)


class Opener:
    def __init__(self, *responses):
        self.responses = list(responses)
        self.calls = []

    def open(self, request, timeout):
        self.calls.append(request)
        value = self.responses.pop(0)
        if isinstance(value, Exception):
            raise value
        return Response(value)


KEY_INFO = {"data": {"is_management_key": False, "limit": 1,
                     "limit_remaining": 1, "limit_reset": None,
                     "include_byok_in_limit": True}}
SUCCESS = {"model": probe.MODEL, "usage": {"prompt_tokens": 10, "completion_tokens": 3},
           "choices": [{"finish_reason": "stop",
                        "message": {"content": "realm-ai-ready"}}]}


class ProbeTests(unittest.TestCase):
    def test_response_and_single_capped_post(self):
        opener = Opener(KEY_INFO, SUCCESS)
        result = probe.probe("test-key", opener)
        self.assertEqual(result["outcome"], "response")
        self.assertEqual(result["content"], "realm-ai-ready")
        self.assertEqual(result["usage"]["completion_tokens"], 3)
        self.assertEqual(len(opener.calls), 2)
        self.assertEqual(opener.calls[0].get_method(), "GET")
        self.assertEqual(opener.calls[1].get_method(), "POST")
        payload = json.loads(opener.calls[1].data)
        self.assertEqual(payload["provider"]["max_price"]["completion"], 0.4)
        self.assertEqual(payload["max_completion_tokens"], 64)
        self.assertFalse(payload["provider"]["allow_fallbacks"])
        self.assertTrue(payload["provider"]["require_parameters"])

    def test_uncapped_key_never_posts(self):
        opener = Opener({"data": {"is_management_key": False, "limit": None,
                                  "limit_remaining": None, "limit_reset": None}})
        self.assertEqual(probe.probe("test-key", opener)["outcome"], "key_limit_not_acceptable")
        self.assertEqual(len(opener.calls), 1)

    def test_key_excluding_byok_never_posts(self):
        data = dict(KEY_INFO["data"], include_byok_in_limit=False)
        opener = Opener({"data": data})
        self.assertEqual(probe.probe("test-key", opener)["outcome"], "key_limit_not_acceptable")
        self.assertEqual(len(opener.calls), 1)

    def test_refusal_and_provider_error_remain_distinct(self):
        refusal = {"model": probe.MODEL, "choices": [
            {"finish_reason": "content_filter", "message": {"refusal": "blocked"}}]}
        self.assertEqual(probe.probe("test-key", Opener(KEY_INFO, refusal))["outcome"], "refusal")
        error = {"error": {"code": 429, "message": "rate limited"}}
        outcome = probe.probe("test-key", Opener(KEY_INFO, error))
        self.assertEqual((outcome["outcome"], outcome["error_code"]), ("provider_error", 429))

    def test_timeout_is_not_retried(self):
        opener = Opener(KEY_INFO, socket.timeout())
        result = probe.probe("test-key", opener)
        self.assertEqual(result["outcome"], "timeout")
        self.assertEqual(len(opener.calls), 2)
        self.assertIn("unknown", result["cost"])

    def test_noninteractive_does_not_send(self):
        with patch.object(probe.sys.stdin, "isatty", return_value=False):
            with self.assertRaises(SystemExit):
                probe.main()


if __name__ == "__main__":
    unittest.main()
