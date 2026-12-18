import { createJobReader } from "../jobs.js";
import { onyxNetwork } from "../networks.js";
import { createGnoReader, GnoReadError } from "../realms.js";
export const onyx = Object.freeze({
    ...onyxNetwork,
    agreement: "gno.land/r/g10u86pxes0h8h5mvxxjykxl0cl0nf3qnvwg5cmr/agreement_v2",
});
export class AgreementReadError extends Error {
    code;
    constructor(code, message, options) {
        super(message, options);
        this.code = code;
        this.name = "AgreementReadError";
    }
}
const fields = [
    "id", "state", "key", "requester", "fulfiller", "deadline_height", "clause",
    "observed", "answer", "accepted", "requests", "stands", "decided_height",
    "delegation", "report", "contest",
];
const states = [
    "pending", "reported", "accepted", "rejected", "contested", "overturned", "undecided",
];
function malformed() {
    throw new AgreementReadError("malformed", "Unexpected Onyx agreement job response");
}
function integer(value) {
    if (!/^-?\d+$/.test(value) || !Number.isSafeInteger(Number(value)))
        malformed();
    return Number(value);
}
function optional(value) {
    return value === "none" ? null : value;
}
function parseJob(render, id, rpcUrl) {
    if (render === "not found")
        return null;
    const lines = render.split("\n");
    // The legacy render does not escape user text. Refuse extra lines instead of
    // accepting fields that a requester or fulfiller could have inserted.
    if (lines.length !== fields.length)
        malformed();
    const data = Object.fromEntries(fields.map((field, index) => {
        const prefix = field + "=";
        if (!lines[index].startsWith(prefix))
            malformed();
        return [field, lines[index].slice(prefix.length)];
    }));
    const state = states.find(value => value === data.state);
    const stands = data.stands === "" ? null : data.stands;
    const deadlineHeight = integer(data.deadline_height);
    const decidedHeight = integer(data.decided_height);
    if (!state || integer(data.id) !== id || deadlineHeight < 1 || decidedHeight < 0 ||
        (stands !== null && stands !== "accepted" && stands !== "rejected"))
        malformed();
    return {
        id, state, stands, deadlineHeight, decidedHeight: decidedHeight || null,
        key: data.key, requester: data.requester, fulfiller: data.fulfiller,
        clause: data.clause, observed: integer(data.observed), answer: data.answer,
        delegation: optional(data.delegation), report: optional(data.report),
        contest: optional(data.contest),
        source: { chainId: onyx.chainId, realm: onyx.agreement, rpcUrl },
    };
}
export async function readAgreementJob(id, { fetch, signal } = {}) {
    const readJob = createJobReader(createGnoReader(onyx, { fetch }), {
        realm: onyx.agreement,
        decode: (read, jobId) => parseJob(read.text, jobId, read.source.rpcUrl),
    });
    try {
        return await readJob(id, signal);
    }
    catch (cause) {
        if (cause instanceof GnoReadError) {
            throw new AgreementReadError(cause.code, cause.message, { cause });
        }
        throw cause;
    }
}
