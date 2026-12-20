"""`realm` — the developer entry point over the pinned local workflow.

Thirteen commands, one job each: scaffold a project, list the application patterns,
say what is missing, run the local node, assert on a real chain, replay a recorded
failure, wait on a job, check a capsule manifest before anyone runs it, build and
check the envelope for one invocation, run that invocation in an isolated local
process, select one value out of JSON bytes, grade your own project against a rubric
you wrote first, and publish the project's packages to a chain that already exists.

Nothing here holds a key of yours: the deploy signs with the keybase `realm init`
generated, never prints key material, and refuses to run on mainnet unless the
environment says so.
"""

import argparse
import json
import re
import os
import pathlib
import shutil
import signal
import socket
import subprocess
import sys
import time

from . import VERSION, capsule, chain, deploy, evalharness, patterns, project, toolchain
from . import envelope as envelopes
from . import pod, projection

# The npm launcher sets this so a published `claimwright` command does not present itself as
# `realm`. Direct use of the checkout keeps the historical name in every message and read.
PROG = os.environ.get("REALM_PROG", "realm")

TEMPLATES = pathlib.Path(__file__).resolve().parent / "templates"
REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent


def emit(data, as_json):
    if as_json:
        print(json.dumps(data, indent=2, sort_keys=True))
        return
    for line in data.get("lines", []):
        print(line)


def port_free(host, port):
    with socket.socket() as sock:
        return sock.connect_ex((host, port)) != 0


# ----------------------------------------------------------------------------------- init

def project_files(directory):
    return sorted(path for path in directory.rglob("*")
                  if path.is_file() and ".realm" not in path.parts)


def render_template(text, values):
    for key, value in values.items():
        text = text.replace(key, value)
    return text


def gno_identifier(text):
    """A directory name is not a Gno identifier: `project-b` cannot be a package.

    The package name and the last element of its path must match exactly, so both
    are derived from this one function rather than from the directory name.
    """
    ident = re.sub(r"[^a-z0-9_]+", "_", text.strip().lower()).strip("_")
    if not ident:
        ident = "realm"
    if ident[0].isdigit():
        ident = "r_" + ident
    return ident


def cmd_init(args):
    directory = pathlib.Path(args.directory).resolve()
    name = gno_identifier(args.name or directory.name)
    account = gno_identifier(args.account or name)
    package = args.package or f"gno.land/r/{account}/{name}"
    element = package.rstrip("/").rsplit("/", 1)[-1]
    if element != gno_identifier(element):
        print(f"{package}: the last path element must be a Gno identifier, "
              f"for example {gno_identifier(element)}", file=sys.stderr)
        return 2

    if not toolchain.ready():
        if args.provision:
            toolchain.provision()
        else:
            print(f"toolchain is not provisioned; run: {PROG} doctor --provision", file=sys.stderr)
            return 3
    if directory.exists() and any(directory.iterdir()):
        print(f"{directory} is not empty", file=sys.stderr)
        return 1

    pattern = patterns.get(args.pattern)
    if pattern is None:
        known = ", ".join(patterns.PATTERNS)
        print(f"unknown pattern {args.pattern!r}; known patterns: {known}", file=sys.stderr)
        return 2
    values = {"__PACKAGE__": package, "__NAME__": name, "__ACCOUNT__": account,
              "__PKGNAME__": element, **patterns.values(pattern)}
    for source in project_files(TEMPLATES / "agreement"):
        relative = source.relative_to(TEMPLATES / "agreement")
        # A .tmpl suffix keeps the module file out of a workspace scan until a project is made:
        # gnodev walks every gnomod.toml under a workspace root, and this one holds a
        # __PACKAGE__ placeholder that is not a package path yet.
        if relative.name.endswith(".tmpl"):
            relative = relative.with_name(relative.name[: -len(".tmpl")])
        target = directory / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        text = source.read_text()
        target.write_text(render_template(text, values))
        if target.suffix == ".sh" or source.name in ("worker.py", "chain.py"):
            target.chmod(0o755)

    keybase = directory / project.KEYBASE
    keybase.mkdir(parents=True, mode=0o700)
    keybase.chmod(0o700)
    password = chain.new_password()
    password_path = directory / project.PASSWORD
    password_path.write_text(password + "\n")
    password_path.chmod(0o600)

    identities = {}
    for name_of_key in ("requester", "worker", "outsider"):
        words = chain.mnemonic()
        chain.add_key(keybase, name_of_key, words, password)
    for name_of_key, address in chain.addresses(keybase).items():
        identities[name_of_key] = address
    missing = [key for key in ("requester", "worker", "outsider") if key not in identities]
    if missing:
        print("could not create identities: " + ", ".join(missing), file=sys.stderr)
        return 1

    project.save(directory, {
        "toolkit": VERSION,
        "name": name,
        "package": package,
        "created": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "identities": identities,
        "window_key": "starter-1",
    })
    gitignore = directory / ".gitignore"
    gitignore.write_text(".realm/\n__pycache__/\n")

    lines = [
        f"created {name} in {directory}",
        f"package   {package}",
        "identities " + ", ".join(f"{key}={value}" for key, value in sorted(identities.items())),
        f"keybase   {keybase} ({project.mode_of(keybase)})",
        "the mnemonics were generated, used, and discarded; nothing printed them",
        "",
        "next:",
        "  cd " + str(directory),
        f"  {PROG} test",
        f"  {PROG} dev",
    ]
    emit({"ok": True, "directory": str(directory), "package": package,
          "identities": identities, "lines": lines}, args.json)
    return 0


