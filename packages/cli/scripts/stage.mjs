import {copyFile, lstat, mkdir, mkdtemp, rename, rm, writeFile} from "node:fs/promises";
import {dirname, join} from "node:path";
import {fileURLToPath} from "node:url";

const packageDir = fileURLToPath(new URL("../", import.meta.url));
const repo = fileURLToPath(new URL("../../../", import.meta.url));
const runtime = join(packageDir, "runtime");
const marker = ".claimwright-generated";
const starter = "realm/templates/agreement/";
const files = [
  "setup.py", "broker_runner.py", "docker/broker.Dockerfile",
  ...["__init__", "__main__", "capsule", "chain", "cli", "deploy", "envelope",
    "evalharness", "patterns", "pod", "project", "projection", "toolchain", "tools"]
    .map(name => `realm/${name}.py`),
  ...["README.md", "agreement.gno", "agreement_test.gno", "capsule.json",
    "fixtures/accept.json", "fixtures/reject.json", "gnomod.toml.tmpl", "gnowork.toml",
    "tests/chain.py", "worker.py"].map(file => starter + file),
  ...["approvals", "disputes", "evidence", "grants", "schedule"].flatMap(name =>
    [`${name}.gno`, "gnomod.toml"].map(file => `${starter}libs/${name}/${file}`)),
];

const staging = await mkdtemp(join(packageDir, ".runtime-"));
try {
  for (const file of files) {
    const source = join(repo, file);
    const destination = join(staging, file);
    if (!(await lstat(source)).isFile()) throw new Error(`Not a package file: ${file}`);
    await mkdir(dirname(destination), {recursive: true});
    await copyFile(source, destination);
  }
  await writeFile(join(staging, marker), "");
  const old = await lstat(runtime).catch(error => {
    if (error.code !== "ENOENT") throw error;
  });
  if (old) {
    if (!old.isDirectory() || !(await lstat(join(runtime, marker))).isFile()) {
      throw new Error("Refusing to replace non-generated runtime directory");
    }
    await rm(runtime, {recursive: true});
  }
  await rename(staging, runtime);
  // npm reads the licence from the package root, not from a bundled runtime directory.
  await copyFile(join(repo, "LICENSE"), join(packageDir, "LICENSE"));
} finally {
  await rm(staging, {recursive: true, force: true});
}
