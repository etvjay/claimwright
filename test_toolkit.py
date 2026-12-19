"""Unit tests for the toolkit: capsule rules, project layout, redaction, case parsing.

Nothing here starts a node or touches a keybase with keys in it; the chain
assertions run under `realm test`, and the toolkit's own behaviour is split so
that the parts that can be checked offline are checked offline.
"""

import contextlib
import io
import shutil
import subprocess
import json
import re
import os
import pathlib
import tempfile
import unittest
import unittest.mock

from realm import capsule, chain, cli, envelope as envelopes, evalharness, pod, project, tools
from realm import projection, toolchain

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

    def test_a_bare_model_capability_is_refused(self):
        manifest = starter_manifest()
        manifest["capabilities"]["model"] = True
        problems = capsule.validate(manifest)
        self.assertTrue(any("policy object" in problem for problem in problems), problems)

    def test_a_model_policy_missing_its_limits_is_refused(self):
        manifest = starter_manifest()
        manifest["capabilities"]["model"] = {"provider_class": "openrouter",
                                             "model": "openai/gpt-4.1-nano"}
        problems = capsule.validate(manifest)
        for field in ("max_tokens", "max_price_per_million", "on_refusal"):
            self.assertTrue(any(f"capabilities.model.{field}" in problem for problem in problems),
                            (field, problems))

    def test_model_policy_values_outside_the_limits_are_refused(self):
        cases = [
            ({"provider_class": "anyone"}, "provider_class"),
            ({"model": "gpt-4.1-nano"}, "provider/model"),
            ({"max_tokens": 0}, "max_tokens"),
            ({"max_tokens": 100000}, "max_tokens"),
            ({"max_price_per_million": 0}, "max_price_per_million"),
            ({"on_refusal": "retry-forever"}, "on_refusal"),
        ]
        policy = {"provider_class": "openrouter", "model": "openai/gpt-4.1-nano",
                  "max_tokens": 512, "max_price_per_million": 2.5, "on_refusal": "record"}
        for override, needle in cases:
            with self.subTest(override=override):
                manifest = starter_manifest()
                manifest["capabilities"]["model"] = {**policy, **override}
                problems = capsule.validate(manifest)
                self.assertTrue(any(needle in problem for problem in problems), (needle, problems))

    def test_a_tool_grant_must_name_a_registered_tool(self):
        manifest = starter_manifest()
        manifest["capabilities"]["tools"] = ["text:upper"]
        self.assertEqual(capsule.validate(manifest), [])
        for grant, needle in ((["chain:transfer"], "not a tool in the broker's registry"),
                              (["text:*"], "never patterns"),
                              ("text:upper", "must be a list of tool names")):
            with self.subTest(grant=grant):
                manifest["capabilities"]["tools"] = grant
                problems = capsule.validate(manifest)
                self.assertTrue(any(needle in problem for problem in problems), (grant, problems))

    def test_a_complete_model_policy_validates(self):
        manifest = starter_manifest()
        manifest["capabilities"]["model"] = {"provider_class": "openrouter",
                                             "model": "openai/gpt-4.1-nano", "max_tokens": 512,
                                             "max_price_per_million": 2.5, "on_refusal": "stop"}
        self.assertEqual(capsule.validate(manifest), [])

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
                # Every decision the catalogue names reaches the rendered clause as one bullet. The
                # assertion that used to sit here was written as `... if False else None`, which is a
                # line that never runs; a skipped assertion reads exactly like a passing one.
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


