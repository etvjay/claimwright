import assert from "node:assert/strict";
import {execFileSync} from "node:child_process";
import {readFileSync} from "node:fs";
import test from "node:test";
import {fileURLToPath} from "node:url";
import {getStarter, listLibraries, listStarters} from "../dist/index.js";
import {digestBytes, verifyDigest} from "../dist/evidence.js";

const repo = fileURLToPath(new URL("../../../", import.meta.url));
const realm = (...args) => execFileSync(repo + "bin/realm", args, {cwd: repo, encoding: "utf8"});

test("catalogue lists the CLI starters and returns immutable descriptions", () => {
  const cliKeys = [...realm("patterns").matchAll(/^  ([a-z-]+)\s{2,}/gm)].map(match => match[1]);
  assert.deepEqual(listStarters().map(value => value.key), cliKeys);
  const starter = getStarter("fact-dashboard");
  assert.ok(realm("patterns", "show", starter.key).includes(starter.clause));
  assert.equal(getStarter("constructor"), undefined);
  assert.throws(() => starter.decisions.push("another rule"), TypeError);
});

test("each listed library identifies its scaffold module", () => {
  const workspace = readFileSync(repo + "realm/templates/agreement/gnowork.toml", "utf8");
  const keys = [...workspace.matchAll(/"\.\/libs\/([\w-]+)"/g)].map(match => match[1]);
  assert.deepEqual(listLibraries().map(value => value.key), keys);
  for (const library of listLibraries()) {
    const manifest = readFileSync(repo + "libs/" + library.key + "/gnomod.toml", "utf8");
    assert.ok(manifest.includes(`module = "${library.modulePath}"`));
  }
});

test("hashes exactly the same capsule bytes as realm verify", async () => {
  const file = repo + "realm/templates/agreement/capsule.json";
  const raw = readFileSync(file);
  const expected = JSON.parse(realm("verify", "--capsule", file)).digests.manifest;
  assert.equal(await digestBytes(raw), expected);
  assert.equal(await verifyDigest(raw, expected), true);
  assert.equal(await verifyDigest(Buffer.concat([raw, Buffer.from("\n")]), expected), false);
  await assert.rejects(verifyDigest(raw, "sha256:1234"), TypeError);
});

test("supports byte views and empty artefacts", async () => {
  const input = Uint8Array.of(0, 97, 98, 99, 255);
  assert.equal(await digestBytes(input.subarray(1, 4)),
    "sha256:ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad");
  assert.equal(await digestBytes(new Uint8Array()),
    "sha256:e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855");
});