# --------------------------------------------------------------------------------- deploy

def cmd_deploy(args):
    try:
        root = pathlib.Path(args.dir).resolve() if args.dir else project.find()
        if root is None:
            print(f"no project here; run from a `{PROG} init` directory or pass --dir", file=sys.stderr)
            return 2
        # None when the flag is absent (use the workspace), [] when it is present and empty
        # (publish no libraries, because they are already on chain under this namespace).
        libs = None if args.libs is None else [n.strip() for n in args.libs.split(",") if n.strip()]
        result = deploy.run(root, args.network, key=args.key, libs=libs,
                            broadcast=args.broadcast, timeout=args.timeout, keep=args.keep,
                            as_declared=args.as_declared)
    except (deploy.DeployError, chain.ChainError) as exc:
        print("deploy:", exc, file=sys.stderr)
        return 1

    net = deploy.NETWORKS[args.network]
    prices = result["estimate"]
    lines = [
        f"network  {net['chainid']} at {net['remote']} ({net['note']})",
        f"package  {result['package']}",
        f"namespace {result['namespace_note']}",
        "signer   " + ", ".join(f"{key} {value}" for key, value in result["signer"].items()),
    ]
    for index, step in enumerate(result["steps"], 1):
        lines.append(f"STEP {index}/{len(result['steps'])}  {step['pkgpath']}  "
                     f"({step['files']} files, {step['bytes']} bytes)")
    lines.append(f"estimate {prices['total']}ugnot = {prices['gnot']:.3f} GNOT "
                 f"({prices['storage']} storage deposit + {prices['fees']} fees)")
    if not args.broadcast:
        lines += ["", "nothing is signed without --broadcast; the transactions would be:"]
        lines += ["  " + line for line in result["commands"]]
        lines.append(f"then: gnokey query vm/qrender -remote {net['remote']} "
                     f"-data \"{result['package']}:\"")
    else:
        for transaction in result["transactions"]:
            lines.append(f"tx {transaction['pkgpath']} height {transaction['height']} "
                         f"hash {transaction['hash']} "
                         f"{'answered a read' if transaction['deployed'] else 'did not answer'}")
        lines.append(f"record {result['record']}")
    emit({"ok": True, **result, "lines": lines}, args.json)
    return 0


# --------------------------------------------------------------------------------- doctor

def cmd_patterns(args):
    """List the catalogue, or show one pattern's clause and the decisions it leaves open."""
    wanted = list(args.args)
    if wanted and wanted[0] == "show":
        wanted = wanted[1:]
    if not wanted:
        print(patterns.render_list(), end="")
        return 0
    if len(wanted) > 1:
        print(f"usage: {PROG} patterns [show] <key>", file=sys.stderr)
        return 2
    pattern = patterns.get(wanted[0])
    if pattern is None:
        known = ", ".join(patterns.PATTERNS)
        print(f"unknown pattern {wanted[0]!r}; known patterns: {known}", file=sys.stderr)
        return 2
    print(patterns.render_show(pattern), end="")
    return 0


