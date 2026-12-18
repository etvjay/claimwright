#!/usr/bin/env python3
"""Generate the proof surface from the collected reads.

The page cannot say more than the report: it refuses to write when any criterion
failed, or when more than the one expected block (CL5, the lab record a cloner
does not receive) is outstanding. Every number on the page is read out of
report.json at build time, so a stale page is a rebuild, not an edit.
"""
import html
import json
import pathlib
import re
import sys

EVAL = pathlib.Path(__file__).resolve().parent
OUT = EVAL.parent / "site" / "index.html"
REPO = "https://github.com/etvjay/claimwright"
EXPECTED_BLOCKS = {"CL5"}

REFUSALS = [
    ("unauthorized-fulfiller-rejected",
     "an address that was never authorized tries to answer; the job stays pending"),
    ("late-result-rejected",
     "a result that arrives after the deadline height is refused, not recorded late"),
    ('"refused": true',
     "the toolkit's own realm answers the same way, and the record shows the state did not move"),
]


def fail(msg):
    sys.stderr.write(f"site: {msg}\n")
    raise SystemExit(1)


def refusal_quote(reads, needle):
    """Find the needle in a collected read, so the page quotes what the chain said."""
    for path in sorted(reads.glob("*.txt")):
        for number, line in enumerate(path.read_text(errors="replace").splitlines(), 1):
            if needle in line:
                return line.strip()[:190], f"reads/{path.name}:{number}"
    return None, None


def deployment():
    """The deployment section, from the committed record rather than from prose.

    Returns (record, html). A repository with no record gets an empty string, so the page keeps
    saying what it said before the deploy existed rather than implying one.
    """
    path = EVAL / "deployments.json"
    if not path.exists():
        return None, ""
    record = json.loads(path.read_text())
    transactions = record.get("transactions") or []
    if record.get("chainid") != "onyx-1" or not transactions:
        fail(f"{path} does not describe a deployment on onyx-1: {record.get('chainid')}")
    heights = ", ".join(str(t["height"]) for t in transactions)
    paths = "".join(f'<li><code>{html.escape(t["pkgpath"])}</code> &middot; height '
                    f'<code>{t["height"]}</code> &middot; tx <code>{html.escape(t["hash"])}</code></li>'
                    for t in transactions)
    libraries = record.get("libraries") or []
    library_rows = "".join(
        f'<li><code>{html.escape(lib["pkgpath"])}</code> &middot; '
        + (f'height <code>{lib["height"]}</code>' if lib.get("height") else "height not captured")
        + f' &mdash; {html.escape(lib.get("note", ""))}</li>'
        for lib in libraries)
    link = f'{record["gnoweb"]}/{record["package"]}'
    jobs = record.get("jobs") or []
    body = f"""
<h2>What is deployed</h2>
<p>On the testnet <code>{record["chainid"]}</code>, in {len(transactions)} <code>addpkg</code>
transactions at heights {heights} &mdash; published by <code>realm deploy</code> from a project
scaffolded from the agreement pattern. It carries the delegation, countersignature and contest
states. It is a template instance, not a product with users, and nothing here is on mainnet.</p>
<p>The libraries it imports were published under the same address earlier, and a Gno package cannot
be replaced, so this instance references them rather than re-adding them:</p>
<ul>{library_rows}</ul>
<ul>{paths}</ul>
<p><a class="quiet" href="{link}">Open the realm on the testnet</a> &mdash; the chain's own view,
rendered by the chain's own gnoweb, not by this page.</p>
"""
    if jobs:
        body += steps_html(jobs[0])
    previous = record.get("previous") or {}
    if previous.get("transactions"):
        old = "".join(f'<li><code>{html.escape(t["pkgpath"])}</code> &middot; height '
                      f'<code>{t["height"]}</code></li>' for t in previous["transactions"])
        body += (f'<h2>The first instance</h2>'
                 f'<p><code>{html.escape(previous["package"])}</code> was published before the pattern '
                 f'gained those states, in {len(previous["transactions"])} transactions:</p>'
                 f'<ul>{old}</ul>'
                 f'<p>It is still on chain and still answers its own view; a package cannot be '
                 f'upgraded, so it does not have <code>Delegate</code>, <code>ApproveReport</code> or '
                 f'<code>Contest</code>. The jobs below ran on that instance.</p>')
        body += "".join(job_html(job) for job in (previous.get("jobs") or []))
    return record, body


