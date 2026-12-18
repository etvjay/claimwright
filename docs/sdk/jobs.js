export function createJobReader(reader, adapter) {
    return async (id, signal) => {
        if (!Number.isSafeInteger(id) || id < 1) {
            throw new RangeError("Job id must be a positive safe integer");
        }
        const read = await reader.render(adapter.realm, String(id), signal);
        return adapter.decode(read, id);
    };
}