def cmd_doctor(args):
    checks = []

    def add(name, ok, detail, remedy=""):
        checks.append({"check": name, "ok": bool(ok), "detail": detail, "remedy": remedy})

    version = ".".join(str(part) for part in sys.version_info[:3])
    add("python", sys.version_info >= (3, 10), version, "install Python 3.10 or newer")

    host_problem = toolchain.unsupported_host()
    if host_problem:
        add("host platform", False, host_problem, "run the toolkit on linux/amd64")
    elif not toolchain.ready():
        if args.provision:
            toolchain.provision()
        else:
            add("toolchain", False, f"not provisioned at {toolchain.root()}",
                f"run: {PROG} doctor --provision")
    if not host_problem and toolchain.ready():
        for name, status, actual in toolchain.state():
            add(name, status == "ok", actual or status,
                "" if status == "ok" else f"run: {PROG} doctor --provision")
        add("gno version", True, toolchain.version("gno"))

    root = None
    try:
        root = project.find(args.dir)
    except project.ProjectError as error:
        add("project", False, str(error), f"run: {PROG} init <dir>")
    if root:
        manifest = project.load(root)
        add("project", True, f"{root} ({manifest['package']})")
        keybase = project.keybase(root)
        if keybase.is_dir():
            mode = project.mode_of(keybase)
            add("keybase mode", mode == "0o700", f"{keybase} {mode}",
                "" if mode == "0o700" else f"chmod 700 {keybase}")
        else:
            add("keybase", False, f"missing {keybase}", f"run: {PROG} init <dir>")
    add("port free", port_free("127.0.0.1", int(chain.RPC.split(":")[1])),
        f"{chain.RPC}", "stop the process using it, or pass a different port")
    add("chain identity", True, chain.CHAIN_ID + " (disposable local node)")

    failed = [check for check in checks if not check["ok"]]
    cannot_observe = any(check["check"] == "toolchain" and not check["ok"] for check in checks)
    lines = [f"{PROG} {VERSION} doctor", ""]
    for check in checks:
        state = "ok  " if check["ok"] else "FAIL"
        lines.append(f"{state} {check['check']:<15} {check['detail']}")
        if check["remedy"] and not check["ok"]:
            lines.append(f"     {check['remedy']}")
    lines.append("")
    lines.append("this command broadcasts nothing and prints no key material")
    emit({"ok": not failed, "checks": checks, "lines": lines}, args.json)
    return 3 if cannot_observe else (0 if not failed else 1)


# ---------------------------------------------------------------------------------- capsule

def cmd_capsule(args):
    if args.capsule_command != "validate":
        print("unknown capsule command", file=sys.stderr)
        return 2
    try:
        manifest = capsule.load(args.manifest)
    except (OSError, json.JSONDecodeError) as error:
        print(json.dumps({"ok": False, "problems": [str(error)]}))
        return 1
    problems = capsule.validate(manifest)
    if problems:
        print(json.dumps({"ok": False, "manifest": args.manifest, "problems": problems}, indent=2))
        return 1
    capabilities = manifest.get("capabilities", {})
    asked_for = sorted(name for name, value in capabilities.items() if value)
    declined = sorted(name for name, value in capabilities.items() if not value)
    print(json.dumps({"ok": True, "manifest": args.manifest,
                      "capabilities": {"asked_for": asked_for, "declined": declined},
                      "fixtures": manifest.get("fixtures", {}),
                      "note": "a valid manifest is not an authorization: nothing was installed or run"},
                     indent=2))
    return 0


def cmd_verify(args):
    """Print the three digests that name a capsule, a run, and the policy it ran under.

    Only the first is a fact about a file. The second is a fact about one invocation, and it only
    means something because the envelope is canonical. The third is a fact about the model limits,
    and the realm does not record it: `realm treasury propose-from-capsule` records the manifest and
    the envelope, and this read is where a person checks the policy the chain declined to assert.
    """
    def load(path):
        try:
            raw = pathlib.Path(path).read_bytes()
            return raw, json.loads(raw)
        except (OSError, json.JSONDecodeError) as error:
            return None, error

    manifest_bytes, manifest = load(args.capsule)
    if manifest_bytes is None:
        print(json.dumps({"ok": False, "problems": [str(manifest)]}, indent=2))
        return 1
    manifest_digest = envelopes.digest_bytes(manifest_bytes)
    report = {
        "ok": True,
        "capsule": args.capsule,
        "digests": {
            "manifest": manifest_digest,
            "envelope": None,
            "policy": capsule.policy_digest(manifest),
        },
        "binds": {
            "manifest": "the file the capsule is: what may run",
            "envelope": "one invocation: what was asked, by whom, under which grant, until when",
            "policy": "the model limits that invocation ran inside",
        },
        "recorded_on_chain": ["manifest", "envelope"],
        "not_recorded_on_chain": ["policy"],
        "note": "the realm can verify none of these: they are provenance a reader checks, not "
                "authority the chain enforces",
    }
    if args.envelope:
        envelope_bytes, envelope = load(args.envelope)
        if envelope_bytes is None:
            print(json.dumps({"ok": False, "problems": [str(envelope)]}, indent=2))
            return 1
        report["digests"]["envelope"] = envelopes.envelope_digest(envelope)
        problems = envelopes.validate(envelope, capsule=manifest, capsule_digest=manifest_digest)
        if problems:
            report["ok"] = False
            report["problems"] = problems
    print(json.dumps(report, indent=2))
    return 0 if report["ok"] else 1