def steps_html(job):
    """The one job this instance has run, as the transactions that ran it. Every height and hash
    came from the client that signed the call; the states were read back from the chain."""
    rows = "".join(
        f'<li><code>{html.escape(step["func"])}</code> by <code>{step["by"]}</code> &middot; height '
        f'<code>{step["height"]}</code> &middot; tx <code>{html.escape(step["hash"] or "")}</code></li>'
        for step in job.get("steps") or [])
    return f"""
<h2>The three authorities, exercised on chain</h2>
<p>One job was opened by <code>{job["requester"]}</code> naming <code>{job["fulfiller"]}</code>, and
then run through all three authorities by three different keys. It stands at
<b>{html.escape(job["state"])}</b> with <code>observed={job["observed"]}</code>,
<code>stands={html.escape(job["stands"])}</code>, <code>report={html.escape(job["report"])}</code> and
<code>contest={html.escape(job["contest"])}</code>, which is what the realm reads back:</p>
<ul>{rows}</ul>
<p>The delegate reported and did not decide; the countersignature decided; the contest was dismissed
and the decision stands. Every hash above can be looked up on the chain this page names.</p>
"""


def job_html(job):
    """One job, as the record has it. Nothing here is typed: every field came from the chain or
    from the client that signed the transaction, and a field the record does not carry is left out
    rather than softened into prose."""
    opened = job.get("opened") or {}
    closed = job.get("closed") or {}
    refused = job.get("refused") or {}
    lines = [
        f'<p><b>Job {job["id"]}</b> (<code>{html.escape(job.get("key", ""))}</code>) was opened by '
        f'<code>{job["requester"]}</code> &mdash; an address that is not the deployer\'s &mdash; naming '
        f'<code>{job["fulfiller"]}</code> as the fulfiller, at height <code>{opened.get("height")}</code>.'
        f' It stands at <b>{job["state"]}</b> with the observed value '
        f'<code>{job["observed"]}</code>.</p>'
    ]
    if refused:
        lines.append(f'<p>An attempt to close it from <code>{refused["by"]}</code>, which is not the '
                     f'named fulfiller, was refused by the realm with '
                     f'<code>{html.escape(refused["reason"])}</code>.</p>')
    if closed.get("hash"):
        lines.append(f'<p>The named fulfiller closed it at height <code>{closed["height"]}</code>, '
                     f'tx <code>{html.escape(closed["hash"])}</code>.</p>')
    return "".join(lines)


def guard():
    """The measured effect of one graded line, taken from the read rather than remembered.

    The tiles used to carry a number from the run that first measured it (52 of 89, at a rubric
    of 89 criteria). A page printing last month's measurement is the defect this file exists to
    avoid, so the numbers come from reads/stale.txt and a page without that read does not build.
    """
    path = EVAL / "reads" / "stale.txt"
    if not path.exists():
        fail("reads/stale.txt is missing - the page cannot quote a guard it did not measure")
    text = path.read_text(errors="replace")
    deps = re.search(r"^READ-DEPENDENT (\d+) of (\d+)", text, re.M)
    score = re.search(r"^SCORE ([\d.]+) -> ([\d.]+)$", text, re.M)
    if not deps or not score:
        fail("reads/stale.txt does not carry READ-DEPENDENT and SCORE lines")
    return {"big": f"{deps.group(1)}/{deps.group(2)}", "after": score.group(2)}


