import { createRequire } from "node:module"
import { writeFileSync } from "node:fs"
import { join } from "node:path"
import { fileURLToPath } from "node:url"
import { installProvenance } from "./session-corpus/provenance"
const root = process.env.M0E_BASELINE_ROOT ?? fileURLToPath(new URL("../../", import.meta.url))
const provenance = installProvenance(root)
const require = createRequire(join(root, "packages/cli/package.json"))
const { ensureSolidTransformPlugin } = await import(require.resolve("@opentui/solid/bun-plugin"))
ensureSolidTransformPlugin()
process.on("exit", (code) => {
  if (code === 0 && process.env.M0E_EVIDENCE) writeFileSync(process.env.M0E_EVIDENCE, JSON.stringify(provenance.entries()))
})
await import(provenance.verify(join(root, "packages/cli/src/index.ts")))
