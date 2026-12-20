#!/usr/bin/env node
import {spawn} from "node:child_process";
import {fileURLToPath} from "node:url";

const runtime = fileURLToPath(new URL("../runtime/", import.meta.url));
const bootstrap = [
  "import runpy, sys",
  "if sys.version_info < (3, 10):",
  "    sys.exit('claimwright requires Python 3.10 or later')",
  "sys.path.insert(0, sys.argv.pop(1))",
  "runpy.run_module('realm', run_name='__main__', alter_sys=True)",
].join("\n");
const env = {...process.env, PYTHONDONTWRITEBYTECODE: "1", REALM_PROG: "claimwright"};
delete env.PYTHONPATH;
delete env.PYTHONHOME;
const child = spawn("python3", ["-I", "-B", "-c", bootstrap, runtime, ...process.argv.slice(2)], {
  env,
  stdio: "inherit",
});

const signals = {SIGINT: 130, SIGTERM: 143};
const handlers = Object.entries(signals).map(([signal, code]) => {
  const handler = () => {
    process.exitCode = code;
    child.kill(signal);
  };
  process.once(signal, handler);
  return [signal, handler];
});
child.once("error", error => {
  console.error(error.code === "ENOENT"
    ? "claimwright requires Python 3.10+ (python3 was not found on PATH)"
    : `claimwright could not start Python: ${error.message}`);
  process.exitCode = 1;
});
child.once("close", (code, signal) => {
  for (const [name, handler] of handlers) process.removeListener(name, handler);
  process.exitCode ??= code ?? signals[signal] ?? 1;
});
