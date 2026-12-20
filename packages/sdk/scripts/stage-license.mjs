import {copyFile} from "node:fs/promises";
import {join} from "node:path";
import {fileURLToPath} from "node:url";

const packageDir = fileURLToPath(new URL("../", import.meta.url));
const repo = fileURLToPath(new URL("../../../", import.meta.url));

// npm only ships a licence placed at the package root, so copy the repo's single copy here.
await copyFile(join(repo, "LICENSE"), join(packageDir, "LICENSE"));
