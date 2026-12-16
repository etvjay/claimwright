"""Unit tests for the toolkit: capsule rules, project layout, redaction, case parsing.

Nothing here starts a node or touches a keybase with keys in it; the chain
assertions run under `realm test`, and the toolkit's own behaviour is split so
that the parts that can be checked offline are checked offline.
"""

import contextlib
import io
import json
import re
import os
import pathlib
import tempfile
import unittest

from realm import capsule, chain, cli, evalharness, project, toolchain

STARTER = pathlib.Path(__file__).resolve().parent / "realm" / "templates" / "agreement"


def starter_manifest():
    return json.loads((STARTER / "capsule.json").read_text())


class CapsuleTests(unittest.TestCase):
    def test_the_shipped_manifest_is_valid(self):
        self.assertEqual(capsule.validate(starter_manifest()), [])

    def test_transaction_authority_is_refused(self):
        manifest = starter_manifest()
        manifest["capabilities"]["chain"]["transaction_authority"] = True
        problems = capsule.validate(manifest)
        self.assertTrue(any("transaction authority" in problem for problem in problems), problems)

    def test_custody_is_refused(self):
        manifest = starter_manifest()
        manifest["capabilities"]["custody"] = True
        self.assertTrue(any("custody" in problem for problem in capsule.validate(manifest)))

    def test_unpinned_runtime_is_refused(self):
        manifest = starter_manifest()
        manifest["runtime"]["allow_unpinned"] = True
        self.assertTrue(any("unpinned" in problem for problem in capsule.validate(manifest)))

    def test_a_plaintext_secret_is_refused(self):
        manifest = starter_manifest()
        manifest["env"] = {"OPENROUTER_API_KEY": "placeholder-not-a-real-key"}
        problems = capsule.validate(manifest)
        self.assertTrue(any("plaintext" in problem for problem in problems), problems)

    def test_unknown_capability_is_refused(self):
        manifest = starter_manifest()
        manifest["capabilities"]["mining"] = True
        self.assertTrue(any("not an allowed capability" in problem
                            for problem in capsule.validate(manifest)))

    def test_both_fixtures_are_required(self):
        manifest = starter_manifest()
        del manifest["fixtures"]["reject"]
        self.assertTrue(any("fixtures.reject" in problem for problem in capsule.validate(manifest)))

    def test_the_runtime_pin_must_look_like_a_pin(self):
        manifest = starter_manifest()
        manifest["runtime"]["source_commit"] = "master"
        self.assertTrue(any("runtime.source_commit" in problem
                            for problem in capsule.validate(manifest)))

    def test_a_non_object_manifest_is_refused(self):
        self.assertEqual(capsule.validate([]), ["the manifest is not a JSON object"])


class PatternTests(unittest.TestCase):
    def test_the_catalogue_covers_every_application_product_lists(self):
        from realm import patterns
        expected = {"milestone-payout", "treasury", "fact-dashboard", "review-workflow"}
        self.assertTrue(expected.issubset(set(patterns.PATTERNS)))
        # The agreement starter stays first: `realm init` with no --pattern must not change.
        self.assertEqual(next(iter(patterns.PATTERNS)), "agreement")

    def test_every_pattern_supplies_answers_that_agree_with_its_clause(self):
        from realm import patterns
        for key, pattern in patterns.PATTERNS.items():
            with self.subTest(pattern=key):
                values = patterns.values(pattern)
                accept, reject = int(values["__ACCEPT_OBSERVED__"]), int(values["__REJECT_OBSERVED__"])
                self.assertLessEqual(accept, pattern.limit)
                self.assertGreater(reject, pattern.limit)
                self.assertIn(values["__ACCEPT_OBSERVED__"], values["__ACCEPT_ANSWER__"])
                self.assertIn(values["__REJECT_OBSERVED__"], values["__REJECT_ANSWER__"])
                self.assertIn("authorized relay", patterns.render_show(pattern))
                self.assertTrue(pattern.decisions)
                self.assertIn("__DECISIONS__", values) if False else None
                self.assertEqual(values["__DECISIONS__"].count("- "), len(pattern.decisions))

    def test_the_starter_template_renders_clean_for_every_pattern(self):
        # A placeholder left in one file, or a default pattern's number baked into another, is how
        # a scaffolded project quietly disagrees with the pattern it was made from.
        import pathlib
        from realm import cli, patterns
        template = pathlib.Path(patterns.__file__).parent / "templates" / "agreement"
        files = ("agreement.gno", "agreement_test.gno", "tests/chain.py", "README.md",
                 "capsule.json", "fixtures/accept.json", "fixtures/reject.json")
        for key, pattern in patterns.PATTERNS.items():
            values = {"__PACKAGE__": "gno.land/r/me/app", "__NAME__": "app", "__ACCOUNT__": "me",
                      "__PKGNAME__": "app", **patterns.values(pattern)}
            rendered = {name: cli.render_template((template / name).read_text(), values)
                        for name in files}
            with self.subTest(pattern=key):
                for name, text in rendered.items():
                    # Template placeholders are __UPPER_CASE__, so Python's __name__ and __file__
                    # are not matches; a leftover placeholder is what this catches.
                    leftover = re.findall(r"__[A-Z][A-Z_]*__", text)
                    self.assertEqual(leftover, [], f"{name} keeps placeholders for {key}")
                self.assertIn("const limit = " + str(pattern.limit), rendered["agreement.gno"])
                self.assertIn(pattern.clause, rendered["agreement.gno"])
                self.assertIn(pattern.clause, rendered["README.md"])
                self.assertIn("authorized relay", rendered["README.md"])