class ToolchainGuardTests(unittest.TestCase):
    """The pins are linux/amd64 only. An unsupported host must be named, not fail obscurely."""

    def test_this_host_can_run_the_pins(self):
        self.assertEqual(toolchain.unsupported_host(), "")

    def test_an_unsupported_host_is_named_in_the_message(self):
        problem = toolchain.unsupported_host(system="Darwin", machine="arm64")
        self.assertIn("darwin/arm64", problem)
        self.assertIn("linux/amd64", problem)

    def test_provisioning_refuses_before_it_writes_anything(self):
        with tempfile.TemporaryDirectory() as tmp:
            with unittest.mock.patch.object(toolchain, "host", return_value=("Darwin", "arm64")), \
                    unittest.mock.patch.dict(os.environ, {"REALM_HOME": tmp}):
                with self.assertRaises(toolchain.ToolchainError) as caught:
                    toolchain.provision(stream=io.StringIO())
                self.assertIn("darwin/arm64", str(caught.exception))
                self.assertEqual(list(pathlib.Path(tmp).iterdir()), [])

    def test_doctor_reports_the_unsupported_host(self):
        out = io.StringIO()
        with unittest.mock.patch.object(toolchain, "host", return_value=("Darwin", "arm64")):
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
                code = cli.main(["doctor", "--json"])
        self.assertEqual(code, 1)
        self.assertIn("host platform", out.getvalue())

    def test_init_provisioning_on_an_unsupported_host_writes_nothing(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = pathlib.Path(tmp) / "app"
            home = pathlib.Path(tmp) / "home"
            with unittest.mock.patch.object(toolchain, "host", return_value=("Darwin", "arm64")), \
                    unittest.mock.patch.dict(os.environ, {"REALM_HOME": str(home)}):
                err = io.StringIO()
                with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(err):
                    code = cli.main(["init", str(target), "--pattern", "fact-dashboard", "--provision"])
            self.assertNotEqual(code, 0)
            self.assertIn("darwin/arm64", err.getvalue())
            self.assertFalse(target.exists())
            self.assertFalse(home.exists())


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


class EnvelopePodTests(unittest.TestCase):
    """The invocation artifact and the process that honours it."""

    CAPSULE = STARTER / "capsule.json"
    INPUT = STARTER / "fixtures" / "accept.json"

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = pathlib.Path(self.tmp.name)
        self.capsule_bytes = self.CAPSULE.read_bytes()
        self.capsule = json.loads(self.capsule_bytes)
        self.env = envelopes.new(
            chain="local", realm="gno.land/r/me/app", job="7",
            capsule_digest=envelopes.digest_bytes(self.capsule_bytes),
            input_digest=envelopes.file_digest(self.INPUT),
            requester="g1requester", action="Fulfill", grant="grant-abc",
            deadline="2099-01-01T00:00:00Z", attempt=1,
            budget_seconds=5.0, budget_bytes=1024,
            capsule=self.capsule,
            capsule_digest_for_check=envelopes.digest_bytes(self.capsule_bytes),
        )
        self.envelope_path = self.root / "envelope.json"
        self.envelope_path.write_bytes(envelopes.canonical(self.env))

    def tearDown(self):
        self.tmp.cleanup()

    def roomy_envelope(self, seconds=60.0):
        envelope = json.loads(json.dumps(self.env))
        envelope["budget"]["max_seconds"] = seconds
        path = self.root / f"roomy-{int(seconds)}.json"
        path.write_bytes(envelopes.canonical(envelope))
        return path

    def worker(self, name, body):
        path = self.root / name
        path.write_text(body)
        return path

    def test_the_same_invocation_is_the_same_bytes(self):
        again = dict(self.env)
        self.assertEqual(envelopes.canonical(self.env), envelopes.canonical(again))
        self.assertEqual(envelopes.envelope_digest(self.env), envelopes.envelope_digest(again))
        self.assertIn("sha256:", envelopes.envelope_digest(self.env))

    def test_a_well_formed_envelope_validates_against_its_capsule(self):
        problems = envelopes.validate(self.env, capsule=self.capsule,
                                      capsule_digest=envelopes.digest_bytes(self.capsule_bytes))
        self.assertEqual(problems, [])

    def test_the_scaffold_ships_the_libraries_the_pattern_uses(self):
        template = pathlib.Path(__file__).resolve().parent / "realm" / "templates" / "agreement"
        workspace = (template / "gnowork.toml").read_text()
        realm = (template / "agreement.gno").read_text()
        self.assertIn('"./libs/evidence"', workspace)
        self.assertIn('"./libs/schedule"', workspace)
        self.assertIn('"gno.land/p/realm-ai-lab/evidence"', realm)
        self.assertIn('"gno.land/p/realm-ai-lab/schedule"', realm)
        # Each copied library carries its own module file, or the import above resolves to a
        # download instead of the copy beside the project.
        for name in ("evidence", "schedule"):
            module = (template / "libs" / name / "gnomod.toml").read_text()
            self.assertIn(f'module = "gno.land/p/realm-ai-lab/{name}"', module)

    def test_each_defect_is_refused_by_name(self):
        cases = {
            "protocol must be": {"protocol": "realm-envelope/999"},
            "attempt must be a positive integer": {"attempt": 0},
            "deadline must be an RFC 3339": {"deadline": "tomorrow"},
            "input.digest must be": {"input": {"digest": "sha256:xyz"}},
        }
        for expected, change in cases.items():
            with self.subTest(expected=expected):
                broken = dict(self.env, **change)
                problems = envelopes.validate(broken, capsule=self.capsule)
                self.assertTrue(any(expected in p for p in problems), problems)
        missing = {k: v for k, v in self.env.items() if k != "grant"}
        self.assertIn("missing required field: grant", envelopes.validate(missing))

    def test_an_action_the_capsule_does_not_permit_is_refused(self):
        problems = envelopes.validate(dict(self.env, action="Withdraw"), capsule=self.capsule)
        self.assertTrue(any("not permitted by the capsule" in p for p in problems), problems)

    def test_a_different_capsule_is_refused(self):
        other = dict(self.capsule, purpose="a different purpose entirely")
        digest = envelopes.digest_bytes(json.dumps(other).encode())
        problems = envelopes.validate(self.env, capsule=other, capsule_digest=digest)
        self.assertTrue(any("does not match the manifest" in p for p in problems), problems)

    def test_the_envelope_carries_no_secrets(self):
        for field, value in (("secret", "hunter2"), ("private_key", "abc"),
                             ("note", "-----BEGIN PRIVATE KEY-----abc")):
            with self.subTest(field=field):
                problems = envelopes.validate(dict(self.env, **{field: value}))
                self.assertTrue(problems, field)
        # And building one refuses at the source rather than writing it first.
        with self.assertRaises(envelopes.EnvelopeError):
            envelopes.new(chain="local", realm="gno.land/r/me/app", job="7",
                          capsule_digest=envelopes.digest_bytes(self.capsule_bytes),
                          input_digest=envelopes.file_digest(self.INPUT),
                          requester="g1", action="Withdraw", grant="g",
                          deadline="2099-01-01T00:00:00Z",
                          capsule=self.capsule)

    def test_a_binding_names_the_bytes_it_was_made_from(self):
        result = self.root / "result.json"
        result.write_text('{"outcome": "submitted"}\n')
        binding = envelopes.bind(self.envelope_path, result, "worker-01")
        self.assertEqual(binding["envelope_digest"], envelopes.envelope_digest(self.env))
        self.assertEqual(binding["result_digest"], envelopes.file_digest(result))
        binding_path = self.root / "binding.json"
        binding_path.write_text(json.dumps(binding))
        self.assertEqual(envelopes.validate_binding(self.envelope_path, binding_path, result), [])
        result.write_text('{"outcome": "refused"}\n')
        problems = envelopes.validate_binding(self.envelope_path, binding_path, result)
        self.assertTrue(any("names result" in p for p in problems), problems)

    def test_the_pod_refuses_before_starting_anything(self):
        broken = {
            "expired": dict(self.env, deadline="2020-01-01T00:00:00Z"),
            "attempt": dict(self.env, attempt=0),
            "action": dict(self.env, action="Withdraw"),
        }
        for case, envelope in broken.items():
            with self.subTest(case=case):
                path = self.root / f"{case}.json"
                path.write_text(json.dumps(envelope))
                out = self.root / f"out-{case}"
                with self.assertRaises(pod.PodError):
                    pod.run(path, self.CAPSULE, out_dir=out)
                self.assertFalse(out.exists(), f"{case}: a refused run created {out}")

    def policy_envelope(self):
        """A capsule that asks for a model, and an envelope that names it."""
        manifest = dict(self.capsule)
        manifest["capabilities"] = dict(self.capsule["capabilities"],
                                        model={"provider_class": "openrouter",
                                               "model": "openai/gpt-4.1-nano",
                                               "max_tokens": 512,
                                               "max_price_per_million": 2.5,
                                               "on_refusal": "stop"})
        capsule_path = self.root / "capsule-policy.json"
        capsule_bytes = json.dumps(manifest).encode()
        capsule_path.write_bytes(capsule_bytes)
        self.assertEqual(capsule.validate(manifest), [])
        envelope = envelopes.new(
            chain="local", realm="gno.land/r/me/app", job="7",
            capsule_digest=envelopes.digest_bytes(capsule_bytes),
            input_digest=envelopes.file_digest(self.INPUT),
            requester="g1requester", action="Fulfill", grant="grant-abc",
            deadline="2099-01-01T00:00:00Z", attempt=1,
            budget_seconds=5.0, budget_bytes=1024, capsule=manifest,
            capsule_digest_for_check=envelopes.digest_bytes(capsule_bytes),
        )
        envelope_path = self.root / "envelope-policy.json"
        envelope_path.write_bytes(envelopes.canonical(envelope))
        return manifest, capsule_path, envelope_path

    def test_the_result_names_the_policy_it_ran_under(self):
        manifest, capsule_path, envelope_path = self.policy_envelope()
        result = pod.run(envelope_path, capsule_path, out_dir=self.root / "policy",
                         worker=self.worker("ok.py", "print('ok')\n"))
        self.assertEqual(result["verdict"], "pass")
        self.assertEqual(result["policy"]["digest"], capsule.policy_digest(manifest))
        self.assertEqual(result["policy"]["provider_class"], "openrouter")
        self.assertEqual(result["policy"]["max_tokens"], 512)
        self.assertEqual(result["policy"]["on_refusal"], "stop")

    def test_a_capsule_that_asks_for_no_model_has_no_policy(self):
        result = pod.run(self.envelope_path, self.CAPSULE, out_dir=self.root / "nomodel",
                         worker=self.worker("ok2.py", "print('ok')\n"))
        self.assertIsNone(result["policy"])

    def test_a_refusal_is_terminal_for_the_envelope(self):
        refusing = self.worker("refuse.py", "raise SystemExit(3)\n")
        out = self.root / "refused"
        result = pod.run(self.envelope_path, self.CAPSULE, out_dir=out, worker=refusing)
        self.assertEqual((result["verdict"], result["terminal"]), ("refused", True))
        self.assertIn("refusal", result["reason"])
        # The retry is the place a refusal becomes a decision, so the retry is what the pod refuses.
        with self.assertRaises(pod.PodError) as caught:
            pod.run(self.envelope_path, self.CAPSULE, out_dir=out,
                    worker=self.worker("ok3.py", "print('ok')\n"))
        self.assertIn("terminal", str(caught.exception))
        self.assertIn(result["envelope_digest"], str(caught.exception))

    def test_a_binding_names_the_input_and_the_policy(self):
        _, capsule_path, envelope_path = self.policy_envelope()
        result = self.root / "result.json"
        result.write_text(json.dumps({"outcome": "submitted",
                                      "citations": ["https://example.org/usgs/1"]}) + "\n")
        binding = envelopes.bind(envelope_path, result, "worker-01", capsule_path=capsule_path)
        envelope = envelopes.load(envelope_path)
        self.assertEqual(binding["input_digest"], envelope["input"]["digest"])
        self.assertEqual(binding["policy_digest"],
                         capsule.policy_digest(json.loads(capsule_path.read_text())))
        binding_path = self.root / "binding.json"
        binding_path.write_text(json.dumps(binding))
        self.assertEqual(envelopes.validate_binding(envelope_path, binding_path, result,
                                                    capsule_path=capsule_path), [])
        # A binding that names a policy the capsule does not carry is a claim about limits
        # nobody agreed to.
        self.assertEqual(binding["citations"], ["https://example.org/usgs/1"])
        tampered = dict(binding, policy_digest="sha256:" + "0" * 64)
        binding_path.write_text(json.dumps(tampered))
        problems = envelopes.validate_binding(envelope_path, binding_path, result,
                                              capsule_path=capsule_path)
        self.assertTrue(any("policy" in problem for problem in problems), problems)

    def test_an_ai_result_without_citations_cannot_bind(self):
        _, capsule_path, envelope_path = self.policy_envelope()
        result = self.root / "uncited.json"
        result.write_text('{"outcome": "submitted", "citations": []}\n')
        with self.assertRaises(envelopes.EnvelopeError) as caught:
            envelopes.bind(envelope_path, result, "worker-01", capsule_path=capsule_path)
        self.assertIn("must name its citations", str(caught.exception))
        # The same result binds fine when the capsule asks for no model: citations are a duty of
        # the model path, not of every result.
        plain = self.root / "plain.json"
        plain.write_text('{"outcome": "submitted"}\n')
        binding = envelopes.bind(self.envelope_path, plain, "worker-01", capsule_path=self.CAPSULE)
        self.assertNotIn("citations", binding)
        self.assertIsNone(binding["policy_digest"])

    def test_a_binding_whose_citations_were_edited_is_refused(self):
        _, capsule_path, envelope_path = self.policy_envelope()
        result = self.root / "cited.json"
        result.write_text(json.dumps({"outcome": "submitted", "citations": ["a", "b"]}) + "\n")
        binding = envelopes.bind(envelope_path, result, "worker-01", capsule_path=capsule_path)
        binding_path = self.root / "cited-binding.json"
        binding_path.write_text(json.dumps(dict(binding, citations=["a"])))
        problems = envelopes.validate_binding(envelope_path, binding_path, result,
                                              capsule_path=capsule_path)
        self.assertTrue(any("citations" in problem for problem in problems), problems)

    def test_the_scoped_mcp_demo_shows_one_allowed_and_one_denied_call(self):
        demo = pathlib.Path(__file__).resolve().parent / "examples" / "mcp"
        capsule_path = demo / "capsule.json"
        manifest = json.loads(capsule_path.read_text())
        capsule_bytes = capsule_path.read_bytes()
        envelope = envelopes.new(
            chain="local", realm="gno.land/r/me/app", job="7",
            capsule_digest=envelopes.digest_bytes(capsule_bytes),
            input_digest=envelopes.file_digest(self.INPUT),
            requester="g1requester", action="Fulfill", grant="grant-abc",
            deadline="2099-01-01T00:00:00Z", attempt=1,
            budget_seconds=10.0, budget_bytes=4096, capsule=manifest,
            capsule_digest_for_check=envelopes.digest_bytes(capsule_bytes),
        )
        envelope_path = self.root / "demo-envelope.json"
        envelope_path.write_bytes(envelopes.canonical(envelope))
        result = pod.run(envelope_path, capsule_path, out_dir=self.root / "demo")
        self.assertEqual(result["verdict"], "pass")
        # The denial is a value the run reports, not a crash it hides.
        self.assertEqual(result["tools"]["allowed"], 1)
        self.assertEqual(result["tools"]["denied"], 1)
        self.assertEqual(result["tools"]["denials"][0]["tool"], "fixture:read")
        self.assertIn("not named in capabilities.tools",
                      result["tools"]["denials"][0]["rule"])
        self.assertEqual(result["tools"]["policy_digest"],
                         tools.policy_from_manifest(manifest)["digest"])
        shown = json.loads((self.root / "demo" / "mcp-demo.json").read_text())
        self.assertEqual(shown["tools_listed"], ["text:upper"])
        self.assertTrue(shown["permitted"])

    @unittest.skipUnless(shutil.which("docker"), "docker is not installed on this host")
    def test_container_mode_enforces_what_it_says_and_claims_nothing_more(self):
        npm = self.worker("npm.py", "print('ok')\n")
        result = pod.run(self.roomy_envelope(), self.CAPSULE, out_dir=self.root / "container",
                         worker=npm, mode=pod.CONTAINER_MODE)
        self.assertEqual(result["verdict"], "pass", result["reason"])
        self.assertEqual(result["mode"], "container")
        self.assertIn("ok", (self.root / "container" / "stdout.bin").read_text())
        lists = result["isolation"]
        self.assertEqual(lists["enforced"], pod.ENFORCED_CONTAINER)
        self.assertEqual(lists["not_enforced"], pod.NOT_ENFORCED_CONTAINER)
        self.assertNotEqual(lists["enforced"], pod.ENFORCED)
        self.assertIn("attestation", " ".join(lists["not_enforced"]))
        self.assertIn("read-only", " ".join(lists["enforced"]))

    @unittest.skipUnless(shutil.which("docker"), "docker is not installed on this host")
    def test_container_mode_stops_a_write_and_a_connection(self):
        cases = {
            "write": "open('/etc/realm-probe','w').write('x')\n",
            "connect": "import socket\n"
                       "s=socket.socket()\ns.settimeout(3)\n"
                       "s.connect(('1.1.1.1',80))\nprint('connected')\n",
        }
        for name, body in cases.items():
            with self.subTest(case=name):
                worker = self.worker(f"{name}.py", body)
                result = pod.run(self.roomy_envelope(), self.CAPSULE,
                                 out_dir=self.root / f"deny-{name}", worker=worker,
                                 mode=pod.CONTAINER_MODE)
                # Each attempt fails inside the container, and the reason names the control that
                # stopped it: that is the enforcement observed, not described.
                self.assertEqual(result["verdict"], "fail", (name, result["reason"]))
                errors = (self.root / f"deny-{name}" / "stderr.bin").read_text()
                expected = "Read-only file system" if name == "write" else "Network is unreachable"
                self.assertIn(expected, errors, errors[-400:])

    @unittest.skipUnless(shutil.which("docker"), "docker is not installed on this host")
    def test_broker_only_mode_removes_the_network_and_process_doors(self):
        cases = {
            "net": ("import socket\nprint('connected')\n",
                    "socket is blocked by the broker-only runner"),
            "shell": ("import os\nos.system('echo hi')\n",
                      "os.system is blocked by the broker-only runner"),
        }
        for name, (body, expected) in cases.items():
            with self.subTest(case=name):
                worker = self.worker(f"broker-{name}.py", body)
                result = pod.run(self.roomy_envelope(), self.CAPSULE,
                                 out_dir=self.root / f"broker-{name}", worker=worker,
                                 mode=pod.BROKER_ONLY_MODE)
                self.assertEqual(result["verdict"], "fail", (name, result["reason"]))
                errors = (self.root / f"broker-{name}" / "stderr.bin").read_text()
                self.assertIn(expected, errors, errors[-400:])

    @unittest.skipUnless(shutil.which("docker"), "docker is not installed on this host")
    def test_broker_only_mode_reaches_the_broker_and_says_what_it_does_not_close(self):
        worker = self.worker("broker-ok.py", "from realm import tools\n"
                                            "print('tools', len(tools.REGISTRY))\n")
        result = pod.run(self.roomy_envelope(), self.CAPSULE, out_dir=self.root / "broker-ok",
                         worker=worker, mode=pod.BROKER_ONLY_MODE)
        self.assertEqual(result["verdict"], "pass", (result["reason"],
                                                     (self.root / "broker-ok" /
                                                      "stderr.bin").read_text()[-400:]))
        self.assertIn("tools 2", (self.root / "broker-ok" / "stdout.bin").read_text())
        self.assertEqual(result["isolation"]["enforced"], pod.ENFORCED_BROKER_ONLY)
        self.assertEqual(result["isolation"]["not_enforced"], pod.NOT_ENFORCED_BROKER_ONLY)
        self.assertIn("digest", " ".join(result["isolation"]["enforced"]))
        self.assertIn("attestation", " ".join(result["isolation"]["not_enforced"]))

    def test_an_unknown_mode_is_refused(self):
        with self.assertRaises(pod.PodError) as caught:
            pod.run(self.envelope_path, self.CAPSULE, out_dir=self.root / "nope",
                    mode="vm")
        self.assertIn("unknown mode", str(caught.exception))

    def test_a_binding_from_the_wrong_capsule_is_refused(self):
        _, capsule_path, envelope_path = self.policy_envelope()
        result = self.root / "result2.json"
        result.write_text('{"outcome": "submitted"}\n')
        other = self.root / "other-capsule.json"
        other.write_text(json.dumps(dict(self.capsule, purpose="a different purpose entirely")))
        with self.assertRaises(envelopes.EnvelopeError) as caught:
            envelopes.bind(envelope_path, result, "worker-01", capsule_path=other)
        self.assertIn("not the one this envelope names", str(caught.exception))

    def test_a_run_passes_fails_and_blocks_from_the_workers_exit(self):
        passing = self.worker("pass.py", "import json,sys\n"
                                         "env=json.load(sys.stdin)\n"
                                         "print(json.dumps({'outcome': env['job']}))\n")
        result = pod.run(self.envelope_path, self.CAPSULE, out_dir=self.root / "ok",
                         worker=passing)
        self.assertEqual((result["verdict"], result["exit"]), ("pass", 0))
        self.assertEqual(result["mode"], "local-process")
        self.assertTrue(result["isolation"]["not_enforced"])
        self.assertIn("network egress control", " ".join(result["isolation"]["not_enforced"]))

        failing = self.worker("fail.py", "print('verdict: pass')\nraise SystemExit(1)\n")
        result = pod.run(self.envelope_path, self.CAPSULE, out_dir=self.root / "fail",
                         worker=failing)
        # The worker says it passed; the exit code says otherwise, and the pod believes neither
        # the prose nor the worker: it reads the exit and records both facts.
        self.assertEqual((result["verdict"], result["exit"]), ("fail", 1))

        slow = self.worker("slow.py", "import time\ntime.sleep(30)\n")
        quick = json.loads(json.dumps(self.env))
        quick["budget"]["max_seconds"] = 0.5
        quick_path = self.root / "quick.json"
        quick_path.write_text(json.dumps(quick))
        result = pod.run(quick_path, self.CAPSULE, out_dir=self.root / "blocked", worker=slow)
        self.assertEqual(result["verdict"], "blocked")
        self.assertIn("exceeded", result["reason"])

    def test_output_over_the_cap_is_truncated_and_says_so(self):
        loud = self.worker("loud.py", "import sys\nsys.stdout.write('x' * 5000)\n")
        result = pod.run(self.envelope_path, self.CAPSULE, out_dir=self.root / "loud",
                         worker=loud)
        self.assertEqual(result["verdict"], "pass")
        self.assertTrue(result["output"]["truncated"])
        self.assertEqual(result["output"]["kept"], 1024)
        self.assertEqual((self.root / "loud" / "stdout.bin").stat().st_size, 1024)

    def test_secrets_are_references_and_the_room_is_scrubbed(self):
        capsule = json.loads(self.capsule_bytes)
        capsule["capabilities"]["secrets"] = ["oracle-key"]
        capsule_path = self.root / "capsule.json"
        capsule_path.write_text(json.dumps(capsule))
        digest = envelopes.digest_bytes(capsule_path.read_bytes())
        envelope = dict(self.env, capsule={"digest": digest})
        envelope_path = self.root / "env.json"
        envelope_path.write_text(json.dumps(envelope))
        leak = self.worker("dump.py", "import os, sys, json\n"
                                      "json.dump(dict(os.environ), sys.stdout)\n")
        os.environ["REALM_TEST_CANARY"] = "must-not-reach-the-child"
        try:
            result = pod.run(envelope_path, capsule_path, out_dir=self.root / "dump",
                             worker=leak)
        finally:
            os.environ.pop("REALM_TEST_CANARY", None)
        self.assertEqual(result["verdict"], "pass")
        seen = json.loads((self.root / "dump" / "stdout.bin").read_text())
        self.assertNotIn("REALM_TEST_CANARY", seen)
        self.assertEqual(seen["REALM_SECRET_REF_ORACLE_KEY"], "ref:oracle-key")
        self.assertEqual(seen["REALM_JOB"], "7")
        log = (self.root / "dump" / "pod.log").read_text().splitlines()
        self.assertTrue(any('"start"' in line for line in log))
        self.assertTrue(any('"finished"' in line for line in log))

class ProjectionTests(unittest.TestCase):
    """The selector: bounded, pure, and every outcome named."""

    DOC = b'{"observations":[{"value":null,"unit":"c"},{"value":7}],"source":"usgs"}'

    def test_a_found_value_carries_its_own_digest(self):
        record = projection.projection(self.DOC, "$.observations[1].value")
        self.assertEqual(record["outcome"], "found")
        self.assertEqual(record["value"], 7)
        self.assertEqual(record["value_canonical"], "7")
        self.assertEqual(record["input_digest"], projection.digest_bytes(self.DOC))
        self.assertEqual(record["value_digest"], projection.digest_bytes(b"7\n"))

    def test_null_missing_and_found_are_three_different_answers(self):
        null_record = projection.projection(self.DOC, "$.observations[0].value")
        missing_record = projection.projection(self.DOC, "$.observations[0].humidity")
        found_record = projection.projection(self.DOC, "$.observations[1].value")
        self.assertEqual((null_record["outcome"], missing_record["outcome"],
                          found_record["outcome"]), ("null", "missing", "found"))
        self.assertNotIn("value", null_record)
        self.assertNotIn("value", missing_record)
        # A realm that reads null as absent accepts a report nobody made.
        self.assertEqual(projection.EXIT_CODES["null"], 1)
        self.assertEqual(projection.EXIT_CODES["missing"], 1)
        self.assertEqual(projection.EXIT_CODES["found"], 0)

    def test_the_path_language_is_closed(self):
        for path in ("$.observations[*]", "$.observations[0:2]", "$..value", "$.value | keys",
                     "$.observations[-1]", "observations.value", "$.a b"):
            with self.subTest(path=path):
                self.assertEqual(projection.select(self.DOC, path).outcome, "invalid_path")

    def test_invalid_json_and_oversized_are_refused_without_parsing(self):
        self.assertEqual(projection.select(b"{not json", "$.a").outcome, "invalid_json")
        big = b'{"a":"' + b"x" * (projection.MAX_BYTES) + b'"}'
        selection = projection.select(big, "$.a")
        self.assertEqual(selection.outcome, "oversized")
        # Its digest is still reported: the refusal is about size, not about the bytes.
        self.assertEqual(selection.digest, projection.digest_bytes(big))

    def test_the_bounds_hold(self):
        deep = b'{"a":' * 40 + b"1" + b"}" * 40
        self.assertEqual(projection.select(deep, "$.a").outcome, "too_deep")
        long_path = "$" + ".a" * 20
        self.assertEqual(projection.select(b'{"a":1}', long_path).outcome, "too_deep")
        self.assertEqual(projection.select(self.DOC, "$.observations[9]").outcome, "missing")

    def test_the_same_bytes_give_the_same_answer_from_anywhere(self):
        first = self.rooted_call(self.DOC)
        second = self.rooted_call(self.DOC)
        self.assertEqual(first, second)
        self.assertIn("sha256:", first)

    def rooted_call(self, doc):
        with tempfile.TemporaryDirectory() as one, tempfile.TemporaryDirectory() as two:
            outputs = []
            for directory in (one, two):
                path = pathlib.Path(directory) / "doc.json"
                path.write_bytes(doc)
                buffer = io.StringIO()
                with contextlib.redirect_stdout(buffer):
                    code = cli.main(["project", str(path), "--path", "$.observations[1].value"])
                outputs.append((code, buffer.getvalue()))
        self.assertEqual(outputs[0], outputs[1])
        return outputs[0][1]


class CredentialScanTests(unittest.TestCase):
    """The scanner must still catch a key, since it no longer flags a mention of one."""

    SCANNER = pathlib.Path(__file__).resolve().parent / "eval" / "secrets.sh"

    def scan(self, root):
        env = dict(os.environ, REALM_SECRETS_REPO=str(root))
        return subprocess.run(["sh", str(self.SCANNER)], capture_output=True, text=True,
                              env=env, timeout=60)

    def scratch_repo(self, files):
        import subprocess as sp
        root = pathlib.Path(tempfile.mkdtemp())
        self.addCleanup(lambda: __import__("shutil").rmtree(root, ignore_errors=True))
        sp.run(["git", "init", "-q", str(root)], check=True)
        for name, body in files.items():
            (root / name).write_text(body)
        sp.run(["git", "-C", str(root), "add", "-A"], check=True)
        sp.run(["git", "-C", str(root), "-c", "user.email=scan@example.invalid",
                "-c", "user.name=scan", "commit", "-q", "-m", "scratch"], check=True)
        return root

    def test_the_credential_scan_still_catches_a_planted_key(self):
        header = "-----BEGIN RSA PRIVATE KEY-----" + "\n"
        root = self.scratch_repo({"leaked.pem": header + "MIIEow" + "A" * 200 + "\n"})
        result = self.scan(root)
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("leaked.pem", result.stdout)

    def test_a_mention_of_the_shape_is_not_a_key(self):
        # The distinction the refinement exists for: a detector names the shape in quotes.
        root = self.scratch_repo(
            {"detector.py": 'MARKERS = ("-----BEGIN RSA PRIVATE KEY-----",)\n'})
        result = self.scan(root)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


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


class VerifyTests(unittest.TestCase):
    """`realm verify` is the off-chain half of a capsule proposal: it prints the three digests and
    says which of them the chain records. The chain records the manifest and the envelope and cannot
    verify either; the policy is printed here precisely because the realm does not assert it."""

    CAPSULE = STARTER / "capsule.json"
    INPUT = STARTER / "fixtures" / "accept.json"

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = pathlib.Path(self.tmp.name)
        manifest = json.loads(self.CAPSULE.read_bytes())
        manifest["capabilities"]["model"] = {
            "provider_class": "fixture", "model": "fixture/echo", "max_tokens": 256,
            "max_price_per_million": 0, "on_refusal": "stop",
        }
        self.manifest = manifest
        self.manifest_bytes = json.dumps(manifest, indent=2).encode()
        self.manifest_path = self.root / "capsule.json"
        self.manifest_path.write_bytes(self.manifest_bytes)
        self.env = envelopes.new(
            chain="local", realm="gno.land/r/me/app", job="7",
            capsule_digest=envelopes.digest_bytes(self.manifest_bytes),
            input_digest=envelopes.file_digest(self.INPUT),
            requester="g1requester", action="Fulfill", grant="grant-abc",
            deadline="2099-01-01T00:00:00Z", capsule=self.manifest,
            capsule_digest_for_check=envelopes.digest_bytes(self.manifest_bytes),
        )
        self.envelope_path = self.root / "envelope.json"
        self.envelope_path.write_bytes(envelopes.canonical(self.env))

    def tearDown(self):
        self.tmp.cleanup()

    def verify(self, *args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = cli.main(["verify", *args])
        return code, json.loads(out.getvalue())

    def test_the_three_digests_and_what_each_binds(self):
        code, report = self.verify("--capsule", str(self.manifest_path))
        self.assertEqual(code, 0)
        self.assertEqual(report["digests"]["manifest"],
                         envelopes.digest_bytes(self.manifest_bytes))
        self.assertEqual(report["digests"]["policy"], capsule.policy_digest(self.manifest))
        self.assertIsNone(report["digests"]["envelope"])
        self.assertEqual(report["recorded_on_chain"], ["manifest", "envelope"])
        self.assertEqual(report["not_recorded_on_chain"], ["policy"])

    def test_the_envelope_is_checked_against_the_manifest(self):
        code, report = self.verify("--capsule", str(self.manifest_path),
                                   "--envelope", str(self.envelope_path))
        self.assertEqual(code, 0)
        self.assertEqual(report["digests"]["envelope"], envelopes.envelope_digest(self.env))

    def test_an_envelope_from_another_manifest_is_refused(self):
        other = json.loads(self.CAPSULE.read_bytes())
        other_path = self.root / "other.json"
        other_path.write_text(json.dumps(other, indent=2))
        code, report = self.verify("--capsule", str(other_path),
                                   "--envelope", str(self.envelope_path))
        self.assertEqual(code, 1)
        self.assertFalse(report["ok"])
        self.assertTrue(report["problems"])

    def test_a_capsule_that_asks_for_no_model_has_no_policy_digest(self):
        manifest = json.loads(self.CAPSULE.read_bytes())
        manifest["capabilities"]["model"] = False
        path = self.root / "no-model.json"
        path.write_text(json.dumps(manifest, indent=2))
        code, report = self.verify("--capsule", str(path))
        self.assertEqual(code, 0)
        self.assertIsNone(report["digests"]["policy"])


class PatternAuthorityTests(unittest.TestCase):
    """The template ships three shared authorities, and these assert the pattern ran, not that it
    imports. One scaffold and one `gno test -v` are shared by all three: the pattern's own tests are
    the read, and a clause passes only when its named test passed with the refusal text it asserts.
    """

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.project = pathlib.Path(cls.tmp.name) / "agreement"
        with contextlib.redirect_stdout(io.StringIO()):
            code = cli.main(["init", str(cls.project), "--name", "agreement",
                             "--pattern", "agreement"])
        if code:
            raise unittest.SkipTest("the pattern could not be scaffolded")
        completed = subprocess.run(
            [str(chain.bin_path("gno")), "test", "-root-dir", str(toolchain.source()), "-v", "."],
            cwd=str(cls.project), capture_output=True, text=True, env=toolchain.env())
        cls.output = completed.stdout + completed.stderr

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def assertPassed(self, *names):
        for name in names:
            self.assertIn("--- PASS: " + name, self.output)

    def test_delegation_reports_without_deciding(self):
        self.assertPassed("TestDelegationReportsWithoutDeciding", "TestDelegationRefusals")

    def test_a_delegated_report_needs_the_countersigners(self):
        self.assertPassed("TestApprovalsThresholdAndWithdrawal")

    def test_a_contest_restores_overturns_or_times_out(self):
        self.assertPassed("TestDisputeRestoresOrOverturns", "TestDisputeTimeoutIsUndecided")


if __name__ == "__main__":
    unittest.main()