# ------------------------------------------------------------------------------------- test

def toolkit_pythonpath():
    return str(REPO_ROOT) + (os.pathsep + os.environ["PYTHONPATH"]
                             if os.environ.get("PYTHONPATH") else "")


def run_step(root, name, command):
    started = time.monotonic()
    completed = subprocess.run(command, cwd=str(root), capture_output=True, text=True,
                               env={**toolchain.env(), "REALM_HOME": str(toolchain.home()),
                                    "PYTHONPATH": toolkit_pythonpath()})
    return {
        "name": name,
        "command": command,
        "exit": completed.returncode,
        "ok": completed.returncode == 0,
        "seconds": round(time.monotonic() - started, 2),
        "output": chain.redact((completed.stdout + completed.stderr).strip()),
    }


def read_cases(text):
    """Parse `CASE <name> PASS|FAIL: <read>` lines out of the chain step's output."""
    cases = []
    for line in (text or "").splitlines():
        match = re.match(r"CASE (\S+) (PASS|FAIL): (.*)", line.strip())
        if match:
            cases.append({"name": match.group(1), "ok": match.group(2) == "PASS",
                          "read": match.group(3)})
    return cases


def cmd_test(args):
    root = project.find(args.dir)
    manifest = project.load(root)
    gno = str(toolchain.root() / "gno_linux_amd64")
    source = str(toolchain.source())
    steps = [
        ("format", [gno, "fmt", "-diff", "."]),
        ("lint", [gno, "lint", "-root-dir", source, "."]),
        ("unit", [gno, "test", "-root-dir", source, "."]),
        ("chain", [sys.executable, str(root / "tests" / "chain.py")]),
    ]
    results = []
    for index, (name, command) in enumerate(steps):
        result = run_step(root, name, command)
        results.append(result)
        if not args.json:
            print(f"GATE {name:<7} {'PASS' if result['ok'] else 'FAIL'} "
                  f"(exit {result['exit']}, {result['seconds']}s)")
        if not result["ok"]:
            bundle = project.write_bundle(root, result)
            for skipped, (later, _) in enumerate(steps[index + 1:], start=index + 1):
                results.append({"name": later, "command": [], "exit": None, "ok": False,
                                "skipped": True, "seconds": 0.0, "output": ""})
            if not args.json:
                print("first failure, so the remaining steps were not run:")
                for line in result["output"].splitlines()[-15:]:
                    print("  " + line)
                print(f"replay bundle: {bundle}")
            break

    steps_ok = all(result["ok"] for result in results)
    record = {
        "toolkit": VERSION,
        "project": manifest["name"],
        "package": manifest["package"],
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "toolchain": toolchain.summary(),
        "source": project.digests(root),
        "git_commit": project.git_commit(root),
        "keybase": str(project.keybase(root)),
        "steps": [{"name": step["name"], "exit": step["exit"], "ok": step["ok"],
                   "skipped": step.get("skipped", False), "seconds": step["seconds"],
                   "cases": read_cases(step.get("output"))}
                  for step in results],
        "gates": f"{sum(step['ok'] for step in results)}/{len(results)}",
    }
    path = project.write_record(root, record)

    if args.json:
        print(json.dumps({"ok": steps_ok, "record": str(path), "gates": record["gates"],
                          "steps": record["steps"]}, indent=2))
    else:
        print(f"GATES {record['gates']}")
        print(f"keybase {record['keybase']}")
        print(f"build record: {path}")
        if not record["git_commit"]:
            print("note: this project is not a git repository, so the record names no commit")
    return 0 if steps_ok else 1


# ----------------------------------------------------------------------------------- replay

def cmd_replay(args):
    root = project.find(args.dir)
    bundle_path = project.latest_bundle(root) if args.bundle in (None, "last") \
        else pathlib.Path(args.bundle).resolve()
    bundle = json.loads(pathlib.Path(bundle_path).read_text())
    current = project.digests(root)
    changed = [path for path, digest in bundle.get("source", {}).items()
               if current.get(path) != digest]
    if changed:
        print(json.dumps({"replayed": str(bundle_path), "outcome": "refused",
                          "reason": "sources changed since the bundle was written",
                          "changed": changed}, indent=2))
        return 3
    result = run_step(root, bundle["name"], bundle["command"])
    same = result["exit"] == bundle["exit"]
    print(json.dumps({"replayed": str(bundle_path), "step": bundle["name"],
                      "recorded_exit": bundle["exit"], "exit": result["exit"],
                      "reproduced": same}, indent=2))
    return 0 if same else 1


