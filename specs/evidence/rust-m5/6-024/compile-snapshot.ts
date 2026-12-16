// Build the complete release catalog from the upstream static snapshot.
// Run with Bun, passing the absolute path of a checkout with the pinned Core sources.
import { createRequire } from "node:module"
import { pathToFileURL } from "node:url"

const checkout = process.argv[2]
if (!checkout) throw new Error("usage: compile-snapshot.ts PINNED_CHECKOUT")
const require = createRequire(`${checkout}/packages/core/package.json`)
const { Effect } = await import(require.resolve("effect"))
const { ModelsDev } = await import(pathToFileURL(require.resolve("@opencode/core/models-dev")).href)
const input = await Bun.file(`${checkout}/packages/core/src/models-dev/snapshot.txt`).text()
if (new Bun.CryptoHasher("sha1").update(`blob ${Buffer.byteLength(input)}\0`).update(input).digest("hex") !== "a3f790d8a5ab25e8af831afba69940c2f98ed602") {
  throw new Error("The snapshot does not match the pinned 2.3.2 input")
}
console.log(JSON.stringify(await Effect.runPromise(ModelsDev.decodeSnapshot(input))))
