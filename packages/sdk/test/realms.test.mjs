import assert from "node:assert/strict";
import test from "node:test";
import {createJobReader} from "../dist/jobs.js";
import {createGnoReader, GnoReadError} from "../dist/realms.js";

const network = {chainId: "dev", rpc: "http://localhost:36657/rpc"};
const realm = "gno.land/r/example/dashboard";
const library = "gno.land/p/example/shared/v0";

function reply(text) {
  return Response.json({result: {response: {ResponseBase: {
    Error: null, Data: Buffer.from(text, "utf8").toString("base64"),
  }}}});
}

test("reads an unrelated realm and library using the caller's network", async () => {
  const signal = new AbortController().signal;
  const calls = [];
  const reader = createGnoReader(network, {fetch: async (url, options) => {
    assert.equal(options.signal, signal);
    calls.push([
      url.pathname,
      JSON.parse(url.searchParams.get("path")),
      Buffer.from(url.searchParams.get("data").slice(2), "hex").toString(),
    ]);
    return reply("évidence");
  }});
  const read = await reader.render(realm, "status:latest / café", signal);
  assert.equal(read.text, "évidence");
  assert.equal(read.source.chainId, "dev");
  assert.equal(read.source.packagePath, realm);
  assert.equal((await reader.readFile(library, "gnomod.toml", signal)).source.packagePath, library);
  assert.deepEqual(calls, [
    ["/rpc/abci_query", "vm/qrender", realm + ":status:latest / café"],
    ["/rpc/abci_query", "vm/qfile", library + "/gnomod.toml"],
  ]);
  await assert.rejects(reader.render(library), TypeError);
  await assert.rejects(reader.readFile(library, "../gnomod.toml"), TypeError);
  assert.equal(calls.length, 2);
});

test("keeps refusals and malformed responses separate", async () => {
  const cases = [
    [() => Response.json({result: {response: {ResponseBase: {Error: {}, Data: ""}}}}), "rpc"],
    [() => new Response("not JSON"), "malformed"],
    [() => Response.json({result: {response: {ResponseBase: {Data: "/w=="}}}}), "malformed"],
  ];
  for (const [response, code] of cases) {
    const reader = createGnoReader(network, {fetch: async () => response()});
    await assert.rejects(reader.render(realm), error => error instanceof GnoReadError && error.code === code);
  }
  assert.throws(() => createGnoReader({...network, rpc: "https://user:pass@example.com"}), TypeError);
});

test("uses the caller's job format without assuming the agreement schema", async () => {
  const reader = createGnoReader(network, {fetch: async url =>
    reply(url.searchParams.get("data").endsWith("3a36") ? "none" : '{"ready":true}'),
  });
  const readJob = createJobReader(reader, {realm, decode: ({text}, id) =>
    text === "none" ? null : {id, ready: JSON.parse(text).ready},
  });
  assert.deepEqual(await readJob(5), {id: 5, ready: true});
  assert.equal(await readJob(6), null);
  await assert.rejects(readJob(1.5), RangeError);
});
