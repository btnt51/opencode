import { createRequire } from "node:module"
import { join } from "node:path"
import { fileURLToPath } from "node:url"
const root = process.env.M0E_BASELINE_ROOT ?? fileURLToPath(new URL("../../", import.meta.url))
const require = createRequire(join(root, "packages/cli/package.json"))
const { ensureSolidTransformPlugin } = await import(require.resolve("@opentui/solid/bun-plugin"))
ensureSolidTransformPlugin()
await import(join(root, "packages/cli/src/index.ts"))
