#!/usr/bin/env python3
"""run.py — the lab's own evaluation runner.

    python3 run.py --criteria criteria.json --artefact artefact.txt
    python3 run.py ... --strict
    python3 run.py ... --adjudications adjudications.json --json out.json --md out.md

It grades a criteria file by running each criterion's check, applies an adjudications ledger,
and writes report.json and report.md. Python standard library only, because the toolkit already
requires Python and nothing else in this repository requires Node.

The rules it enforces are the ones the record claims:

  NO READ, NO PASS. A check that exits 0 without printing anything is recorded as a failure of
  the check, not a pass, because a verdict without a read is not evidence.

  A FAIL CANNOT BE ADJUDICATED. Only `needs-human` and `blocked` may move to pass, and only with
  both a read and a reason. `fail` and `pass` are deliberately not movable.

  HEADS UP. A failed health gate makes the run void: it gets no score at all, so an unhealthy
  machine cannot be averaged into a good number.

Exit codes: 0 no failures · 1 a criterion failed (or, with --strict, anything but pass) ·
2 bad input · 3 void run.
"""

import argparse
import json
import os
import re
import signal
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

EXIT_OK, EXIT_FAILED, EXIT_CONFIG, EXIT_VOID = 0, 1, 2, 3
VERDICTS = ("pass", "fail", "blocked", "needs-human")
MOVABLE = ("needs-human", "blocked")
DEFAULT_TIMEOUT_MS = 120_000
TOOL = "realm-eval"


class ConfigError(Exception):
    pass


# --------------------------------------------------------------------------------------------
# Arguments


def parse_args(argv):
    parser = argparse.ArgumentParser(
        prog="run.py", add_help=False, description="Grade a criteria file and write a report.")
    parser.add_argument("--criteria", default="criteria.json")
    parser.add_argument("--artefact", default="artefact.txt")
    parser.add_argument("--adjudications", default=None)
    parser.add_argument("--json", dest="json_path", default=None)
    parser.add_argument("--md", dest="md_path", default=None)
    parser.add_argument("--strict", action="store_true")
    parser.add_argument("-h", "--help", action="store_true")
    try:
        args = parser.parse_args(argv)
    except SystemExit:
        raise ConfigError("bad arguments; run with --help")
    if args.help:
        print(__doc__.split("Exit codes")[0].strip())
        raise SystemExit(EXIT_OK)
    return args


# --------------------------------------------------------------------------------------------
# Criteria


def display(path):
    """A path a report can travel with: relative when it is inside the working directory."""
    relative = os.path.relpath(path, os.getcwd())
    return str(path) if relative.startswith("..") else relative


def load_criteria(path):
    path = Path(path)
    if not path.exists():
        raise ConfigError(f"criteria file not found: {path}")
    try:
        parsed = json.loads(path.read_text())
    except json.JSONDecodeError as error:
        raise ConfigError(f"criteria file is not valid JSON: {path}: {error}") from error

    groups = parsed.get("groups")
    if not isinstance(groups, dict) or not groups:
        raise ConfigError("criteria: `groups` must be an object of { name: { weight } }")
    for name, group in groups.items():
        weight = group.get("weight") if isinstance(group, dict) else None
        if not isinstance(weight, (int, float)) or weight <= 0:
            raise ConfigError(f'criteria: group "{name}" needs a positive numeric weight')
    total = sum(group["weight"] for group in groups.values())
    if abs(total - 100) > 1e-9:
        raise ConfigError(f"criteria: group weights must sum to 100, they sum to {total}")

    criteria = parsed.get("criteria")
    if not isinstance(criteria, list) or not criteria:
        raise ConfigError("criteria: `criteria` must be a non-empty array")

    problems, seen = [], set()
    for index, criterion in enumerate(criteria):
        where = f"criteria[{index}] ({criterion.get('id')})" if criterion.get("id") else f"criteria[{index}]"
        identifier = criterion.get("id")
        if not isinstance(identifier, str) or not identifier.strip():
            problems.append(f"{where}: needs a string id")
        elif identifier in seen:
            problems.append(f"{where}: duplicate id")
        else:
            seen.add(identifier)
        if criterion.get("group") not in groups:
            problems.append(f'{where}: group "{criterion.get("group")}" is not declared in groups')
        weight = criterion.get("weight")
        if not isinstance(weight, (int, float)) or weight <= 0:
            problems.append(f"{where}: needs a positive numeric weight (relative to its group)")
        for field in ("statement", "observe", "threshold"):
            value = criterion.get(field)
            if not isinstance(value, str) or not value.strip():
                problems.append(f'{where}: needs a "{field}" a stranger could read')
        if not isinstance(criterion.get("check"), dict):
            problems.append(f"{where}: needs a check object")
    for name in groups:
        if not any(criterion.get("group") == name for criterion in criteria):
            problems.append(f'group "{name}" declares a weight but has no criteria')
    if problems:
        raise ConfigError("criteria: %d problem(s)\n  - %s" % (len(problems), "\n  - ".join(problems)))

    return {"product": parsed.get("product") or "unnamed build", "groups": groups,
            "criteria": criteria, "health": parsed.get("health"), "source": display(path)}


