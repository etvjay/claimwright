export class GnoReadError extends Error {
    code;
    constructor(code, message, options) {
        super(message, options);
        this.code = code;
        this.name = "GnoReadError";
    }
}
const realmPath = /^gno\.land\/r(?:\/[a-zA-Z0-9_-]+){2,}$/;
const packagePath = /^gno\.land\/[pr](?:\/[a-zA-Z0-9_-]+){2,}$/;
const fileName = /^[a-zA-Z0-9_-][a-zA-Z0-9_.-]*$/;
export function createGnoReader(network, { fetch: request = globalThis.fetch } = {}) {
    const { chainId, rpc } = network;
    const endpoint = new URL(rpc);
    if (!chainId.trim() || !["https:", "http:"].includes(endpoint.protocol) ||
        endpoint.username || endpoint.password || endpoint.search || endpoint.hash) {
        throw new TypeError("Expected a chain ID and an HTTP(S) RPC base URL without credentials");
    }
    endpoint.pathname = endpoint.pathname.replace(/\/$/, "") + "/abci_query";
    async function query(operation, path, payload, signal = AbortSignal.timeout(10_000)) {
        const url = new URL(endpoint);
        const bytes = new TextEncoder().encode(payload);
        const hex = Array.from(bytes, value => value.toString(16).padStart(2, "0")).join("");
        url.search = new URLSearchParams({ path: JSON.stringify(operation), data: "0x" + hex }).toString();
        let response;
        try {
            response = await request(url, { signal });
            if (!response.ok)
                throw new Error(`HTTP ${response.status}`);
        }
        catch (cause) {
            throw new GnoReadError("rpc", "Could not read from the Gno RPC", { cause });
        }
        let reply;
        try {
            reply = await response.json();
        }
        catch (cause) {
            throw new GnoReadError("malformed", "Gno RPC did not return JSON", { cause });
        }
        const result = reply?.result?.response?.ResponseBase;
        if (reply?.error != null || result?.Error != null) {
            throw new GnoReadError("rpc", "Gno RPC refused the query");
        }
        if (typeof result?.Data !== "string") {
            throw new GnoReadError("malformed", "Gno RPC response is missing text data");
        }
        let text;
        try {
            text = new TextDecoder("utf-8", { fatal: true }).decode(Uint8Array.from(atob(result.Data), char => char.charCodeAt(0)));
        }
        catch (cause) {
            throw new GnoReadError("malformed", "Gno RPC response is not base64 UTF-8", { cause });
        }
        return { text, source: { chainId, packagePath: path, rpcUrl: url.href } };
    }
    return {
        async render(path, argument = "", signal) {
            if (!realmPath.test(path))
                throw new TypeError("Expected a Gno realm path");
            return query("vm/qrender", path, path + ":" + argument, signal);
        },
        async readFile(path, file, signal) {
            if (!packagePath.test(path) || !fileName.test(file)) {
                throw new TypeError("Expected a Gno package path and a single file name");
            }
            return query("vm/qfile", path, path + "/" + file, signal);
        },
    };
}
