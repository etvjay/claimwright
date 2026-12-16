"""Rubric-driven evaluation for the builder's own project.

This is the toolkit promising what this repository does to itself: a rubric written
before the work, a read behind every pass, and a score that cannot be quoted without
the state it describes. The rules only matter if the code enforces them, so:

* a criterion passes only when its check exits 0 *and* leaves a non-empty read;
* a check that writes nothing, times out, or fails is never a pass;
* a criterion with no check is `needs-human` and scores nothing;
* the record carries the source state, and the printed score repeats it on the same line.

The scaffolded rubric therefore scores 0.00 on an empty project. A tool that could
hand a passing score to work nobody did would be the failure it exists to prevent.
"""

from __future__ import annotations

import json
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from .toolchain import RELEASE, SOURCE_COMMIT

DEFAULT_TIMEOUT = 120.0
SCORE_FORMAT = "{:.2f}"

RULES = """\
## Rules this rubric is run under

1. **Criteria before code.** A criterion states what will be true before the work is
   done, so the work cannot redefine it.
2. **No pass without a read.** A criterion passes only when its check exits 0 and
   leaves a non-empty read file behind. A check that passes and writes nothing is a
   fail, because there is nothing to look at. This has a consequence worth learning
   early: a check that proves its point by exit code alone (`test -f`, `grep -q`)
   cannot pass. Make it print what it saw.
3. **A failure is never adjudicated away.** The runner reports arithmetic. It does not
   decide that a failure is acceptable, and no verdict is upgraded for a good reason.
4. **A number travels with its state.** Every score is printed with the source digest it
   was measured at. A score quoted without that state is not a score.

`needs-human` criteria score nothing. To make one count, replace it with a check: a
person's word is not a read, and the rubric is only worth what its criteria are worth.

A score is a record of checks against a rubric, not a judgement of the application.
"""


class EvalError(Exception):
    """The rubric or the invocation is wrong; nothing was scored."""


# ------------------------------------------------------------------------------- scaffold

def default_rubric() -> dict:
    return {
        "version": 1,
        "groups": [
            {"id": "behaviour", "title": "Behaviour from the entry point", "weight": 40},
            {"id": "state", "title": "State from the chain", "weight": 30},
            {"id": "record", "title": "The record a reviewer needs", "weight": 30},
        ],
        "criteria": [
            {
                "id": "B1",
                "group": "behaviour",
                "title": "The project's gates pass on a local chain",
                "check": "realm test",
                "read": "reads/B1.txt",
                "note": "The toolkit's four gates: format, lint, unit tests, chain assertions.",
            },
            {
                "id": "B2",
                "group": "behaviour",
                "title": "A rejection case is exercised, not just the acceptance",
                "check": "grep -i -m1 'rejection' tests/chain.py",
                "read": "reads/B2.txt",
                "note": "Replace this with your own failing case. A project with no "
                        "rejection path has not shown what happens when an input is wrong.",
            },
            {
                "id": "S1",
                "group": "state",
                "title": "A run left a build record behind",
                "check": "ls -l .realm/build-record.json",
                "read": "reads/S1.txt",
                "note": "State observed by the run, not claimed in prose.",
            },
            {
                "id": "S2",
                "group": "state",
                "title": "A reviewer confirms the clause is the rule the business intended",
                "check": None,
                "read": "reads/S2.txt",
                "note": "Only a person can answer this. Write a check that records their "
                        "answer, or leave it unscored.",
            },
            {
                "id": "R1",
                "group": "record",
                "title": "The Agent Capsule validates",
                "check": "realm capsule validate capsule.json",
                "read": "reads/R1.txt",
                "note": "A manifest that does not validate cannot describe what may run.",
            },
            {
                "id": "R2",
                "group": "record",
                "title": "The README says what the worker is and is not",
                "check": "grep -i -m1 'authorized relay' README.md",
                "read": "reads/R2.txt",
                "note": "A worker that signs a result is an authorized relay, not an "
                        "attested one, and the README says so.",
            },
        ],
    }


