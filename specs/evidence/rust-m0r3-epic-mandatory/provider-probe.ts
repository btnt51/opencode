// Offline production observation: imports and snapshot normalization, never inference.
import { createRequire } from "node:module"
import { pathToFileURL } from "node:url"

const checkout = process.argv[2]
if (!checkout) throw new Error("usage: provider-probe.ts PINNED_CHECKOUT")
const require = createRequire(`${checkout}/packages/core/package.json`)
const { Effect } = await import(require.resolve("effect"))
const { ModelsDev } = await import(pathToFileURL(require.resolve("@opencode/core/models-dev")).href)
const snapshot = await Bun.file(`${checkout}/packages/core/src/models-dev/snapshot.txt`).text()
const normalized = await Effect.runPromise(ModelsDev.decodeSnapshot(snapshot))
const manifest = await Bun.file(`${checkout}/packages/ai/package.json`).json()
const imports = []
for (const path of Object.keys(manifest.exports).sort()) {
  const specifier = manifest.name + (path === "." ? "" : path.slice(1))
  const resolved = require.resolve(specifier)
  const exports = await import(pathToFileURL(resolved).href)
  imports.push({ path, specifier, resolved: resolved.replace(checkout + "/", ""), exports: Object.keys(exports).sort().map((name) => ({ name, type: typeof exports[name] })) })
}
console.log(JSON.stringify({ schemaVersion: 1, revision: "ec718a9f9ea590753fd6c88721eff165a9c8a7b7", operation: "public exports imported and ModelsDev.decodeSnapshot executed on bundled snapshot", scope: "Linux ARM64 offline; module evaluation and source normalization only; no model request or credential discovery", rawProviderCount: Object.keys(JSON.parse(snapshot)).length, imports, normalized }))
