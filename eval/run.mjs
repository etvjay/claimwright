#!/usr/bin/env node
/**
 * run.mjs — a dependency-free evaluation runner.
 *
 *   node run.mjs --criteria criteria.json --artefact artefact.txt
 *   node run.mjs --criteria criteria.json --artefact artefact.txt --adjudications adjudications.json
 *   node run.mjs ... --strict          # exit non-zero unless every criterion passes
 *
 * Reads a criteria file, runs each criterion's check (a shell command, a JS module, or a
 * person), applies an adjudications ledger, and writes report.json plus report.md. Node
 * standard library only: copy this file into a new project and it runs with no install step.
 *
 * The rule this file exists to enforce lives in code, not in prose.
 *
 *   NO READ, NO PASS.  A check that claims a pass without producing a read is recorded as a
 *                      failure of the harness. Every verdict in the report carries the literal
 *                      evidence beside it: a status code, a hash, a byte length, a quoted line.
 *
 * A fail cannot be adjudicated: only `needs-human` and `blocked` may move, and only with a
 * read and a reason attached. An unhealthy run (the optional health gate) is void: it gets no
 * score at all, so it can never be averaged into one.
 *
 * Exit codes: 0 no failures · 1 a criterion failed · 2 bad input · 3 void run
 */
import { spawn } from "node:child_process";
import { existsSync, mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { dirname, isAbsolute, join, resolve } from "node:path";
import { pathToFileURL } from "node:url";

const EXIT = { ok: 0, failed: 1, config: 2, void: 3 };
const VERDICTS = new Set(["pass", "fail", "blocked", "needs-human"]);
/** Verdicts a person may move. `fail` and `pass` are not on the list on purpose. */
const MOVABLE = new Set(["needs-human", "blocked"]);
const DEFAULT_TIMEOUT_MS = 120_000;

class ConfigError extends Error {}

// ---------------------------------------------------------------------------------------------
// Arguments

function parseArgs(argv) {
  const args = { criteria: "criteria.json", artefact: "artefact.txt", adjudications: null, json: null, md: null, strict: false, help: false };
  for (let i = 0; i < argv.length; i++) {
    const flag = argv[i];
    const value = () => {
      const v = argv[++i];
      if (v === undefined) throw new ConfigError(`${flag} needs a value`);
      return v;
    };
    switch (flag) {
      case "--criteria": args.criteria = value(); break;
      case "--artefact": args.artefact = value(); break;
      case "--adjudications": args.adjudications = value(); break;
      case "--json": args.json = value(); break;
      case "--md": args.md = value(); break;
      case "--strict": args.strict = true; break;
      case "--help":
      case "-h": args.help = true; break;
      default: throw new ConfigError(`unknown argument: ${flag}`);
    }
  }
  return args;
}

const USAGE = `usage: node run.mjs [options]

  --criteria <path>       criteria file            (default criteria.json)
  --artefact <path>       artefact record          (default artefact.txt)
  --adjudications <path>  adjudications ledger     (default: adjudications.json beside the criteria file, if it exists)
  --json <path>           report path              (default report.json beside the criteria file)
  --md <path>             markdown report path     (default report.md beside the report)
  --strict                exit non-zero unless every criterion passes
  -h, --help              this text
`;

// ---------------------------------------------------------------------------------------------
// Criteria

function loadCriteria(path) {
  if (!existsSync(path)) throw new ConfigError(`criteria file not found: ${path}\nStart from criteria.example.json.`);
  let parsed;
  try {
    parsed = JSON.parse(readFileSync(path, "utf8"));
  } catch (error) {
    throw new ConfigError(`criteria file is not valid JSON: ${path}: ${error.message}`);
  }

  const groups = parsed.groups;
  if (!groups || typeof groups !== "object" || Array.isArray(groups)) throw new ConfigError("criteria: `groups` must be an object of { name: { weight } }");
  for (const [name, group] of Object.entries(groups)) {
    if (typeof group?.weight !== "number" || !(group.weight > 0)) throw new ConfigError(`criteria: group "${name}" needs a positive numeric weight`);
  }
  const groupWeight = Object.values(groups).reduce((sum, g) => sum + g.weight, 0);
  if (Math.abs(groupWeight - 100) > 1e-9) throw new ConfigError(`criteria: group weights must sum to 100, they sum to ${groupWeight}`);

  const criteria = parsed.criteria;
  if (!Array.isArray(criteria) || criteria.length === 0) throw new ConfigError("criteria: `criteria` must be a non-empty array");

  const seen = new Set();
  const problems = [];
  for (const [index, c] of criteria.entries()) {
    const where = `criteria[${index}]${c?.id ? ` (${c.id})` : ""}`;
    if (typeof c?.id !== "string" || !c.id.trim()) problems.push(`${where}: needs a string id`);
    else if (seen.has(c.id)) problems.push(`${where}: duplicate id`);
    else seen.add(c.id);
    if (!groups[c?.group]) problems.push(`${where}: group "${c?.group}" is not declared in groups`);
    if (typeof c?.weight !== "number" || !(c.weight > 0)) problems.push(`${where}: needs a positive numeric weight (relative to its group)`);
    for (const field of ["statement", "observe", "threshold"]) {
      if (typeof c?.[field] !== "string" || !c[field].trim()) problems.push(`${where}: needs a "${field}" a stranger could read`);
    }
    if (!c?.check || typeof c.check !== "object") problems.push(`${where}: needs a check object`);
  }
  for (const [name] of Object.entries(groups)) {
    if (!criteria.some((c) => c.group === name)) problems.push(`group "${name}" declares a weight but has no criteria`);
  }
  if (problems.length) throw new ConfigError(`criteria: ${problems.length} problem(s)\n  - ${problems.join("\n  - ")}`);

  return { product: parsed.product ?? "unnamed build", groups, criteria, health: parsed.health ?? null, source: path };
}

// ---------------------------------------------------------------------------------------------
// The artefact record: what is being scored

const REQUIRED_ARTEFACT = ["commit", "artefact_sha256", "timestamp"];

function loadArtefact(path) {
  if (!existsSync(path)) {
    throw new ConfigError(
      `artefact record not found: ${path}\n` +
        `The runner will not score something it cannot name. Copy artefact.txt.example and fill it in:\n` +
        REQUIRED_ARTEFACT.map((k) => `  ${k}: ...`).join("\n") +
        `\n  environment.<name>: ...   (at least one)`,
    );
  }
  const values = {};
  const environment = {};
  const problems = [];
  for (const [lineNo, raw] of readFileSync(path, "utf8").split("\n").entries()) {
    const line = raw.trim();
    if (!line || line.startsWith("#")) continue;
    const colon = line.indexOf(":");
    if (colon <= 0) {
      problems.push(`line ${lineNo + 1}: expected "key: value", got ${JSON.stringify(raw)}`);
      continue;
    }
    const key = line.slice(0, colon).trim();
    const value = line.slice(colon + 1).trim();
    if (!value) {
      problems.push(`line ${lineNo + 1}: ${key} is empty — an empty field is not a recorded fact`);
      continue;
    }
    if (key.startsWith("environment.")) environment[key.slice("environment.".length)] = value;
    else values[key] = value;
  }

  for (const key of REQUIRED_ARTEFACT) if (!values[key]) problems.push(`missing required field: ${key}`);
  if (!Object.keys(environment).length) problems.push("missing at least one environment.<name> value (the environment is part of what you scored)");
  if (values.commit && !/^[0-9a-f]{7,40}$/i.test(values.commit)) problems.push(`commit must be a git sha, got ${JSON.stringify(values.commit)}`);
  if (values.artefact_sha256 && !/^[0-9a-f]{64}$/i.test(values.artefact_sha256)) problems.push(`artefact_sha256 must be 64 hex characters, got ${JSON.stringify(values.artefact_sha256)}`);
  if (values.timestamp && Number.isNaN(Date.parse(values.timestamp))) problems.push(`timestamp must be an ISO-8601 instant, got ${JSON.stringify(values.timestamp)}`);
  if (problems.length) throw new ConfigError(`artefact record is incomplete: ${path}\n  - ${problems.join("\n  - ")}`);

  return {
    commit: values.commit,
    artefact: values.artefact ?? values.artefact_sha256,
    sha256: values.artefact_sha256.toLowerCase(),
    timestamp: values.timestamp,
    environment,
    source: path,
  };
}

// ---------------------------------------------------------------------------------------------
// Checks

/** Run a shell command. Exit 0 is a pass, exit 3 is `blocked`, anything else is a fail. */
function runSh(command, options) {
  const timeoutMs = options.timeoutMs ?? DEFAULT_TIMEOUT_MS;
  return new Promise((resolveRun) => {
    const started = Date.now();
    const child = spawn(process.env.SHELL || "/bin/sh", ["-c", command], {
      cwd: options.cwd,
      env: { ...process.env, ...options.env },
      stdio: ["ignore", "pipe", "pipe"],
    });
    let output = "";
    let settled = false;
    let timedOut = false;
    const timer = setTimeout(() => {
      timedOut = true;
      child.kill("SIGKILL");
    }, timeoutMs);
    child.stdout.on("data", (chunk) => (output += chunk.toString()));
    child.stderr.on("data", (chunk) => (output += chunk.toString()));
    child.on("error", (error) => {
      if (settled) return;
      settled = true;
      clearTimeout(timer);
      resolveRun({ verdict: "blocked", read: "", reason: `could not run the check: ${error.message}`, command, durationMs: Date.now() - started });
    });
    child.on("close", (code) => {
      if (settled) return;
      settled = true;
      clearTimeout(timer);
      const read = output.trim();
      const durationMs = Date.now() - started;
      if (timedOut) return resolveRun({ verdict: "blocked", read, reason: `timed out after ${timeoutMs}ms`, command, durationMs });
      if (code === 0) return resolveRun({ verdict: "pass", read, command, exitCode: 0, durationMs });
      if (code === 3) return resolveRun({ verdict: "blocked", read, reason: "the check reported it could not observe (exit 3)", command, exitCode: 3, durationMs });
      return resolveRun({ verdict: "fail", read, reason: `the check exited ${code}`, command, exitCode: code ?? -1, durationMs });
    });
  });
}

/** Load a JS module and call one of its exports. It returns `{ verdict, read, reason? }`. */
async function runModule(check, options) {
  const file = isAbsolute(check.path) ? check.path : resolve(options.baseDir, check.path);
  if (!existsSync(file)) throw new ConfigError(`module check not found: ${file}`);
  const started = Date.now();
  let mod;
  try {
    mod = await import(pathToFileURL(file).href);
  } catch (error) {
    throw new ConfigError(`module check failed to load: ${file}: ${error.message}`);
  }
  const name = check.export ?? "check";
  const fn = mod[name];
  if (typeof fn !== "function") throw new ConfigError(`module check ${file} does not export a "${name}" function`);
  try {
    const result = await fn({ args: check.args ?? {}, criterion: options.criterion, artefact: options.artefact });
    if (!result || typeof result !== "object") throw new Error("the check returned nothing; expected { verdict, read }");
    return {
      verdict: result.verdict,
      read: Array.isArray(result.read) ? result.read.join("\n") : (result.read ?? ""),
      reason: result.reason,
      command: `module ${check.path}#${name}`,
      durationMs: Date.now() - started,
    };
  } catch (error) {
    // The observation did not happen. That is blocked, not pass and not fail: the system has
    // not been shown either way, and a person decides it with a read or the check gets fixed.
    return {
      verdict: "blocked",
      read: "",
      reason: `the check threw out: ${error.message}`,
      command: `module ${check.path}#${name}`,
      durationMs: Date.now() - started,
    };
  }
}

async function runCheck(criterion, options) {
  const check = criterion.check;
  const kind = check.kind ?? (check.run ? "sh" : check.path ? "module" : null);
  if (kind === "human") {
    return {
      verdict: "needs-human",
      read: "",
      reason: check.ask ? undefined : "no question was written for the person",
      ask: check.ask ?? null,
      command: "human",
      durationMs: 0,
    };
  }
  if (kind === "sh") {
    if (typeof check.run !== "string" || !check.run.trim()) throw new ConfigError(`criterion ${criterion.id}: a sh check needs a "run" command`);
    return runSh(check.run, {
      cwd: options.baseDir,
      timeoutMs: check.timeoutMs,
      env: checkEnv(options.artefact),
    });
  }
  if (kind === "module") {
    if (typeof check.path !== "string" || !check.path.trim()) throw new ConfigError(`criterion ${criterion.id}: a module check needs a "path"`);
    return runModule(check, { ...options, criterion });
  }
  throw new ConfigError(`criterion ${criterion.id}: a check needs kind "sh", "module" or "human"`);
}

/** The artefact record is visible to checks, so a check can assert the thing it is scoring. */
function checkEnv(artefact) {
  const env = { EVAL_COMMIT: artefact.commit, EVAL_ARTEFACT_SHA256: artefact.sha256, EVAL_ARTEFACT_TIMESTAMP: artefact.timestamp };
  for (const [key, value] of Object.entries(artefact.environment)) env[`EVAL_ENV_${key.replace(/[^A-Za-z0-9]/g, "_").toUpperCase()}`] = value;
  return env;
}

// ---------------------------------------------------------------------------------------------
// Adjudications: a person moving a verdict the runner could not settle

function loadAdjudications(path, criteriaPath) {
  const ledger = path ?? join(dirname(criteriaPath), "adjudications.json");
  if (!existsSync(ledger)) return { entries: {}, source: null };
  let parsed;
  try {
    parsed = JSON.parse(readFileSync(ledger, "utf8"));
  } catch (error) {
    throw new ConfigError(`adjudications file is not valid JSON: ${ledger}: ${error.message}`);
  }
  const entries = parsed.entries ?? parsed;
  if (!entries || typeof entries !== "object" || Array.isArray(entries)) throw new ConfigError(`adjudications: expected { "entries": { "<id>": { ... } } } in ${ledger}`);
  return { entries, source: ledger };
}

function applyAdjudications(results, entries) {
  const applied = [];
  const refused = [];
  for (const [id, entry] of Object.entries(entries)) {
    const result = results.find((r) => r.id === id);
    if (!result) {
      refused.push({ id, why: "no criterion with that id in the criteria file" });
      continue;
    }
    if (!MOVABLE.has(result.verdict)) {
      refused.push({ id, why: `a ${result.verdict} cannot be adjudicated; only needs-human and blocked can move` });
      continue;
    }
    if (entry?.verdict !== "pass") {
      refused.push({ id, why: `an adjudication may only move a criterion to pass, not to ${JSON.stringify(entry?.verdict)}` });
      continue;
    }
    const read = Array.isArray(entry.read) ? entry.read : typeof entry.read === "string" ? [entry.read] : [];
    const lines = read.map((line) => (typeof line === "string" ? line.trim() : "")).filter(Boolean);
    if (!lines.length) {
      refused.push({ id, why: "an adjudication without a read is an opinion; include the hash, status or body that settled it" });
      continue;
    }
    if (typeof entry.reason !== "string" || !entry.reason.trim()) {
      refused.push({ id, why: "an adjudication needs a reason" });
      continue;
    }
    const adjudicated = { by: entry.by ?? "unattributed", at: entry.at ?? null, reason: entry.reason.trim(), read: lines };
    const before = result.verdict;
    result.verdict = "pass";
    result.read = lines.join("\n");
    result.reason = undefined;
    result.adjudicated = { ...adjudicated, movedFrom: before };
    applied.push({ id, ...adjudicated, movedFrom: before });
  }
  return { applied, refused };
}

// ---------------------------------------------------------------------------------------------
// Score arithmetic

function score(groups, results) {
  const rows = [];
  let total = 0;
  for (const [name, group] of Object.entries(groups)) {
    const rowsInGroup = results.filter((r) => r.group === name);
    const totalWeight = rowsInGroup.reduce((sum, r) => sum + r.weight, 0);
    const passedWeight = rowsInGroup.filter((r) => r.verdict === "pass").reduce((sum, r) => sum + r.weight, 0);
    const fraction = totalWeight ? passedWeight / totalWeight : 0;
    const contribution = group.weight * fraction;
    total += contribution;
    rows.push({ group: name, weight: group.weight, passedWeight, totalWeight, fraction, contribution });
  }
  const outOf = rows.reduce((sum, r) => sum + r.weight, 0);
  const formula =
    rows.map((r) => `${r.group} ${r.weight} × (${r.passedWeight}/${r.totalWeight}) = ${r.contribution.toFixed(2)}`).join("  +  ") +
    `  =  ${total.toFixed(2)} / ${outOf}`;
  return { rows, score: total, outOf, formula };
}

// ---------------------------------------------------------------------------------------------
// Output

function artefactBlock(artefact) {
  const env = Object.entries(artefact.environment).map(([k, v]) => `${k}=${v}`).join("  ");
  return [
    `commit      ${artefact.commit}`,
    `artefact    ${artefact.sha256}`,
    `timestamp   ${artefact.timestamp}`,
    `environment ${env}`,
  ];
}

function counts(results) {
  const out = { pass: 0, fail: 0, blocked: 0, "needs-human": 0 };
  for (const r of results) out[r.verdict] += 1;
  return out;
}

function verdictLabel(verdict) {
  return verdict === "needs-human" ? "NEEDS-HUMAN" : verdict.toUpperCase();
}

function renderMarkdown(report, criteriaByName) {
  const lines = [];
  lines.push(`# ${report.product} — evaluation report`);
  lines.push("");
  lines.push(`Generated ${report.generatedAt}. ${report.void ? "**This run is void.**" : ""}`);
  lines.push("");
  lines.push("## Artefact under test");
  lines.push("");
  lines.push("| | |");
  lines.push("| --- | --- |");
  lines.push(`| Commit | \`${report.artefact.commit}\` |`);
  lines.push(`| Artefact sha256 | \`${report.artefact.sha256}\` |`);
  lines.push(`| Recorded | ${report.artefact.timestamp} |`);
  for (const [key, value] of Object.entries(report.artefact.environment)) lines.push(`| ${key} | \`${value}\` |`);
  lines.push("");

  if (report.void) {
    lines.push("## Void");
    lines.push("");
    lines.push(report.voidReason);
    lines.push("");
    lines.push("No score is reported for a void run. Fix the environment and run it again.");
    return `${lines.join("\n")}\n`;
  }

  lines.push("## Score");
  lines.push("");
  lines.push("| Group | Weight | Passed weight | Group weight in group | Contribution |");
  lines.push("| --- | --- | --- | --- | --- |");
  for (const row of report.groups) {
    lines.push(`| ${row.group} | ${row.weight} | ${row.passedWeight} / ${row.totalWeight} | ${(row.fraction * 100).toFixed(1)}% | ${row.contribution.toFixed(2)} |`);
  }
  lines.push(`| **Total** | ${report.overall.outOf} | | | **${report.overall.score.toFixed(2)}** |`);
  lines.push("");
  lines.push("Arithmetic:");
  lines.push("");
  lines.push("```");
  lines.push(report.overall.formula);
  lines.push("```");
  lines.push("");

  for (const [group] of Object.entries(report.groups.reduce((acc, row) => ({ ...acc, [row.group]: true }), {}))) {
    lines.push(`## ${group}`);
    lines.push("");
    for (const result of report.results.filter((r) => r.group === group)) {
      const criterion = criteriaByName.get(result.id);
      lines.push(`### ${result.id} — ${verdictLabel(result.verdict)} · ${criterion.statement}`);
      lines.push("");
      lines.push(`*Observed by:* ${criterion.observe}`);
      lines.push(`*Threshold:* ${criterion.threshold}`);
      if (result.command) lines.push(`*Ran:* \`${result.command}\``);
      if (result.reason) lines.push(`*Why ${result.verdict}:* ${result.reason}`);
      if (result.ask) lines.push(`*Ask the person:* ${result.ask}`);
      if (result.adjudicated) {
        lines.push(`*Adjudicated:* ${result.adjudicated.by} at ${result.adjudicated.at ?? "(no time recorded)"} — ${result.adjudicated.reason} (moved from ${result.adjudicated.movedFrom})`);
      }
      lines.push("");
      if (result.read) {
        lines.push("```");
        lines.push(result.read);
        lines.push("```");
        lines.push("");
      } else {
        lines.push("*Read:* none. " + (result.verdict === "pass" ? "This should be impossible — a pass without a read is refused by the runner." : "Nothing was observed."));
        lines.push("");
      }
    }
  }

  if (report.adjudications.applied.length || report.adjudications.refused.length) {
    lines.push("## Adjudications");
    lines.push("");
    for (const entry of report.adjudications.applied) lines.push(`- Moved \`${entry.id}\` from ${entry.movedFrom} to pass: ${entry.reason} (${entry.by})`);
    for (const entry of report.adjudications.refused) lines.push(`- **Refused** \`${entry.id}\`: ${entry.why}`);
    lines.push("");
  }

  lines.push("## Verdict counts");
  lines.push("");
  lines.push(`pass ${report.counts.pass} · fail ${report.counts.fail} · blocked ${report.counts.blocked} · needs-human ${report.counts["needs-human"]}`);
  lines.push("");
  return `${lines.join("\n")}\n`;
}

function printReport(report, criteriaByName) {
  const out = [];
  out.push(`eval-starter — ${report.product}`);
  out.push("");
  for (const line of artefactBlock(report.artefact)) out.push(`  ${line}`);
  out.push("");
  if (report.void) {
    out.push(`VOID: ${report.voidReason}`);
    out.push("No score. A run against an unhealthy system is void, never a low score.");
    console.log(out.join("\n"));
    return;
  }
  for (const result of report.results) {
    const criterion = criteriaByName.get(result.id);
    out.push(`  ${result.id.padEnd(6)} ${verdictLabel(result.verdict).padEnd(12)} ${criterion.statement}`);
    if (result.read) {
      for (const line of result.read.split("\n").slice(0, 4)) out.push(`         read: ${line}`);
      const extra = result.read.split("\n").length - 4;
      if (extra > 0) out.push(`         read: … ${extra} more line(s), see the report`);
    } else {
      out.push(`         read: none${result.reason ? ` — ${result.reason}` : ""}`);
    }
  }
  out.push("");
  out.push("score");
  for (const row of report.groups) out.push(`  ${row.group.padEnd(12)} ${row.weight} × (${row.passedWeight}/${row.totalWeight}) = ${row.contribution.toFixed(2)}`);
  out.push(`  ${"".padEnd(12)} ${"-".repeat(28)}`);
  out.push(`  ${"total".padEnd(12)} = ${report.overall.score.toFixed(2)} / ${report.overall.outOf}`);
  out.push(`  ${"".padEnd(12)} pass ${report.counts.pass} · fail ${report.counts.fail} · blocked ${report.counts.blocked} · needs-human ${report.counts["needs-human"]}`);
  if (report.adjudications.applied.length) out.push(`  adjudicated: ${report.adjudications.applied.map((a) => a.id).join(", ")}`);
  if (report.adjudications.refused.length) out.push(`  refused: ${report.adjudications.refused.map((a) => `${a.id} (${a.why})`).join("; ")}`);
  out.push("");
  out.push(`  report: ${report.paths.json}`);
  out.push(`  markdown: ${report.paths.md}`);
  console.log(out.join("\n"));
}

// ---------------------------------------------------------------------------------------------
// Main

async function main() {
  const args = parseArgs(process.argv.slice(2));
  if (args.help) {
    process.stdout.write(USAGE);
    return EXIT.ok;
  }

  const criteriaPath = resolve(args.criteria);
  const baseDir = dirname(criteriaPath);
  const criteria = loadCriteria(criteriaPath);
  const artefact = loadArtefact(resolve(args.artefact));

  const jsonPath = resolve(args.json ?? join(baseDir, "report.json"));
  const mdPath = resolve(args.md ?? join(dirname(jsonPath), "report.md"));
  const generatedAt = new Date().toISOString();
  const writeReport = (report) => {
    report.paths = { json: jsonPath, md: mdPath };
    mkdirSync(dirname(jsonPath), { recursive: true });
    mkdirSync(dirname(mdPath), { recursive: true });
    writeFileSync(jsonPath, `${JSON.stringify(report, null, 2)}\n`);
    writeFileSync(mdPath, renderMarkdown(report, new Map(criteria.criteria.map((c) => [c.id, c]))));
  };

  if (criteria.health) {
    const gate = criteria.health;
    const command = gate.run ?? gate.command;
    if (typeof command !== "string" || !command.trim()) throw new ConfigError("criteria: `health` needs a `run` command");
    const health = await runSh(command, { cwd: baseDir, timeoutMs: gate.timeoutMs });
    if (health.verdict !== "pass") {
      const report = {
        tool: "eval-starter",
        version: 1,
        product: criteria.product,
        generatedAt,
        void: true,
        voidReason: `health gate failed: ${health.reason ?? health.verdict}${health.read ? ` — ${health.read.split("\n")[0]}` : ""}`,
        artefact,
        criteria: criteria.source,
        results: [],
        groups: [],
        counts: { pass: 0, fail: 0, blocked: 0, "needs-human": 0 },
        adjudications: { applied: [], refused: [] },
      };
      writeReport(report);
      printReport(report, new Map());
      return EXIT.void;
    }
  }

  const results = [];
  for (const criterion of criteria.criteria) {
    const outcome = await runCheck(criterion, { baseDir, artefact });
    const verdict = outcome.verdict;
    if (!VERDICTS.has(verdict)) throw new ConfigError(`criterion ${criterion.id}: the check returned verdict ${JSON.stringify(verdict)}; expected one of pass, fail, blocked, needs-human`);
    const read = typeof outcome.read === "string" ? outcome.read.trim() : "";
    const result = {
      id: criterion.id,
      group: criterion.group,
      weight: criterion.weight,
      verdict,
      read,
      reason: outcome.reason,
      ask: outcome.ask,
      command: outcome.command,
      durationMs: outcome.durationMs ?? null,
    };
    // NO READ, NO PASS. The one rule, enforced where it cannot be talked around.
    if (verdict === "pass" && !read) {
      result.verdict = "fail";
      result.reason = "pass refused: the check produced no read, and a verdict without a read is not evidence";
      results.push(result);
      continue;
    }
    results.push(result);
  }

  const ledger = loadAdjudications(args.adjudications, criteriaPath);
  const adjudications = applyAdjudications(results, ledger.entries);

  const scored = score(criteria.groups, results);
  const report = {
    tool: "eval-starter",
    version: 1,
    product: criteria.product,
    generatedAt,
    void: false,
    artefact,
    criteria: criteria.source,
    adjudications: { source: ledger.source, ...adjudications },
    results,
    groups: scored.rows,
    overall: { score: scored.score, outOf: scored.outOf, formula: scored.formula },
    counts: { ...counts(results) },
  };
  writeReport(report);
  printReport(report, new Map(criteria.criteria.map((c) => [c.id, c])));

  const anyFail = report.counts.fail > 0;
  if (anyFail) return EXIT.failed;
  if (args.strict && report.counts.pass !== results.length) return EXIT.failed;
  return EXIT.ok;
}

try {
  process.exitCode = await main();
} catch (error) {
  if (error instanceof ConfigError) {
    process.stderr.write(`eval-starter: ${error.message}\n`);
    process.exitCode = EXIT.config;
  } else {
    process.stderr.write(`eval-starter: unexpected failure: ${error?.stack ?? error}\n`);
    process.exitCode = EXIT.config;
  }
}
