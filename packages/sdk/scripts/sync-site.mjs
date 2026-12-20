import {mkdir, readFile, writeFile} from "node:fs/promises";

const files = [
  "index.js", "catalogue.js", "catalogue.generated.js", "networks.js",
  "jobs.js", "realms.js", "patterns/agreement.js",
];
const source = new URL("../dist/", import.meta.url);
const site = new URL("../../../docs/sdk/", import.meta.url);
const check = process.argv.includes("--check");

for (const file of files) {
  const content = await readFile(new URL(file, source));
  const target = new URL(file, site);
  if (check) {
    if (!content.equals(await readFile(target))) throw new Error(`Stale Pages SDK: ${file}`);
  } else {
    await mkdir(new URL(".", target), {recursive: true});
    await writeFile(target, content);
  }
}
console.log(`${files.length} Pages SDK modules ${check ? "checked" : "synced"}`);
