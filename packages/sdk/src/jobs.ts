import type {GnoRead, GnoReader} from "./realms.js";

export interface JobReadAdapter<Job, Path extends string = string> {
  readonly realm: Path;
  decode(read: GnoRead<Path>, id: number): Job | null;
}

export function createJobReader<Job, Path extends string>(
  reader: Pick<GnoReader, "render">,
  adapter: JobReadAdapter<Job, Path>,
) {
  return async (id: number, signal?: AbortSignal): Promise<Job | null> => {
    if (!Number.isSafeInteger(id) || id < 1) {
      throw new RangeError("Job id must be a positive safe integer");
    }
    const read = await reader.render(adapter.realm, String(id), signal);
    return adapter.decode(read, id);
  };
}