def main():
    report = json.loads((EVAL / "report.json").read_text())
    counts = report["counts"]
    blocked = {r["id"] for r in report["results"] if r["verdict"] != "pass"}
    if counts["fail"] or counts["needs-human"] or blocked - EXPECTED_BLOCKS:
        fail(f"report is not clean: {counts}, off-pass {sorted(blocked)}")

    groups = "".join(
        f'<tr><td>{g["group"]}</td><td class="n">{g["weight"]}</td>'
        f'<td class="n">{g["contribution"]:.2f}</td></tr>'
        for g in report["groups"]
    )
    quotes = []
    for needle, gloss in REFUSALS:
        line, where = refusal_quote(EVAL / "reads", needle)
        if not line:
            fail(f"no collected read contains {needle!r} - the page would claim a refusal it cannot show")
        quotes.append(f'<blockquote><code>{html.escape(line)}</code>'
                      f'<span>{gloss} &middot; <code>{where}</code></span></blockquote>')

    artefact = report["artefact"]
    commit = artefact["commit"]
    # The digest is artefact_sha256 in the report's artefact block, not the prose line beside
    # it; that prose names the commit. A regex over the prose spelled a plausible digest that
    # appeared on the page and matched no read.
    digest = artefact.get("sha256", "")
    if not re.fullmatch(r"[0-9a-f]{64}", digest):
        fail(f"the report carries no artefact_sha256: {artefact!r}")
    # An independent witness: the collector stamps the digest into every read header, so the
    # page and the reads cannot disagree without this build failing.
    header = (EVAL / "reads" / "gates.txt").read_text(errors="replace").splitlines()[:3]
    stamped = next((re.search(r"[0-9a-f]{64}", line).group(0)
                    for line in header if line.startswith("# artefact:") and re.search(r"[0-9a-f]{64}", line)), None)
    if stamped != digest:
        fail(f"the report says {digest[:12]} but the collected reads say {str(stamped)[:12]}")
    total = report["overall"]["score"]
    deployed, deployed_html = deployment()
    guard_read = guard()

    page = TEMPLATE
    for key, value in {
        "__SCORE__": f"{total:.2f}",
        "__CRITERIA__": str(sum(1 for c in report["results"])),
        "__PASSED__": str(sum(1 for c in report["results"] if c["verdict"] == "pass")),
        "__GROUPS__": groups,
        "__STALE_BIG__": guard_read["big"],
        "__STALE_AFTER__": guard_read["after"],
        "__DIGEST__": digest,
        "__COMMIT__": commit[:7],
        "__GENERATED__": report["generatedAt"],
        "__QUOTES__": "\n".join(quotes),
        "__DEPLOYED__": deployed_html,
        "__REPO__": REPO,
    }.items():
        page = page.replace(key, value)

    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(page)
    print(f"site: wrote {OUT.relative_to(EVAL.parent)} "
          f"({len(page)} bytes) from {report['criteria']} at {commit[:7]}")