# -------------------------------------------------------------------------------------- dev

def cmd_dev(args):
    root = project.find(args.dir)
    manifest = project.load(root)
    # --check answers with one JSON object, so the node's startup log stays out of
    # the way; an interactive run streams it, redacted, because that is the point.
    node = chain.Node(root, project.keybase(root), rpc=args.rpc, web=True,
                      web_listener=args.web, echo=not args.check)
    node.start()
    try:
        node.wait_ready(timeout=args.timeout)
        info = {"ok": True, "chain_id": chain.CHAIN_ID, "rpc": "http://" + args.rpc,
                "gnoweb": "http://" + args.web + "/r/" + manifest["package"].split("gno.land/r/")[1],
                "keybase": str(project.keybase(root)), "package": manifest["package"]}
        print(json.dumps(info, indent=2), flush=True)
        if args.check:
            return 0
        print("the local node is running; Ctrl-C stops it and the state is discarded", flush=True)
        while node.process.poll() is None:
            time.sleep(0.2)
        return 1
    except KeyboardInterrupt:
        print("stopping", flush=True)
        return 0
    finally:
        node.stop()


# -------------------------------------------------------------------------------- job await

def cmd_job(args):
    if args.job_command != "await":
        print("unknown job command", file=sys.stderr)
        return 2
    root = project.find(args.dir)
    manifest = project.load(root)
    keybase = project.keybase(root)
    deadline = time.monotonic() + args.timeout
    seen = []
    while True:
        try:
            state = chain.render(keybase, manifest["package"], args.id)
        except chain.ChainError as error:
            print(json.dumps({"ok": False, "id": args.id, "outcome": "read_error",
                              "error": str(error).splitlines()[-1] if str(error) else ""},
                             indent=2))
            return 1
        current = state.get("state", "")
        if not current:
            # Render answers "not found" for an id the realm has never issued, and an
            # empty state means exactly that: there is nothing to wait for.
            print(json.dumps({"ok": False, "id": args.id, "outcome": "read_error",
                              "error": f"the realm has no job {args.id}"}, indent=2))
            return 1
        if not seen or seen[-1] != current:
            seen.append(current)
            if not args.json:
                print(f"job {args.id}: {current}", flush=True)
        if current in ("accepted", "rejected"):
            print(json.dumps({"ok": True, "id": args.id, "state": current,
                              "observed": state.get("observed"), "seen": seen,
                              "keybase": str(keybase)}, indent=2))
            return 0
        if time.monotonic() >= deadline:
            print(json.dumps({"ok": False, "id": args.id, "outcome": "client_timeout",
                              "state": current, "seen": seen, "keybase": str(keybase),
                              "note": "a client timeout is not realm expiry: the job is still "
                                      "pending on chain and can be fulfilled later"},
                             indent=2))
            return 2
        time.sleep(0.4)


def cmd_eval(args):
    # Bare `realm eval` runs the rubric here; `init` and `run` are real subcommands so that
    # flags may come before or after the directory without argparse reordering anything.
    mode = getattr(args, "eval_command", None) or "run"
    root = pathlib.Path(getattr(args, "directory", None) or ".").expanduser().resolve()
    try:
        if mode == "init":
            written = evalharness.scaffold(root, force=args.force)
            if args.json:
                print(json.dumps({"ok": True, "criteria": written["criteria"],
                                  "criteria_md": written["criteria_md"]}, indent=2))
            else:
                print(f"rubric    {written['criteria']}")
                print(f"criteria  {written['criteria_md']}")
                print(f"next      {PROG} eval    # an empty project scores 0.00, and says so")
            return 0
        record, code = evalharness.run(root, strict=args.strict, timeout=args.timeout,
                                       out=sys.stderr if args.json else sys.stdout)
    except evalharness.EvalError as error:
        print(str(error), file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(record, indent=2))
    return code


def cmd_project(args):
    try:
        raw = pathlib.Path(args.file).read_bytes()
    except OSError as error:
        print(f"cannot read {args.file}: {error}", file=sys.stderr)
        return 2
    record = projection.projection(raw, args.path)
    if args.json:
        print(json.dumps(record, indent=2, sort_keys=True))
    else:
        print(f"outcome  {record['outcome']}")
        print(f"input    {record['input_digest']}")
        if "value_canonical" in record:
            print(f"value    {record['value_canonical']}")
            print(f"digest   {record['value_digest']}")
        if "reason" in record:
            print(f"reason   {record['reason']}")
        print("note     a reproducible projection proves what these bytes say, not that "
              "they are true")
    return projection.EXIT_CODES[record["outcome"]]