def render_criteria(rubric: dict, project: str) -> str:
    lines = [
        f"# Evaluation criteria · {project}",
        "",
        "Scaffolded by `realm eval init`. This file is generated from `eval/criteria.json`;",
        "edit the JSON and run `realm eval init --force` to regenerate it, or edit both.",
        "",
        "| Criterion | Group | Weight | Check |",
        "| --- | --- | --- | --- |",
    ]
    total = _total_weight(rubric)
    for criterion in rubric["criteria"]:
        weight = _criterion_weight(rubric, criterion)
        check = criterion.get("check")
        shown = f"`{check}`" if check else "none: needs-human"
        lines.append(f"| **{criterion['id']}** {criterion['title']} | {criterion['group']} | "
                     f"{weight:.2f} | {shown} |")
    lines += ["", f"Total weight {total:.2f}.", ""]
    for group in rubric["groups"]:
        lines.append(f"### {group['title']} ({group['id']}, {group['weight']})")
        lines.append("")
        for criterion in rubric["criteria"]:
            if criterion["group"] != group["id"]:
                continue
            lines.append(f"- **{criterion['id']}.** {criterion['title']}")
            note = criterion.get("note")
            if note:
                lines.append(f"  {note}")
        lines.append("")
    lines.append(RULES)
    return "\n".join(lines) + "\n"


def scaffold(root: Path, force: bool = False) -> dict:
    root = Path(root)
    criteria_path = root / "eval" / "criteria.json"
    if criteria_path.exists() and not force:
        raise EvalError(
            f"{criteria_path} already exists; a rubric is a decision, so it is not "
            "regenerated by accident. Pass --force to overwrite it."
        )
    rubric = default_rubric()
    (root / "eval" / "reads").mkdir(parents=True, exist_ok=True)
    (root / "eval" / "records").mkdir(parents=True, exist_ok=True)
    criteria_path.write_text(json.dumps(rubric, indent=2) + "\n")
    md_path = root / "eval" / "CRITERIA.md"
    md_path.write_text(render_criteria(rubric, root.name or "this project"))
    return {"criteria": str(criteria_path), "criteria_md": str(md_path),
            "rubric": rubric}


# -------------------------------------------------------------------------------- rubric

def load(root: Path) -> dict:
    root = Path(root)
    criteria_path = root / "eval" / "criteria.json"
    if not criteria_path.exists():
        raise EvalError(f"no rubric at {criteria_path}; run `realm eval init` first")
    try:
        rubric = json.loads(criteria_path.read_text())
    except json.JSONDecodeError as error:
        raise EvalError(f"{criteria_path} is not valid JSON: {error}") from None
    problems = validate(rubric, root)
    if problems:
        raise EvalError("the rubric is not runnable:\n  " + "\n  ".join(problems))
    return rubric


