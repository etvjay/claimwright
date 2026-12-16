"""Unit tests for the provisioning script's recovery from an interrupted fetch."""

import pathlib
import subprocess
import tempfile
import unittest

import setup


class SourceHeadTests(unittest.TestCase):
    def test_no_repository_is_none(self):
        with tempfile.TemporaryDirectory() as temporary:
            source = pathlib.Path(temporary) / "gno-src"
            source.mkdir()
            original = setup.SOURCE_DIR
            setup.SOURCE_DIR = source
            try:
                self.assertIsNone(setup.source_head())
            finally:
                setup.SOURCE_DIR = original

    def test_a_repository_without_head_is_none_not_an_exception(self):
        # A network drop during the 345 MB fetch leaves exactly this: .git exists,
        # nothing is committed. `git rev-parse HEAD` exits 128 here, and asking for
        # it with check=True made every later setup.py and verify.py run fail.
        with tempfile.TemporaryDirectory() as temporary:
            source = pathlib.Path(temporary) / "gno-src"
            source.mkdir()
            subprocess.run(["git", "init", "-q", str(source)], check=True)
            self.assertTrue((source / ".git").exists())
            original = setup.SOURCE_DIR
            setup.SOURCE_DIR = source
            try:
                self.assertIsNone(setup.source_head())
            finally:
                setup.SOURCE_DIR = original


if __name__ == "__main__":
    unittest.main()