def cmd_envelope(args):
    try:
        if args.envelope_command == "new":
            capsule_path = pathlib.Path(args.capsule)
            capsule_bytes = capsule_path.read_bytes()
            manifest = json.loads(capsule_bytes)
            deadline = args.deadline
            if not deadline:
                from datetime import datetime, timedelta, timezone
                until = datetime.now(timezone.utc) + timedelta(minutes=args.minutes)
                deadline = until.strftime("%Y-%m-%dT%H:%M:%SZ")
            envelope = envelopes.new(
                chain=args.chain, realm=args.realm, job=args.job,
                capsule_digest=envelopes.digest_bytes(capsule_bytes),
                input_digest=envelopes.file_digest(args.input),
                requester=args.requester, action=args.action, grant=args.grant,
                deadline=deadline, attempt=args.attempt,
                budget_seconds=args.budget_seconds, budget_bytes=args.budget_bytes,
                producer=args.producer, capsule=manifest,
                capsule_digest_for_check=envelopes.digest_bytes(capsule_bytes),
            )
            target = pathlib.Path(args.out)
            target.write_bytes(envelopes.canonical(envelope))
            if args.json:
                print(json.dumps({"ok": True, "out": str(target),
                                  "digest": envelopes.envelope_digest(envelope),
                                  "deadline": deadline}, indent=2))
            else:
                print(f"envelope  {target}")
                print(f"digest    {envelopes.envelope_digest(envelope)}")
                print(f"deadline  {deadline}")
            return 0
        if args.envelope_command == "validate":
            envelope = envelopes.load(args.envelope)
            capsule = None
            capsule_digest = None
            if args.capsule:
                capsule_bytes = pathlib.Path(args.capsule).read_bytes()
                capsule = json.loads(capsule_bytes)
                capsule_digest = envelopes.digest_bytes(capsule_bytes)
            problems = envelopes.validate(envelope, capsule=capsule,
                                          capsule_digest=capsule_digest)
            if args.binding:
                problems += envelopes.validate_binding(args.envelope, args.binding, args.result)
            if problems:
                print("refused:", file=sys.stderr)
                for problem in problems:
                    print(f"  {problem}", file=sys.stderr)
                return 2
            print(f"ok        {envelopes.envelope_digest(envelope)}")
            print("note      a valid envelope records what was asked, not that the grant is "
                  "active or the result correct")
            return 0
        if args.envelope_command == "bind":
            binding = envelopes.bind(args.envelope, args.result, args.producer,
                                      args.evidence)
            target = pathlib.Path(args.out)
            target.write_text(json.dumps(binding, indent=2) + "\n")
            print(f"binding   {target}")
            print(f"envelope  {binding['envelope_digest']}")
            print(f"result    {binding['result_digest']}")
            return 0
    except FileNotFoundError as error:
        print(f"missing file: {error.filename}", file=sys.stderr)
        return 2
    except (envelopes.EnvelopeError, json.JSONDecodeError) as error:
        print(str(error), file=sys.stderr)
        return 2
    print("unknown envelope command", file=sys.stderr)
    return 2