def validate(rubric: dict, root: Path) -> list[str]:
    if not isinstance(rubric, dict):
        return ["the rubric must be a JSON object"]
    problems: list[str] = []
    groups = rubric.get("groups")
    criteria = rubric.get("criteria")
    if not isinstance(groups, list) or not groups:
        problems.append("`groups` must be a non-empty list")
        groups = []
    if not isinstance(criteria, list) or not criteria:
        problems.append("`criteria` must be a non-empty list")
        criteria = []

    group_ids: list[str] = []
    total = 0.0
    for index, group in enumerate(groups):
        if not isinstance(group, dict):
            problems.append(f"group {index} is not an object")
            continue
        gid = group.get("id")
        if not isinstance(gid, str) or not gid:
            problems.append(f"group {index} has no id")
            continue
        group_ids.append(gid)
        weight = group.get("weight")
        if not isinstance(weight, (int, float)):
            problems.append(f"group {gid} has no numeric weight")
        else:
            total += float(weight)
    if problems:
        return problems
    if abs(total - 100.0) > 1e-9:
        problems.append(f"group weights total {total:g}, not 100")

    seen: set[str] = set()
    counted: dict[str, int] = {gid: 0 for gid in group_ids}
    for index, criterion in enumerate(criteria):
        label = f"criterion {index}"
        if not isinstance(criterion, dict):
            problems.append(f"{label} is not an object")
            continue
        cid = criterion.get("id")
        if not isinstance(cid, str) or not cid:
            problems.append(f"{label} has no id")
            continue
        label = f"criterion {cid}"
        if cid in seen:
            problems.append(f"{label} is defined twice")
        seen.add(cid)
        if not isinstance(criterion.get("title"), str) or not criterion.get("title"):
            problems.append(f"{label} has no title")
        group = criterion.get("group")
        if group not in counted:
            problems.append(f"{label} names group {group!r}, which does not exist")
        else:
            counted[group] += 1
        check = criterion.get("check")
        if check is not None and (not isinstance(check, str) or not check.strip()):
            problems.append(f"{label} has a check that is not a command string")
        read = criterion.get("read")
        if not isinstance(read, str) or not read:
            problems.append(f"{label} has no read path")
        else:
            try:
                read_path(root, read)
            except EvalError as error:
                problems.append(f"{label}: {error}")
    for gid, count in counted.items():
        if count == 0:
            problems.append(f"group {gid} has no criteria, so its weight is unreachable")
    return problems


def read_path(root: Path, relative: str) -> Path:
    """Resolve a read path under `<root>/eval/reads/`, refusing anything that escapes."""
    root = Path(root).resolve()
    allowed = (root / "eval" / "reads").resolve()
    candidate = (root / "eval" / relative).resolve()
    if candidate != allowed and allowed not in candidate.parents:
        raise EvalError(f"read path {relative!r} resolves outside eval/reads")
    return candidate


# ----------------------------------------------------------------------------------- run

def source_state(root: Path) -> dict:
    root = Path(root)
    try:
        head = subprocess.run(["git", "-C", str(root), "rev-parse", "--short", "HEAD"],
                              capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.SubprocessError):
        return {"state": "unversioned", "head": None, "dirty": None}
    if head.returncode != 0:
        return {"state": "unversioned", "head": None, "dirty": None}
    try:
        status = subprocess.run(["git", "-C", str(root), "status", "--porcelain"],
                                capture_output=True, text=True, timeout=10)
        dirty = bool(status.stdout.strip()) if status.returncode == 0 else None
    except (OSError, subprocess.SubprocessError):
        dirty = None
    return {"state": "versioned", "head": head.stdout.strip(), "dirty": dirty}


def run(root: Path, strict: bool = False, timeout: float = DEFAULT_TIMEOUT,
        out=None) -> tuple[dict, int]:
    root = Path(root)
    out = out or sys.stdout
    rubric = load(root)
    records_dir = root / "eval" / "records"
    records_dir.mkdir(parents=True, exist_ok=True)

    results = []
    for criterion in rubric["criteria"]:
        target = read_path(root, criterion["read"])
        target.parent.mkdir(parents=True, exist_ok=True)
        # Truncate first: a pass has to come from this run, not from an earlier one.
        target.write_text("")
        check = criterion.get("check")
        header = f"# {criterion['id']} {criterion['title']}\n"
        if check is None:
            verdict, exit_code = "needs-human", None
            body = ("no check is defined for this criterion, so nothing was run and "
                    "nothing is claimed.\n")
        else:
            started = time.monotonic()
            exit_code, timed_out, body = _exec(check, root, timeout)
            elapsed = time.monotonic() - started
            header += f"# command: {check}\n# exit: {exit_code}\n"
            if timed_out:
                verdict = "blocked"
                body = f"the check exceeded the {timeout:g}s timeout\n"
            else:
                if exit_code != 0:
                    verdict = "fail"
                elif not body.strip():
                    verdict = "fail"
                    body = ("the check exited 0 and wrote nothing: no pass without a read\n"
                            + body)
                else:
                    verdict = "pass"
            header += f"# elapsed: {elapsed:.2f}s\n"
        target.write_text(header + "\n" + body)
        results.append({
            "id": criterion["id"],
            "group": criterion["group"],
            "title": criterion["title"],
            "check": check,
            "exit": exit_code,
            "verdict": verdict,
            "read": str(target.relative_to(root)),
            "weight": _criterion_weight(rubric, criterion),
        })

    score = _score(rubric, results)
    counts = {name: sum(1 for r in results if r["verdict"] == name)
              for name in ("pass", "fail", "blocked", "needs-human")}
    source = source_state(root)
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H%M%SZ")
    record = {
        "generated_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "project": root.name,
        "root": str(root),
        "source": source,
        "toolchain": {"release": RELEASE, "source_commit": SOURCE_COMMIT},
        "strict": strict,
        "results": results,
        "score": score,
        "counts": counts,
    }
    record_path = records_dir / f"{stamp}.json"
    record_path.write_text(json.dumps(record, indent=2) + "\n")
    record["record"] = str(record_path.relative_to(root))

    _print_summary(record, out)

    failed = counts["fail"] + counts["blocked"] > 0
    unresolved = strict and counts["needs-human"] > 0
    return record, (1 if failed or unresolved else 0)


