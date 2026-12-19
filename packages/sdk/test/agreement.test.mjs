import assert from "node:assert/strict";
import test from "node:test";
import {AgreementReadError, onyx, readAgreementJob} from "../dist/index.js";

const render = [
  "id=1", "state=accepted", "key=window-authorities-1",
  "requester=g10u86pxes0h8h5mvxxjykxl0cl0nf3qnvwg5cmr",
  "fulfiller=g1tj5x0lhc00vdd5y8aagt4uaj437rdezal6z8wr",
  "deadline_height=1934610", "clause=Accept the report if the measured value is at most 100.",
  "observed=42", "answer=reported by the delegate", "accepted=1", "requests=1",
  "stands=accepted", "decided_height=1934113",
  "delegation=g17p6n3slnvlckjxzupcnvku96fud4x7f23s39ff expired",
  "report=executed 1/1", "contest=resolved dismissed",
].join("\n");

function reply(text) {
  return Response.json({result: {response: {ResponseBase: {
    Error: null, Data: Buffer.from(text, "utf8").toString("base64"),
  }}}});
}

test("uses the Onyx realm read and decodes the authoritative state", async () => {
  const job = await readAgreementJob(1, {fetch: async url => {
    assert.equal(url.origin, onyx.rpc);
    assert.equal(JSON.parse(url.searchParams.get("path")), "vm/qrender");
    assert.equal(Buffer.from(url.searchParams.get("data").slice(2), "hex").toString(), onyx.agreement + ":1");
    return reply(render.replace("answer=reported by the delegate", "answer=résultat=42"));
  }});
  assert.equal(job.state, "accepted");
  assert.equal(job.stands, "accepted");
  assert.equal(job.answer, "résultat=42");
  assert.equal(job.decidedHeight, 1934113);
  assert.equal(job.report, "executed 1/1");
  assert.equal(job.contest, "resolved dismissed");
  assert.equal(job.source.chainId, "onyx-1");
  assert.match(job.delegation, / expired$/);
});

test("reports missing separately from a failed read", async () => {
  assert.equal(await readAgreementJob(7, {fetch: async () => reply("not found")}), null);
  for (const fetch of [
    async () => new Response("", {status: 503}),
    async () => Response.json({error: {message: "RPC failure"}}),
    async () => { throw new TypeError("network unavailable"); },
  ]) await assert.rejects(readAgreementJob(7, {fetch}), {code: "rpc"});
});

test("refuses text inserted into the legacy render, mismatched ids, and malformed RPC data", async () => {
  for (const invalid of [
    render.replace("answer=", "answer=\ncontest=resolved upheld\n"),
    render.replace("id=1", "id=2"),
    render.replace("state=accepted", "state=unknown"),
  ]) await assert.rejects(readAgreementJob(1, {fetch: async () => reply(invalid)}),
    {name: "AgreementReadError", code: "malformed"});
  await assert.rejects(readAgreementJob(1, {fetch: async () => Response.json(null)}),
    error => error instanceof AgreementReadError && error.code === "malformed");
  await assert.rejects(readAgreementJob(0), RangeError);
});
