import { createRequire } from "node:module"
const require = createRequire(new URL("../../packages/cli/package.json", import.meta.url))
const { ensureSolidTransformPlugin } = await import(require.resolve("@opentui/solid/bun-plugin"))
ensureSolidTransformPlugin()
await import(new URL("../../packages/cli/src/index.ts", import.meta.url).href)