# --------------------------------------------------------------------------------------------
# The artefact record: what is being scored


def load_artefact(path):
    path = Path(path)
    if not path.exists():
        raise ConfigError(
            f"artefact record not found: {path}\n"
            "The runner will not score something it cannot name. The record needs "
            "commit, artefact_sha256, timestamp, and at least one environment.<name>.")
    values, environment, problems = {}, {}, []
    for number, raw in enumerate(path.read_text().splitlines(), start=1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        colon = line.find(":")
        if colon <= 0:
            problems.append(f"line {number}: expected \"key: value\", got {raw!r}")
            continue
        key, value = line[:colon].strip(), line[colon + 1:].strip()
        if not value:
            problems.append(f"line {number}: {key} is empty — an empty field is not a recorded fact")
        elif key.startswith("environment."):
            environment[key[len("environment."):]] = value
        else:
            values[key] = value
    for key in ("commit", "artefact_sha256", "timestamp"):
        if not values.get(key):
            problems.append(f"missing required field: {key}")
    if not environment:
        problems.append("missing at least one environment.<name> value (the environment is part of what you scored)")
    if values.get("commit") and not re.fullmatch(r"[0-9a-f]{7,40}", values["commit"], re.I):
        problems.append(f"commit must be a git sha, got {values['commit']!r}")
    if values.get("artefact_sha256") and not re.fullmatch(r"[0-9a-f]{64}", values["artefact_sha256"], re.I):
        problems.append(f"artefact_sha256 must be 64 hex characters, got {values['artefact_sha256']!r}")
    if values.get("timestamp") and not valid_instant(values["timestamp"]):
        problems.append(f"timestamp must be an ISO-8601 instant, got {values['timestamp']!r}")
    if problems:
        raise ConfigError(f"artefact record is incomplete: {path}\n  - " + "\n  - ".join(problems))
    return {"commit": values["commit"], "artefact": values.get("artefact", values["artefact_sha256"]),
            "sha256": values["artefact_sha256"].lower(), "timestamp": values["timestamp"],
            "environment": environment, "source": display(path)}


def valid_instant(value):
    try:
        datetime.fromisoformat(value.replace("Z", "+00:00"))
        return True
    except ValueError:
        return False


# --------------------------------------------------------------------------------------------
# Checks


def check_env(artefact):
    env = {"EVAL_COMMIT": artefact["commit"], "EVAL_ARTEFACT_SHA256": artefact["sha256"],
           "EVAL_ARTEFACT_TIMESTAMP": artefact["timestamp"]}
    for key, value in artefact["environment"].items():
        env["EVAL_ENV_" + re.sub(r"[^A-Za-z0-9]", "_", key).upper()] = value
    return env


def run_sh(command, cwd, timeout_ms, env):
    """Exit 0 is a pass, exit 3 is `blocked`, anything else is a fail. No timeout is a pass."""
    started = datetime.now()
    process = subprocess.Popen(
        [os.environ.get("SHELL", "/bin/sh"), "-c", command], cwd=cwd,
        env={**os.environ, **env}, stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, start_new_session=True)
    timed_out = False
    try:
        output, _ = process.communicate(timeout=timeout_ms / 1000)
    except subprocess.TimeoutExpired:
        timed_out = True
        # A check may start children (a chain node, a server). Kill the group, not just the shell,
        # or the port stays held and the next run fails for a reason nobody can see.
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        output, _ = process.communicate()
    read = (output or "").strip()
    duration = int((datetime.now() - started).total_seconds() * 1000)
    if timed_out:
        return {"verdict": "blocked", "read": read, "reason": f"timed out after {timeout_ms}ms",
                "command": command, "durationMs": duration}
    code = process.returncode
    if code == 0:
        return {"verdict": "pass", "read": read, "command": command, "exitCode": 0,
                "durationMs": duration}
    if code == 3:
        return {"verdict": "blocked", "read": read,
                "reason": "the check reported it could not observe (exit 3)",
                "command": command, "exitCode": 3, "durationMs": duration}
    return {"verdict": "fail", "read": read, "reason": f"the check exited {code}",
            "command": command, "exitCode": code, "durationMs": duration}


def run_check(criterion, base_dir, artefact):
    check = criterion["check"]
    kind = check.get("kind") or ("sh" if check.get("run") else None)
    if kind == "human":
        return {"verdict": "needs-human", "read": "",
                "reason": None if check.get("ask") else "no question was written for the person",
                "ask": check.get("ask"), "command": "human", "durationMs": 0}
    if kind == "sh":
        command = check.get("run")
        if not isinstance(command, str) or not command.strip():
            raise ConfigError(f'criterion {criterion["id"]}: a sh check needs a "run" command')
        return run_sh(command, base_dir, check.get("timeoutMs", DEFAULT_TIMEOUT_MS),
                      check_env(artefact))
    if kind == "module":
        raise ConfigError(f'criterion {criterion["id"]}: module checks are not supported by the '
                          "Python runner; express the check as a shell command")
    raise ConfigError(f'criterion {criterion["id"]}: a check needs kind "sh" or "human"')


# --------------------------------------------------------------------------------------------
# Adjudications: a person moving a verdict the runner could not settle


def load_adjudications(path, criteria_path):
    ledger = Path(path) if path else Path(criteria_path).parent / "adjudications.json"
    if not ledger.exists():
        return {"entries": {}, "source": None}
    try:
        parsed = json.loads(ledger.read_text())
    except json.JSONDecodeError as error:
        raise ConfigError(f"adjudications file is not valid JSON: {ledger}: {error}") from error
    entries = parsed.get("entries", parsed) if isinstance(parsed, dict) else None
    if not isinstance(entries, dict):
        raise ConfigError(f'adjudications: expected {{ "entries": {{ "<id>": {{ ... }} }} }} in {ledger}')
    return {"entries": entries, "source": str(ledger)}


def apply_adjudications(results, entries):
    applied, refused = [], []
    for identifier, entry in entries.items():
        result = next((r for r in results if r["id"] == identifier), None)
        if result is None:
            refused.append({"id": identifier, "why": "no criterion with that id in the criteria file"})
            continue
        if result["verdict"] not in MOVABLE:
            refused.append({"id": identifier,
                            "why": f'a {result["verdict"]} cannot be adjudicated; only needs-human and blocked can move'})
            continue
        if not isinstance(entry, dict) or entry.get("verdict") != "pass":
            refused.append({"id": identifier,
                            "why": f'an adjudication may only move a criterion to pass, not to {entry.get("verdict") if isinstance(entry, dict) else None!r}'})
            continue
        read = entry.get("read")
        read = [read] if isinstance(read, str) else read if isinstance(read, list) else []
        lines = [line.strip() for line in read if isinstance(line, str) and line.strip()]
        if not lines:
            refused.append({"id": identifier,
                            "why": "an adjudication without a read is an opinion; include the hash, status or body that settled it"})
            continue
        reason = entry.get("reason")
        if not isinstance(reason, str) or not reason.strip():
            refused.append({"id": identifier, "why": "an adjudication needs a reason"})
            continue
        moved_from = result["verdict"]
        result["verdict"] = "pass"
        result["read"] = "\n".join(lines)
        result["reason"] = None
        result["adjudicated"] = {"by": entry.get("by", "unattributed"), "at": entry.get("at"),
                                 "reason": reason.strip(), "read": lines, "movedFrom": moved_from}
        applied.append({"id": identifier, **result["adjudicated"]})
    return {"applied": applied, "refused": refused}


# --------------------------------------------------------------------------------------------
# Score arithmetic


def score(groups, results):
    rows, total = [], 0.0
    for name, group in groups.items():
        in_group = [r for r in results if r["group"] == name]
        total_weight = sum(r["weight"] for r in in_group)
        passed_weight = sum(r["weight"] for r in in_group if r["verdict"] == "pass")
        fraction = passed_weight / total_weight if total_weight else 0
        contribution = group["weight"] * fraction
        total += contribution
        rows.append({"group": name, "weight": group["weight"], "passedWeight": passed_weight,
                     "totalWeight": total_weight, "fraction": fraction,
                     "contribution": contribution})
    out_of = sum(row["weight"] for row in rows)
    formula = "  +  ".join(
        f'{row["group"]} {row["weight"]} × ({row["passedWeight"]}/{row["totalWeight"]}) = {row["contribution"]:.2f}'
        for row in rows) + f"  =  {total:.2f} / {out_of}"
    return {"rows": rows, "score": total, "outOf": out_of, "formula": formula}


# --------------------------------------------------------------------------------------------
# Output


def counts(results):
    out = {verdict: 0 for verdict in VERDICTS}
    for result in results:
        out[result["verdict"]] += 1
    return out


def label(verdict):
    return "NEEDS-HUMAN" if verdict == "needs-human" else verdict.upper()


def artefact_block(artefact):
    env = "  ".join(f"{k}={v}" for k, v in artefact["environment"].items())
    return [f'commit      {artefact["commit"]}', f'artefact    {artefact["sha256"]}',
            f'timestamp   {artefact["timestamp"]}', f"environment {env}"]


def render_markdown(report, criteria_by_id):
    lines = [f'# {report["product"]} — evaluation report', "",
             f'Generated {report["generatedAt"]}. ' + ("**This run is void.**" if report["void"] else ""), "",
             "## Artefact under test", "", "| | |", "| --- | --- |"]
    lines.append(f'| Commit | `{report["artefact"]["commit"]}` |')
    lines.append(f'| Artefact sha256 | `{report["artefact"]["sha256"]}` |')
    lines.append(f'| Recorded | {report["artefact"]["timestamp"]} |')
    for key, value in report["artefact"]["environment"].items():
        lines.append(f"| {key} | `{value}` |")
    lines.append("")
    if report["void"]:
        lines += ["## Void", "", report["voidReason"], "",
                  "No score is reported for a void run. Fix the environment and run it again.", ""]
        return "\n".join(lines) + "\n"

    lines += ["## Score", "", "| Group | Weight | Passed weight | Group weight in group | Contribution |",
              "| --- | --- | --- | --- | --- |"]
    for row in report["groups"]:
        lines.append(f'| {row["group"]} | {row["weight"]} | {row["passedWeight"]} / {row["totalWeight"]} '
                     f'| {row["fraction"] * 100:.1f}% | {row["contribution"]:.2f} |')
    lines.append(f'| **Total** | {report["overall"]["outOf"]} | | | **{report["overall"]["score"]:.2f}** |')
    lines += ["", "Arithmetic:", "", "```", report["overall"]["formula"], "```", ""]

    for name in report["groups"]:
        lines += [f'## {name["group"]}', ""]
        for result in (r for r in report["results"] if r["group"] == name["group"]):
            criterion = criteria_by_id[result["id"]]
            lines += [f'### {result["id"]} — {label(result["verdict"])} · {criterion["statement"]}', "",
                      f'*Observed by:* {criterion["observe"]}',
                      f'*Threshold:* {criterion["threshold"]}']
            if result.get("command"):
                lines.append(f'*Ran:* `{result["command"]}`')
            if result.get("reason"):
                lines.append(f'*Why {result["verdict"]}:* {result["reason"]}')
            if result.get("ask"):
                lines.append(f'*Ask the person:* {result["ask"]}')
            if result.get("adjudicated"):
                adjudicated = result["adjudicated"]
                lines.append(f'*Adjudicated:* {adjudicated["by"]} at '
                             f'{adjudicated.get("at") or "(no time recorded)"} — {adjudicated["reason"]} '
                             f'(moved from {adjudicated["movedFrom"]})')
            lines.append("")
            if result.get("read"):
                lines += ["```", result["read"], "```", ""]
            else:
                lines += ["*Read:* none. " + ("This should be impossible — a pass without a read is refused by the runner."
                                              if result["verdict"] == "pass" else "Nothing was observed."), ""]

    applied, refused = report["adjudications"]["applied"], report["adjudications"]["refused"]
    if applied or refused:
        lines += ["## Adjudications", ""]
        for entry in applied:
            lines.append(f'- Moved `{entry["id"]}` from {entry["movedFrom"]} to pass: '
                         f'{entry["reason"]} ({entry["by"]})')
        for entry in refused:
            lines.append(f'- **Refused** `{entry["id"]}`: {entry["why"]}')
        lines.append("")

    counts_line = (f'pass {report["counts"]["pass"]} · fail {report["counts"]["fail"]} · '
                   f'blocked {report["counts"]["blocked"]} · needs-human {report["counts"]["needs-human"]}')
    lines += ["## Verdict counts", "", counts_line, ""]
    return "\n".join(lines) + "\n"


def print_report(report, criteria_by_id):
    out = [f'{TOOL} — {report["product"]}', ""]
    out += ["  " + line for line in artefact_block(report["artefact"])]
    out.append("")
    if report["void"]:
        out += [f'VOID: {report["voidReason"]}',
                "No score. A run against an unhealthy system is void, never a low score."]
        print("\n".join(out))
        return
    for result in report["results"]:
        criterion = criteria_by_id[result["id"]]
        out.append(f'  {result["id"]:<6} {label(result["verdict"]):<12} {criterion["statement"]}')
        if result.get("read"):
            for line in result["read"].splitlines()[:4]:
                out.append(f"         read: {line}")
            extra = len(result["read"].splitlines()) - 4
            if extra > 0:
                out.append(f"         read: … {extra} more line(s), see the report")
        else:
            reason = f' — {result["reason"]}' if result.get("reason") else ""
            out.append(f"         read: none{reason}")
    out += ["", "score"]
    for row in report["groups"]:
        out.append(f'  {row["group"]:<12} {row["weight"]} × ({row["passedWeight"]}/{row["totalWeight"]}) '
                   f'= {row["contribution"]:.2f}')
    out.append(f'  {"":<12} {"-" * 28}')
    out.append(f'  {"total":<12} = {report["overall"]["score"]:.2f} / {report["overall"]["outOf"]}')
    out.append(f'  {"":<12} pass {report["counts"]["pass"]} · fail {report["counts"]["fail"]} · '
               f'blocked {report["counts"]["blocked"]} · needs-human {report["counts"]["needs-human"]}')
    if report["adjudications"]["applied"]:
        out.append("  adjudicated: " + ", ".join(e["id"] for e in report["adjudications"]["applied"]))
    if report["adjudications"]["refused"]:
        out.append("  refused: " + "; ".join(f'{e["id"]} ({e["why"]})'
                                             for e in report["adjudications"]["refused"]))
    out += ["", f'  report: {report["paths"]["json"]}', f'  markdown: {report["paths"]["md"]}']
    print("\n".join(out))


# --------------------------------------------------------------------------------------------
# Main


def main(argv):
    args = parse_args(argv)
    criteria_path = Path(args.criteria).resolve()
    base_dir = criteria_path.parent
    criteria = load_criteria(criteria_path)
    artefact = load_artefact(Path(args.artefact).resolve())

    json_path = Path(args.json_path).resolve() if args.json_path else base_dir / "report.json"
    md_path = Path(args.md_path).resolve() if args.md_path else json_path.parent / "report.md"
    generated_at = datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")
    by_id = {criterion["id"]: criterion for criterion in criteria["criteria"]}

    def write(report):
        report["paths"] = {"json": display(json_path), "md": display(md_path)}
        json_path.parent.mkdir(parents=True, exist_ok=True)
        md_path.parent.mkdir(parents=True, exist_ok=True)
        json_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n")
        md_path.write_text(render_markdown(report, by_id))

    health = criteria["health"]
    if health:
        command = health.get("run") or health.get("command")
        if not isinstance(command, str) or not command.strip():
            raise ConfigError("criteria: `health` needs a `run` command")
        outcome = run_sh(command, str(base_dir), health.get("timeoutMs", DEFAULT_TIMEOUT_MS), {})
        if outcome["verdict"] != "pass":
            detail = outcome.get("read", "").splitlines()
            report = {"tool": TOOL, "version": 1, "product": criteria["product"],
                      "generatedAt": generated_at, "void": True,
                      "voidReason": f'health gate failed: {outcome.get("reason") or outcome["verdict"]}'
                                    + (f" — {detail[0]}" if detail else ""),
                      "artefact": artefact, "criteria": criteria["source"], "results": [],
                      "groups": [], "counts": {v: 0 for v in VERDICTS},
                      "adjudications": {"applied": [], "refused": []}}
            write(report)
            print_report(report, {})
            return EXIT_VOID

    results = []
    for criterion in criteria["criteria"]:
        outcome = run_check(criterion, str(base_dir), artefact)
        if outcome["verdict"] not in VERDICTS:
            raise ConfigError(f'criterion {criterion["id"]}: the check returned verdict '
                              f'{outcome["verdict"]!r}; expected one of {", ".join(VERDICTS)}')
        read = (outcome.get("read") or "").strip()
        result = {"id": criterion["id"], "group": criterion["group"], "weight": criterion["weight"],
                  "verdict": outcome["verdict"], "read": read, "reason": outcome.get("reason"),
                  "ask": outcome.get("ask"), "command": outcome.get("command"),
                  "durationMs": outcome.get("durationMs")}
        if result["verdict"] == "pass" and not read:
            result["verdict"] = "fail"
            result["reason"] = ("pass refused: the check produced no read, and a verdict without "
                                "a read is not evidence")
        results.append(result)

    ledger = load_adjudications(args.adjudications, criteria_path)
    adjudications = apply_adjudications(results, ledger["entries"])
    scored = score(criteria["groups"], results)
    report = {"tool": TOOL, "version": 1, "product": criteria["product"],
              "generatedAt": generated_at, "void": False, "artefact": artefact,
              "criteria": criteria["source"],
              "adjudications": {"source": ledger["source"], **adjudications},
              "results": results, "groups": scored["rows"],
              "overall": {"score": scored["score"], "outOf": scored["outOf"],
                          "formula": scored["formula"]},
              "counts": counts(results)}
    write(report)
    print_report(report, by_id)

    if report["counts"]["fail"] > 0:
        return EXIT_FAILED
    if args.strict and report["counts"]["pass"] != len(results):
        return EXIT_FAILED
    return EXIT_OK


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except ConfigError as error:
        print(f"{TOOL}: {error}", file=sys.stderr)
        sys.exit(EXIT_CONFIG)