def cmd_pod(args):
    try:
        result = pod.run(args.envelope, args.capsule, out_dir=args.out,
                         mode=getattr(args, "mode", pod.MODE),
                         worker=args.worker, producer=args.producer)
    except pod.PodError as error:
        print(str(error), file=sys.stderr)
        return 2
    except FileNotFoundError as error:
        print(f"missing file: {error.filename}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print(f"pod       {result['mode']}")
        print(f"envelope  {result['envelope_digest']}")
        print(f"verdict   {result['verdict']} ({result['reason']})")
        print(f"evidence  {result['evidence_digest']} · {result['duration_seconds']}s · "
              f"{result['peak_rss_kb']} kB peak")
        for denial in result.get("tools", {}).get("denials", []):
            print(f"denied    {denial['tool']} — {denial['rule']}")
        for layer in result["isolation"]["not_enforced"]:
            print(f"not enforced  {layer}")
        print(f"record    {pathlib.Path(args.out or 'podrun') / 'pod-result.json'}")
    # A refusal is its own exit code, the same one a worker uses to refuse: a script that treats
    # "1" as "retry" must not retry a refusal.
    return {"pass": 0, "fail": 1, "blocked": 3, "refused": 3}.get(result["verdict"], 1)


# -------------------------------------------------------------------------------------- main

def build_parser():
    parser = argparse.ArgumentParser(prog=PROG, description=__doc__.splitlines()[0])
    parser.add_argument("--version", action="version", version=f"{PROG} {VERSION}")
    commands = parser.add_subparsers(dest="command", required=True)

    init = commands.add_parser("init", help="scaffold a project, its capsule and its test keys")
    init.add_argument("directory")
    init.add_argument("--name")
    init.add_argument("--account")
    init.add_argument("--package")
    init.add_argument("--pattern", default="agreement",
                      help=f"application pattern to scaffold ({PROG} patterns lists them)")
    init.add_argument("--provision", action="store_true", help="download the pinned toolchain")
    init.add_argument("--json", action="store_true")
    init.set_defaults(func=cmd_init)

    catalog = commands.add_parser("patterns", help="list the application patterns")
    catalog.add_argument("args", nargs="*", metavar="show|key",
                         help="no argument lists the catalogue; `show <key>` or a bare key shows one")
    catalog.set_defaults(func=cmd_patterns)

    publish = commands.add_parser(
        "deploy", help="publish the project's packages to a chain; signs nothing without --broadcast")
    publish.add_argument("--dir")
    publish.add_argument("--network", choices=sorted(deploy.NETWORKS), default="onyx")
    publish.add_argument("--key", default="requester")
    publish.add_argument("--libs", help="comma-separated libraries to publish; the default is the project's "
                                         "workspace, and an empty string publishes none (they are already on chain)")
    publish.add_argument("--broadcast", action="store_true",
                         help="send the transactions; without it the plan and its price are printed")
    publish.add_argument("--as-declared", action="store_true",
                         help="publish at the project's declared path; its namespace must already be registered")
    publish.add_argument("--timeout", type=float, default=90.0,
                         help="seconds to wait for each package to answer a read")
    publish.add_argument("--keep", action="store_true", help="keep the staged package directories")
    publish.add_argument("--json", action="store_true")
    publish.set_defaults(func=cmd_deploy)

    doctor = commands.add_parser("doctor", help="report the environment; broadcast nothing")
    doctor.add_argument("--dir")
    doctor.add_argument("--provision", action="store_true")
    doctor.add_argument("--json", action="store_true")
    doctor.set_defaults(func=cmd_doctor)

    dev = commands.add_parser("dev", help="start the local node and gnoweb")
    dev.add_argument("--dir")
    dev.add_argument("--rpc", default=chain.RPC)
    dev.add_argument("--web", default=chain.WEB)
    dev.add_argument("--timeout", type=int, default=45)
    dev.add_argument("--check", action="store_true", help="start, report readiness, stop")
    dev.set_defaults(func=cmd_dev)

    test = commands.add_parser("test", help="format, lint, unit tests, chain assertions")
    test.add_argument("--dir")
    test.add_argument("--json", action="store_true")
    test.set_defaults(func=cmd_test)

    replay = commands.add_parser("replay", help="re-run a recorded failure bundle")
    replay.add_argument("bundle", nargs="?", default="last")
    replay.add_argument("--dir")
    replay.set_defaults(func=cmd_replay)

    job = commands.add_parser("job", help="watch a committed job")
    job_commands = job.add_subparsers(dest="job_command", required=True)
    await_job = job_commands.add_parser("await", help="poll until a terminal state")
    await_job.add_argument("--id", required=True)
    await_job.add_argument("--timeout", type=float, default=60)
    await_job.add_argument("--dir")
    await_job.add_argument("--json", action="store_true")
    await_job.set_defaults(func=cmd_job)

    eval_flags = argparse.ArgumentParser(add_help=False)
    eval_flags.add_argument("--strict", action="store_true",
                            help="a needs-human criterion also exits 1")
    eval_flags.add_argument("--timeout", type=float, default=evalharness.DEFAULT_TIMEOUT,
                            help="per-check timeout in seconds")
    eval_flags.add_argument("--json", action="store_true")

    evaluate = commands.add_parser("eval", parents=[eval_flags],
                                   help="scaffold and run a rubric for this project")
    eval_commands = evaluate.add_subparsers(dest="eval_command")
    eval_init = eval_commands.add_parser("init", parents=[eval_flags],
                                         help="write the rubric; a project scores 0.00 until it earns more")
    eval_init.add_argument("directory", nargs="?", default=".")
    eval_init.add_argument("--force", action="store_true", help="overwrite an existing rubric")
    eval_init.set_defaults(func=cmd_eval)
    eval_run = eval_commands.add_parser("run", parents=[eval_flags], help="run the rubric")
    eval_run.add_argument("directory", nargs="?", default=".")
    eval_run.set_defaults(func=cmd_eval)
    evaluate.set_defaults(func=cmd_eval)

    project_parser = commands.add_parser(
        "project", help="select one value from JSON bytes, deterministically and within bounds")
    project_parser.add_argument("file")
    project_parser.add_argument("--path", required=True,
                                help="$.member[index], for example: $.observations[0].value")
    project_parser.add_argument("--json", action="store_true")
    project_parser.set_defaults(func=cmd_project)

    envelope_parser = commands.add_parser("envelope", help="build, check or bind a Job Envelope")
    envelope_commands = envelope_parser.add_subparsers(dest="envelope_command", required=True)

    envelope_new = envelope_commands.add_parser("new", help="write the envelope for one invocation")
    envelope_new.add_argument("--capsule", required=True)
    envelope_new.add_argument("--input", required=True, help="the input bytes this run was asked about")
    envelope_new.add_argument("--job", required=True)
    envelope_new.add_argument("--realm", required=True)
    envelope_new.add_argument("--chain", default="local")
    envelope_new.add_argument("--requester", required=True)
    envelope_new.add_argument("--action", default="Fulfill")
    envelope_new.add_argument("--grant", required=True, help="a reference to the grant, never the grant")
    envelope_new.add_argument("--deadline", help="RFC 3339; defaults to now + --minutes")
    envelope_new.add_argument("--minutes", type=int, default=60)
    envelope_new.add_argument("--attempt", type=int, default=1)
    envelope_new.add_argument("--budget-seconds", type=float, default=60.0)
    envelope_new.add_argument("--budget-bytes", type=int, default=65536)
    envelope_new.add_argument("--producer")
    envelope_new.add_argument("--out", default="envelope.json")
    envelope_new.add_argument("--json", action="store_true")
    envelope_new.set_defaults(func=cmd_envelope)

    envelope_validate = envelope_commands.add_parser("validate", help="check an envelope, optionally against its capsule")
    envelope_validate.add_argument("envelope")
    envelope_validate.add_argument("--capsule")
    envelope_validate.add_argument("--binding", help="also check a binding against these bytes")
    envelope_validate.add_argument("--result")
    envelope_validate.set_defaults(func=cmd_envelope)

    envelope_bind = envelope_commands.add_parser("bind", help="bind a result to the invocation that produced it")
    envelope_bind.add_argument("envelope")
    envelope_bind.add_argument("result")
    envelope_bind.add_argument("--producer", required=True)
    envelope_bind.add_argument("--evidence")
    envelope_bind.add_argument("--out", default="binding.json")
    envelope_bind.set_defaults(func=cmd_envelope)

    pod_parser = commands.add_parser("pod", help="run one invocation in an isolated local process")
    pod_commands = pod_parser.add_subparsers(dest="pod_command", required=True)
    pod_run = pod_commands.add_parser("run", help="run the capsule's entry point under an envelope")
    pod_run.add_argument("--envelope", required=True)
    pod_run.add_argument("--capsule", required=True)
    pod_run.add_argument("--out", default="podrun")
    pod_run.add_argument("--worker", help="override the capsule's entry point")
    pod_run.add_argument("--producer")
    pod_run.add_argument("--mode", default=pod.MODE, choices=pod.MODES,
                         help="local-process (default) or container")
    pod_run.add_argument("--json", action="store_true")
    pod_run.set_defaults(func=cmd_pod)

    capsule_parser = commands.add_parser("capsule", help="check an Agent Capsule manifest")
    capsule_commands = capsule_parser.add_subparsers(dest="capsule_command", required=True)
    validate = capsule_commands.add_parser("validate", help="validate a manifest")
    validate.add_argument("manifest")
    validate.set_defaults(func=cmd_capsule)

    verify = commands.add_parser(
        "verify", help="print the digests that name a capsule, a run and the policy it ran under")
    verify.add_argument("--capsule", required=True, help="the Agent Capsule manifest")
    verify.add_argument("--envelope", help="the Job Envelope for one invocation, if one exists")
    verify.set_defaults(func=cmd_verify)
    return parser


def main(argv=None):
    # A SIGTERM (or a closed terminal) must run the cleanup in `dev`, otherwise the
    # node outlives the command and keeps the port.
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except (project.ProjectError, chain.ChainError, toolchain.ToolchainError) as error:
        print(str(error), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
