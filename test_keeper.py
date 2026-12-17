import contextlib
import io
import json
import os
import tempfile
import unittest

import keeper


class WindowTests(unittest.TestCase):
    def test_due_window_matches_the_scheduler(self):
        self.assertEqual(keeper.due_window(60, 1797334500), "29955575")
        with self.assertRaises(ValueError):
            keeper.due_window(0, 0)

    def test_missed_windows_are_the_gaps_before_now(self):
        # Four windows of ten seconds: 0..9, 10..19, 20..29, 30..39. Ask at t=35 with jobs in
        # window 0 only: windows 1 and 2 were missed, window 3 is due rather than missed.
        missed = keeper.missed_windows(10, 0, 35, existing=["0"])
        self.assertEqual(missed, ["1", "2"])

    def test_missed_windows_are_empty_when_every_window_has_a_job(self):
        self.assertEqual(keeper.missed_windows(10, 0, 35, existing=["0", "1", "2"]), [])

    def test_since_after_now_is_refused(self):
        with self.assertRaises(ValueError):
            keeper.missed_windows(10, 40, 35, existing=[])


class PlanTests(unittest.TestCase):
    def test_due_window_is_requested_when_empty(self):
        decision = keeper.plan(60, 1797334500, existing=[])
        self.assertEqual(decision["due"], "29955575")
        self.assertEqual(decision["action"], "request")
        self.assertEqual(decision["missed"], [])

    def test_due_window_is_skipped_when_it_already_has_a_job(self):
        decision = keeper.plan(60, 1797334500, existing=["29955575"])
        self.assertEqual(decision["action"], "skip")
        self.assertEqual(decision["submit"], "")

    def test_gap_is_reported_with_the_due_window(self):
        # Three minutes of downtime is three windows with nothing in them; the fourth is due.
        decision = keeper.plan(60, 1797334500, existing=[], since=1797334500 - 60 * 3)
        self.assertEqual(decision["action"], "request")
        self.assertEqual(decision["missed"], ["29955572", "29955573", "29955574"])


class CliTests(unittest.TestCase):
    def run_cli(self, *args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = keeper.main(list(args))
        return code, out.getvalue()

    def test_cli_prints_the_gap_and_the_submission(self):
        code, text = self.run_cli("--interval", "60", "--now", "1797334680",
                                  "--since", "1797334500")
        self.assertEqual(code, 0)
        self.assertIn("missed=3", text)
        self.assertIn("missed_window=29955575 nothing was submitted for it", text)
        self.assertIn("missed_window=29955577 nothing was submitted for it", text)
        self.assertIn("submit window=29955578", text)

    def test_cli_records_its_decision(self):
        with tempfile.TemporaryDirectory() as directory:
            path = os.path.join(directory, "keeper.jsonl")
            code, _ = self.run_cli("--interval", "60", "--now", "1797334500", "--journal", path)
            self.assertEqual(code, 0)
            with open(path) as handle:
                entry = json.loads(handle.readline())
            self.assertEqual(entry["kind"], "decision")
            self.assertEqual(entry["due"], "29955575")
            self.assertEqual(entry["action"], "request")


if __name__ == "__main__":
    unittest.main()
