import contextlib
import io
import sys
import unittest

import scheduler


class WindowTests(unittest.TestCase):
    def test_window_boundaries(self):
        self.assertEqual(scheduler.window_id(60, 0), "0")
        self.assertEqual(scheduler.window_id(60, 59), "0")
        self.assertEqual(scheduler.window_id(60, 60), "1")
        self.assertEqual(scheduler.window_id(3600, 3599), "0")

    def test_invalid_inputs(self):
        for interval in (0, -1):
            with self.subTest(interval=interval), self.assertRaises(ValueError):
                scheduler.window_id(interval, 0)
        with self.assertRaises(ValueError):
            scheduler.window_id(60, -1)


class PlanTests(unittest.TestCase):
    def test_plan(self):
        self.assertEqual(scheduler.plan([], "10"), "request")
        self.assertEqual(scheduler.plan(["9", "10"], "10"), "skip")
        self.assertEqual(scheduler.plan(["9"], "10"), "request")

    def test_restart_repeats_nothing(self):
        window = scheduler.window_id(60, 1_797_336_000)
        self.assertEqual(scheduler.plan([window], window), "skip")


class CommandLineTests(unittest.TestCase):
    def run_cli(self, *argv):
        previous = sys.argv
        sys.argv = ["scheduler.py", *argv]
        captured = io.StringIO()
        try:
            with contextlib.redirect_stdout(captured):
                scheduler.main()
        finally:
            sys.argv = previous
        return captured.getvalue()

    def test_a_pasted_key_list_is_trimmed(self):
        # 1797336000 falls in window 499260. The second key of the pasted list is the one
        # under test, because the first would match with or without the trim: without it the
        # second key is " 499260", which a window id is not.
        self.assertIn("action=request", self.run_cli("--interval", "3600", "--now",
                                                     "1797336000", "--existing",
                                                     "499259, 499261"))
        self.assertIn("action=skip", self.run_cli("--interval", "3600", "--now",
                                                  "1797336000", "--existing",
                                                  "499259, 499260"))
        self.assertIn("window=499260", self.run_cli("--interval", "3600", "--now",
                                                    "1797336000", "--existing",
                                                    " 499260"))

    def test_an_empty_list_requests(self):
        self.assertIn("action=request", self.run_cli("--interval", "3600",
                                                     "--now", "1797336000"))


if __name__ == "__main__":
    unittest.main()