TEMPLATE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Claimwright | Developer toolkit for Gno.land</title>
<meta name="description" content="Reusable smart contract libraries, application starters, and a CLI for building and testing evidence-backed apps on Gno.land.">
<style>
  :root { --ink:#12151a; --mute:#5b6472; --line:#e3e7ee; --bg:#fbfcfe; --accent:#0b5fff; --warn:#8a5a00; --warnbg:#fff8e6; }
  * { box-sizing:border-box; }
  body { margin:0; background:var(--bg); color:var(--ink);
         font:16px/1.55 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,Helvetica,Arial,sans-serif; }
  .wrap { max-width:860px; margin:0 auto; padding:0 20px 64px; }
  .banner { background:var(--warnbg); color:var(--warn); border-bottom:1px solid #f0e0b8;
            font:600 12px/1.4 ui-monospace,SFMono-Regular,Menlo,monospace; letter-spacing:.06em;
            text-transform:uppercase; padding:10px 20px; text-align:center; }
  header { padding:56px 0 8px; }
  .kicker { font:600 12px/1 ui-monospace,Menlo,monospace; letter-spacing:.14em; text-transform:uppercase; color:var(--accent); }
  h1 { font-size:clamp(30px,6vw,50px); line-height:1.05; letter-spacing:-.02em; margin:14px 0 10px; }
  .lede { font-size:clamp(17px,2.4vw,20px); color:#2b323d; max-width:38em; }
  .lede b { font-weight:650; }
  .proof { display:grid; grid-template-columns:repeat(auto-fit,minmax(220px,1fr)); gap:14px; margin:32px 0 8px; }
  .proof div { border:1px solid var(--line); border-radius:10px; padding:16px 16px 12px; background:#fff; }
  .proof .big { font:700 30px/1.1 ui-monospace,Menlo,monospace; letter-spacing:-.02em; }
  .proof .cap { color:var(--mute); font-size:13px; margin-top:6px; }
  h2 { font-size:19px; margin:44px 0 10px; letter-spacing:-.01em; }
  p { margin:0 0 12px; }
  table { width:100%; border-collapse:collapse; font-size:14px; margin:6px 0 4px; }
  th,td { text-align:left; padding:8px 6px; border-bottom:1px solid var(--line); }
  th { font-size:12px; text-transform:uppercase; letter-spacing:.07em; color:var(--mute); font-weight:600; }
  td.n, th.n { text-align:right; font-family:ui-monospace,Menlo,monospace; }
  blockquote { margin:0 0 10px; padding:12px 14px; background:#fff; border:1px solid var(--line);
               border-left:3px solid var(--accent); border-radius:6px; }
  blockquote code { display:block; font:13px/1.4 ui-monospace,Menlo,monospace; color:#0b1220; word-break:break-word; }
  blockquote span { display:block; color:var(--mute); font-size:13px; margin-top:6px; }
  ul { margin:0 0 12px; padding-left:20px; }
  li { margin-bottom:6px; }
  pre { background:#0f1319; color:#e8edf5; padding:14px 16px; border-radius:8px; overflow-x:auto;
        font:13px/1.6 ui-monospace,Menlo,monospace; }
  a.cta { display:inline-block; margin:6px 0 0; background:var(--accent); color:#fff; text-decoration:none;
          padding:12px 18px; border-radius:8px; font-weight:600; }
  p.acts { display:flex; align-items:center; gap:18px; flex-wrap:wrap; margin:18px 0 0; }
  a.quiet { color:var(--accent); font-weight:600; text-decoration:none; font-size:15px; }
  a.quiet:hover, a.cta:hover { filter:brightness(1.08); text-decoration:underline; }
  footer { margin-top:48px; padding-top:16px; border-top:1px solid var(--line); color:var(--mute); font-size:12.5px; }
  footer code { font-family:ui-monospace,Menlo,monospace; word-break:break-all; }
</style>
</head>
<body>
<div class="banner">Unaudited &middot; live on Onyx testnet &middot; no users yet</div>
<div class="wrap">
<header>
  <div class="kicker">Claimwright &middot; v1.2.1</div>
  <h1>Build evidence-backed apps on Gno.land.</h1>
  <p class="lede">Start from one of five application patterns, compose reusable smart contract
  libraries, and use the CLI to scaffold, test, and deploy. The verification harness pins each
  collected result to the source it checked, so changed code cannot inherit an old passing result.</p>
  <div class="proof">
    <div><div class="big">__STALE_BIG__</div><div class="cap">criteria that went stale when one graded line moved, and the grade fell to __STALE_AFTER__. With no graded change: 0.</div></div>
    <div><div class="big">__SCORE__</div><div class="cap">graded here, with the lab record in place: __PASSED__ of __CRITERIA__ criteria, each carrying its read.</div></div>
    <div><div class="big">0</div><div class="cap">failures in that grade. The one criterion that does not pass is <b>blocked</b> by design: it reads this lab's own record, which a clone does not ship.</div></div>
  </div>
  <p class="acts"><a class="cta" href="#run">Run it in four minutes</a>
     <a class="quiet" href="__REPO__">Read the criteria and the code</a></p>
</header>

<h2>What the arithmetic is</h2>
<p>Ten groups, weighted to 100. Each point came from a criterion that could only pass by producing a
read; the digest above each read is the tree it was collected from.</p>
<table>
  <thead><tr><th>Group</th><th class="n">Weight</th><th class="n">Earned</th></tr></thead>
  <tbody>__GROUPS__</tbody>
</table>

<h2>What the realm says when it refuses</h2>
<p>Quoted from the collected reads of this tree, not written for this page:</p>
__QUOTES__

__DEPLOYED__

<h2>What this page does not claim</h2>
<ul>
  <li><b>Not audited.</b> No security review has run against this code.</li>
  <li><b>No verified live mainnet deployment.</b> Mainnet packages were submitted; the live example above is on testnet.</li>
  <li><b>No users.</b> No pilot, no LOI, no design partner.</li>
  <li><b>The worker is an authorized relay, not attested.</b> A signature says which key submitted a result, not which code produced it.</li>
  <li><b>No price.</b> None is validated, so none is shown.</li>
</ul>

<h2 id="run">Run it</h2>
<pre>git clone __REPO__.git
cd claimwright &amp;&amp; export PATH="$PWD/bin:$PATH"
realm doctor --provision   # pinned toolchain, digests verified
realm init /tmp/demo &amp;&amp; cd /tmp/demo &amp;&amp; realm test
# expect: one GATE line per step, then GATES 4/4</pre>
<p class="acts"><a class="cta" href="__REPO__">Read the code and the criteria</a>
   <a class="quiet" href="__REPO__/blob/master/demo/demo.mp4">or watch the demo run</a></p>

<footer>
  Generated from <code>eval/report.json</code> at commit <code>__COMMIT__</code>,
  tree <code>__DIGEST__</code>, report written __GENERATED__.
  No number here is typed by hand; rebuild with <code>python3 eval/site.py</code> after collecting.
</footer>
</div>
</body>
</html>
"""

if __name__ == "__main__":
    main()
