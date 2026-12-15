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


if __name__ == "__main__":
    unittest.main()
