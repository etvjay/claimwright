#!/usr/bin/env python3
"""Rehearse a deploy on a local chain, and check the rules that stop a wrong one.

Six cases, each a read rather than an assertion about intent:

  plan      a scaffolded project plans one package per library it names, in dependency
            order, with a price
  dry-run   a plan signs nothing: no transaction, no record, and the stage survives so the
            commands it printed can be run
  libs      `--libs ""` plans the realm alone, with its imports pointing at the namespace
            that already carries the libraries: a package cannot be replaced, so a second
            publish under one address must reference rather than re-add them
  no-key    the mainnet path refuses to broadcast without the environment saying so
  broadcast one `addpkg` transaction per package on a local node, each followed by a read
            that the chain answers for the package
  render    the deployed realm answers its own view, so the rewritten imports resolved

Usage:
    python3 eval/deploy.py          # prints CASE lines and DEPLOY n/6
"""

import pathlib
import shutil
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from realm import chain, deploy  # noqa: E402

CASES = []


def case(name, ok, detail):
    CASES.append((name, ok, detail))
    print(f"CASE {name} {'PASS' if ok else 'FAIL'}: {detail}", flush=True)


def scaffold(directory):
    completed = subprocess.run([str(ROOT / "bin" / "realm"), "init", str(directory),
                                "--name", "agreement", "--pattern", "agreement"],
                               capture_output=True, text=True)
    if completed.returncode:
        raise SystemExit("could not scaffold a project:\n" + completed.stdout + completed.stderr)


def main():
    workspace = pathlib.Path(tempfile.mkdtemp(prefix="realm-deploy-eval-"))
    project = workspace / "agreement"
    node = None
    try:
        scaffold(project)

        expected = deploy.declared_libraries(project) + ["agreement"]
        plan = deploy.run(project, "dev")
        order = [step["pkgpath"].rsplit("/", 1)[-1] for step in plan["steps"]]
        case("plan", order == expected
             and plan["estimate"]["total"] > 0
             and plan["steps"][0]["pkgpath"].split("/")[1] == "p",
             "order " + " -> ".join(order) + f", estimate {plan['estimate']['total']}ugnot")
        case("dry-run", plan["transactions"] == [] and "commands" in plan
             and pathlib.Path(plan["stage"]).is_dir(),
             f"no transactions, {len(plan['commands'])} commands printed, stage kept")

        only_realm = deploy.run(project, "dev", libs=[])
        staged = pathlib.Path(only_realm["stage"]) / "r" / "agreement"
        source = next(staged.glob("*.gno")).read_text()
        namespace = only_realm["namespace"]
        case("libs", [step["name"] for step in only_realm["steps"]] == ["agreement"]
             and f"gno.land/p/{namespace}/evidence" in source
             and f"gno.land/p/{namespace}/disputes" in source,
             f"one step; the realm imports gno.land/p/{namespace}/... which a republication reuses")

        try:
            deploy.run(project, "mainnet", broadcast=True, timeout=1)
            case("no-key", False, "a mainnet broadcast was not refused")
        except deploy.DeployError as exc:
            case("no-key", "REALM_MAINNET_OK" in str(exc), str(exc)[:110])

        node = chain.Node(project, project / deploy.project.KEYBASE, web=False).start()
        node.wait_ready(90)
        result = deploy.run(project, "dev", broadcast=True, timeout=60)
        heights = [tx["height"] for tx in result["transactions"]]
        case("broadcast", len(result["transactions"]) == len(expected)
             and all(tx["deployed"] for tx in result["transactions"])
             and result["package"] in (project / ".realm" / "deploy-dev.json").read_text(),
             "heights " + ", ".join(str(h) for h in heights)
             + " -> " + ", ".join(tx["pkgpath"].rsplit("/", 1)[-1] for tx in result["transactions"]))

        view = subprocess.run([str(chain.bin_path("gnokey")), "query",
                               "-home", str(project / deploy.project.KEYBASE),
                               "-remote", chain.RPC, "-data", result["package"] + ":",
                               "vm/qrender"], capture_output=True, text=True)
        text = view.stdout + view.stderr
        case("render", "clause=" in text and "requests=" in text,
             "the deployed realm answered " + " ".join(text.split())[:100])
    except Exception as error:  # a rehearsal that dies is a failing case, not a silent skip
        case("harness", False, f"{type(error).__name__}: {error}")
    finally:
        if node is not None:
            node.stop()
        shutil.rmtree(workspace, ignore_errors=True)

    passed = sum(1 for _, ok, _ in CASES if ok)
    print(f"DEPLOY {passed}/{len(CASES)}")
    return 0 if passed == len(CASES) else 1


if __name__ == "__main__":
    raise SystemExit(main())
