import json
import os
import subprocess
import sys
import tempfile
import unittest

import longjob


class JournalTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.path = os.path.join(self.dir.name, "journal.jsonl")
        self.journal = longjob.Journal(self.path)

    def tearDown(self):
        self.dir.cleanup()

    def run_job(self, job=7, steps=3, **kwargs):
        kwargs.setdefault("out", lambda *a: None)
        return longjob.run(self.journal, job, steps, **kwargs)

    def test_unknown_kind_is_refused(self):
        with self.assertRaises(ValueError):
            self.journal.append("finished")

    def test_run_records_claim_steps_and_one_completion(self):
        self.assertEqual(self.run_job(steps=3), "complete")
        self.assertEqual(len(self.journal.of_kind("claim", 7)), 1)
        self.assertEqual([e["step"] for e in self.journal.of_kind("step", 7)], [1, 2, 3])
        self.assertEqual(self.journal.completions(7), 1)

    def test_second_run_is_ignored_rather_than_completed_twice(self):
        self.run_job()
        self.assertEqual(self.run_job(), "already-complete")
        self.assertEqual(self.journal.completions(7), 1)
        ignored = self.journal.of_kind("ignored", 7)
        self.assertEqual(len(ignored), 1)
        self.assertEqual(ignored[0]["reason"], "already complete")

    def test_deadline_refuses_and_never_completes(self):
        self.assertEqual(self.run_job(deadline=100, now=200), "refused")
        self.assertEqual(self.journal.completions(7), 0)
        self.assertEqual(self.journal.refused(7), "deadline passed")
        self.assertIn("state=refused", self.journal.status(7))

    def test_status_reports_an_incomplete_job(self):
        self.journal.append("claim", job=7, pid=1, steps=3)
        self.journal.append("step", job=7, step=1, digest="x")
        self.assertIn("state=incomplete", self.journal.status(7))
        self.assertIn("steps=1", self.journal.status(7))

    def test_entries_are_one_json_object_per_line(self):
        self.run_job()
        with open(self.path) as handle:
            lines = handle.readlines()
        self.assertEqual(len(lines), 5)  # claim, three steps, one completion
        for line in lines:
            self.assertTrue(line.endswith("\n"))
            self.assertIn(json.loads(line)["kind"], longjob.KINDS)


class RestartTests(unittest.TestCase):
    """The restart is a real restart: a child process is killed and another one finishes the job."""

    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.path = os.path.join(self.dir.name, "journal.jsonl")

    def tearDown(self):
        self.dir.cleanup()

    def worker(self, *args):
        return subprocess.run([sys.executable, os.path.join(os.path.dirname(__file__), "longjob.py"),
                               "run", "--journal", self.path, *args],
                              capture_output=True, text=True)

    def test_killed_worker_restarts_to_exactly_one_completion(self):
        killed = self.worker("--job", "11", "--steps", "4", "--crash-after", "2")
        self.assertEqual(killed.returncode, 137, killed.stdout + killed.stderr)
        journal = longjob.Journal(self.path)
        self.assertEqual(journal.completions(11), 0)
        self.assertEqual(journal.last_step(11), 2)

        resumed = self.worker("--job", "11", "--steps", "4")
        self.assertEqual(resumed.returncode, 0, resumed.stdout + resumed.stderr)
        self.assertIn("resuming after step 2", resumed.stdout)
        self.assertEqual(journal.completions(11), 1)
        self.assertEqual([e["step"] for e in journal.of_kind("step", 11)], [1, 2, 3, 4])

        again = self.worker("--job", "11", "--steps", "4")
        self.assertEqual(again.returncode, 0)
        self.assertIn("already-complete", again.stdout)
        self.assertEqual(journal.completions(11), 1)

    def test_late_result_is_refused_by_the_worker(self):
        late = self.worker("--job", "12", "--steps", "2", "--deadline-unix", "100", "--now", "200")
        self.assertEqual(late.returncode, 1, late.stdout + late.stderr)
        self.assertIn("result=refused reason=deadline passed", late.stdout)
        journal = longjob.Journal(self.path)
        self.assertEqual(journal.completions(12), 0)
        self.assertEqual(journal.refused(12), "deadline passed")

    def test_two_runners_leave_one_completion(self):
        procs = [subprocess.Popen(
            [sys.executable, os.path.join(os.path.dirname(__file__), "longjob.py"),
             "run", "--journal", self.path, "--job", "13", "--steps", "30"],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) for _ in range(2)]
        for proc in procs:
            proc.communicate(timeout=60)
        journal = longjob.Journal(self.path)
        self.assertEqual(journal.completions(13), 1, journal.entries(13))


if __name__ == "__main__":
    unittest.main()