class EvalHarnessTests(unittest.TestCase):
    """The rubric runner, on rubrics written here rather than on the scaffold's."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = pathlib.Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def rubric(self, criteria, weights=None):
        weights = weights or {"one": 100}
        (self.root / "eval" / "reads").mkdir(parents=True, exist_ok=True)
        (self.root / "eval" / "criteria.json").write_text(json.dumps({
            "version": 1,
            "groups": [{"id": gid, "title": gid, "weight": w} for gid, w in weights.items()],
            "criteria": criteria,
        }))

    def criterion(self, cid, check, group="one", title=None):
        return {"id": cid, "group": group, "title": title or cid,
                "check": check, "read": f"reads/{cid}.txt"}

    def test_the_scaffold_writes_a_rubric_that_validates(self):
        written = evalharness.scaffold(self.root)
        self.assertTrue(pathlib.Path(written["criteria"]).exists())
        self.assertTrue(pathlib.Path(written["criteria_md"]).exists())
        rubric = evalharness.load(self.root)
        self.assertEqual(evalharness.validate(rubric, self.root), [])
        self.assertTrue((self.root / "eval" / "reads").is_dir())
        text = (self.root / "eval" / "CRITERIA.md").read_text()
        self.assertIn("No pass without a read", text)
        self.assertIn("not a judgement of the application", text)

    def test_the_scaffold_refuses_to_overwrite_a_rubric(self):
        written = evalharness.scaffold(self.root)
        before = pathlib.Path(written["criteria"]).read_bytes()
        with self.assertRaises(evalharness.EvalError):
            evalharness.scaffold(self.root)
        self.assertEqual(pathlib.Path(written["criteria"]).read_bytes(), before)
        evalharness.scaffold(self.root, force=True)

    def test_an_empty_project_scores_zero(self):
        # The whole point of the tool: no passing score for work nobody did.
        evalharness.scaffold(self.root)
        record, code = evalharness.run(self.root, out=io.StringIO())
        self.assertEqual(record["score"]["total"], 0.0)
        self.assertEqual(record["counts"]["pass"], 0)
        self.assertEqual(code, 1)

    def test_verdicts_follow_the_rules(self):
        self.rubric([
            self.criterion("P", "echo evidence"),
            self.criterion("F", "echo nope; exit 1"),
            self.criterion("S", "true"),                 # silent: nothing to look at
            self.criterion("T", "sleep 5"),              # blocked by the timeout
            {"id": "H", "group": "one", "title": "a person must decide",
             "check": None, "read": "reads/H.txt"},
        ], weights={"one": 100})
        record, code = evalharness.run(self.root, timeout=0.3, out=io.StringIO())
        verdicts = {r["id"]: r["verdict"] for r in record["results"]}
        self.assertEqual(verdicts, {"P": "pass", "F": "fail", "S": "fail",
                                    "T": "blocked", "H": "needs-human"})
        self.assertAlmostEqual(record["score"]["total"], 100.0 / 5, places=2)
        self.assertEqual(code, 1)

    def test_a_silent_check_cannot_pass_and_stale_reads_do_not_leak(self):
        self.rubric([self.criterion("A", "echo first run")])
        record, code = evalharness.run(self.root, out=io.StringIO())
        self.assertEqual((record["results"][0]["verdict"], code), ("pass", 0))
        self.rubric([self.criterion("A", "true")])
        record, code = evalharness.run(self.root, out=io.StringIO())
        self.assertEqual((record["results"][0]["verdict"], code), ("fail", 1))
        read = (self.root / "eval" / "reads" / "A.txt").read_text()
        self.assertNotIn("first run", read)

    def test_a_malformed_rubric_is_refused_and_writes_no_record(self):
        cases = {
            "defined twice": {"criteria": [self.criterion("A", "true"),
                                           self.criterion("A", "true")]},
            "which does not exist": {"criteria": [
                {"id": "A", "group": "nope", "title": "t", "check": "true", "read": "reads/A.txt"}]},
        }
        for expected, body in cases.items():
            with self.subTest(expected=expected):
                (self.root / "eval" / "reads").mkdir(parents=True, exist_ok=True)
                (self.root / "eval" / "criteria.json").write_text(json.dumps({
                    "version": 1, "groups": [{"id": "one", "title": "one", "weight": 100}],
                    **body,
                }))
                with self.assertRaises(evalharness.EvalError) as caught:
                    evalharness.run(self.root, out=io.StringIO())
                self.assertIn(expected, str(caught.exception))
                records = list((self.root / "eval").glob("records/*.json"))
                self.assertEqual(records, [])

    def test_weights_that_do_not_total_one_hundred_are_refused(self):
        self.rubric([self.criterion("A", "true")], weights={"one": 90})
        with self.assertRaises(evalharness.EvalError) as caught:
            evalharness.load(self.root)
        self.assertIn("not 100", str(caught.exception))

    def test_a_read_path_cannot_escape_the_project(self):
        self.rubric([{"id": "A", "group": "one", "title": "t", "check": "true",
                      "read": "../../etc/hosts"}])
        with self.assertRaises(evalharness.EvalError) as caught:
            evalharness.load(self.root)
        self.assertIn("outside eval/reads", str(caught.exception))

    def test_strict_makes_an_unanswered_criterion_fail_the_run(self):
        self.rubric([self.criterion("A", "echo evidence"),
                     {"id": "H", "group": "one", "title": "a person must decide",
                      "check": None, "read": "reads/H.txt"}])
        record, code = evalharness.run(self.root, out=io.StringIO())
        self.assertEqual(code, 0)
        self.assertEqual(record["score"]["total"], 50.0)
        _, strict_code = evalharness.run(self.root, strict=True, out=io.StringIO())
        self.assertEqual(strict_code, 1)

    def test_the_printed_score_carries_the_source_state(self):
        self.rubric([self.criterion("A", "echo evidence")])
        buffer = io.StringIO()
        record, _ = evalharness.run(self.root, out=buffer)
        line = [l for l in buffer.getvalue().splitlines() if "at source" in l][0]
        self.assertIn("100.00/100", line)
        self.assertIn("unversioned", line)
        self.assertIn("record ", buffer.getvalue())
        stored = json.loads((self.root / record["record"]).read_text())
        self.assertEqual(stored["source"]["state"], "unversioned")
        self.assertEqual(stored["toolchain"]["release"], evalharness.RELEASE)

    def test_the_command_reports_usage_and_rubric_errors_differently(self):
        quiet_out, quiet_err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(quiet_out), contextlib.redirect_stderr(quiet_err):
            self.assertEqual(cli.main(["eval", "init", str(self.root)]), 0)
            # A rubric is a decision: the second init refuses rather than regenerating it.
            self.assertEqual(cli.main(["eval", "init", str(self.root)]), 2)
            self.assertEqual(cli.main(["eval", "run", str(self.root / "absent")]), 2)
        self.assertIn("already exists", quiet_err.getvalue())
        self.assertIn("no rubric", quiet_err.getvalue())


class ProjectTests(unittest.TestCase):
    def test_find_walks_up(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = pathlib.Path(temporary)
            (root / project.PROJECT).parent.mkdir(parents=True)
            (root / project.PROJECT).write_text("{}")
            nested = root / "realm" / "deep"
            nested.mkdir(parents=True)
            self.assertEqual(project.find(nested), root.resolve())

    def test_find_refuses_a_directory_without_a_project(self):
        with tempfile.TemporaryDirectory() as temporary:
            with self.assertRaises(project.ProjectError):
                project.find(temporary)

    def test_keybase_stays_inside_the_project(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = pathlib.Path(temporary).resolve()
            self.assertEqual(project.keybase(root), root / project.KEYBASE)

    def test_keybase_refuses_a_path_that_escapes(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = pathlib.Path(temporary).resolve()
            (root / project.STATE).symlink_to("/etc")
            with self.assertRaises(project.ProjectError):
                project.keybase(root)

    def test_digests_skip_toolkit_state_and_git(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = pathlib.Path(temporary)
            (root / "realm.gno").write_text("package demo\n")
            (root / ".realm" / "bundles").mkdir(parents=True)
            (root / ".realm" / "bundles" / "x.json").write_text("{}")
            (root / ".git").mkdir()
            (root / ".git" / "HEAD").write_text("ref: refs/heads/main\n")
            self.assertEqual(list(project.digests(root)), ["realm.gno"])

    def test_digests_change_with_the_file(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = pathlib.Path(temporary)
            path = root / "realm.gno"
            path.write_text("package demo\n")
            before = project.digests(root)["realm.gno"]
            path.write_text("package demo\n// drift\n")
            self.assertNotEqual(before, project.digests(root)["realm.gno"])


class RedactionTests(unittest.TestCase):
    def test_a_mnemonic_field_is_redacted(self):
        line = 'Accounts W default created mnemonic="source bonus chronic canvas draft south"'
        self.assertNotIn("source", chain.redact(line))
        self.assertIn("<redacted>", chain.redact(line))

    def test_a_bare_mnemonic_line_is_redacted(self):
        words = " ".join("alpha bravo charlie delta echo foxtrot golf hotel india juliet "
                         "kilo lima".split())
        self.assertEqual(chain.redact("  " + words), "  <redacted>")

    def test_ordinary_log_lines_survive(self):
        line = 'Loader W skipping directory reason="no gno package found: package has no files"'
        self.assertEqual(chain.redact(line), line)

    def test_an_empty_string_is_not_a_mnemonic(self):
        self.assertEqual(chain.redact(""), "")


class CaseParsingTests(unittest.TestCase):
    def test_case_lines_are_parsed(self):
        text = ("CASE acceptance PASS: {\"state\": \"accepted\"}\n"
                "CASE rejection FAIL: {\"state\": \"pending\"}\n"
                "CASES 1/2\n")
        self.assertEqual(cli.read_cases(text), [
            {"name": "acceptance", "ok": True, "read": '{"state": "accepted"}'},
            {"name": "rejection", "ok": False, "read": '{"state": "pending"}'},
        ])

    def test_no_cases_is_an_empty_list(self):
        self.assertEqual(cli.read_cases("FAIL\n"), [])


class ReplayTests(unittest.TestCase):
    """C5's four outcomes, against constructed bundles and no chain."""

    def project(self, temporary):
        root = pathlib.Path(temporary)
        (root / project.PROJECT).parent.mkdir(parents=True)
        (root / project.PROJECT).write_text(json.dumps({"name": "demo", "package": "gno.land/r/demo/demo"}))
        (root / "realm.gno").write_text("package demo\n")
        return root

    def bundle(self, root, recorded_exit, command, source=None):
        path = root / "bundle.json"
        path.write_text(json.dumps({"name": "unit", "command": command,
                                    "exit": recorded_exit, "ok": recorded_exit == 0,
                                    "output": "", "seconds": 0.0,
                                    "source": project.digests(root) if source is None else source}))
        return path

    def replay(self, root, bundle):
        previous = os.getcwd()
        os.chdir(root)
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                return cli.main(["replay", str(bundle)])
        finally:
            os.chdir(previous)

    def test_a_recorded_failure_that_reproduces_exits_zero(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = self.project(temporary)
            self.assertEqual(self.replay(root, self.bundle(root, 1, ["false"])), 0)

    def test_a_recorded_success_that_reproduces_exits_zero(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = self.project(temporary)
            self.assertEqual(self.replay(root, self.bundle(root, 0, ["true"])), 0)

    def test_an_outcome_that_differs_exits_one(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = self.project(temporary)
            self.assertEqual(self.replay(root, self.bundle(root, 1, ["true"])), 1)

    def test_drifted_sources_exit_three(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = self.project(temporary)
            stale = {"realm.gno": "0" * 64}
            self.assertEqual(self.replay(root, self.bundle(root, 1, ["false"], source=stale)), 3)


class PinTests(unittest.TestCase):
    def test_the_record_pin_is_the_setup_pin(self):
        summary = toolchain.summary()
        self.assertEqual(summary["release"], toolchain.RELEASE)
        self.assertEqual(summary["source_commit"], toolchain.SOURCE_COMMIT)
        self.assertEqual(set(summary["binaries"]), set(toolchain.NAMES))
        for name in toolchain.NAMES:
            self.assertEqual(len(summary["binaries"][name]), 64)
            self.assertEqual(summary["binaries"][name], toolchain.BINARIES[name])


if __name__ == "__main__":
    unittest.main()