def _exec(command: str, root: Path, timeout: float) -> tuple[int, bool, str]:
    """Run one check. Returns (exit, timed_out, captured output)."""
    try:
        completed = subprocess.run(command, shell=True, cwd=str(root),
                                   capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return -1, True, ""
    except OSError as error:
        return 127, False, f"the check could not be started: {error}\n"
    return completed.returncode, False, (completed.stdout or "") + (completed.stderr or "")


def _total_weight(rubric: dict) -> float:
    return float(sum(float(g["weight"]) for g in rubric["groups"]))


def _criterion_weight(rubric: dict, criterion: dict) -> float:
    in_group = [c for c in rubric["criteria"] if c["group"] == criterion["group"]]
    for group in rubric["groups"]:
        if group["id"] == criterion["group"]:
            return float(group["weight"]) / len(in_group) if in_group else 0.0
    return 0.0


def _score(rubric: dict, results: list[dict]) -> dict:
    total = _total_weight(rubric)
    earned = sum(r["weight"] for r in results if r["verdict"] == "pass")
    by_group = {}
    for group in rubric["groups"]:
        weight = float(group["weight"])
        got = sum(r["weight"] for r in results
                  if r["group"] == group["id"] and r["verdict"] == "pass")
        by_group[group["id"]] = {"earned": round(got, 4), "max": round(weight, 4)}
    return {"total": round(earned / total * 100.0, 2) if total else 0.0,
            "earned": round(earned, 4), "max": round(total, 4),
            "by_group": by_group}


def _print_summary(record: dict, out) -> None:
    source = record["source"]
    where = source["state"] if source["state"] == "unversioned" else source["head"]
    if source.get("dirty"):
        where += " (dirty)"
    print(f"realm eval · {record['project']}", file=out)
    for gid, subtotal in record["score"]["by_group"].items():
        print(f"  {gid:<12} {SCORE_FORMAT.format(subtotal['earned'])}/"
              f"{SCORE_FORMAT.format(subtotal['max'])}", file=out)
    print("", file=out)
    for result in record["results"]:
        exit_code = "-" if result["exit"] is None else str(result["exit"])
        print(f"  {result['id']:<4} {result['verdict']:<12} exit {exit_code:<4} "
              f"{result['title']}", file=out)
    counts = record["counts"]
    print("", file=out)
    print(f"{SCORE_FORMAT.format(record['score']['total'])}/100 at source {where} · "
          f"{counts['pass']} pass, {counts['fail']} fail, {counts['blocked']} blocked, "
          f"{counts['needs-human']} needs-human", file=out)
    print(f"record {record['record']}", file=out)
