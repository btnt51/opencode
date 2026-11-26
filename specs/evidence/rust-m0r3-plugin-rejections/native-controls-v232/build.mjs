import path from "node:path"

const [checkout, stage] = process.argv.slice(2)
const desktop = path.join(checkout, "packages/desktop/src/main")
const paths = new Map([
  ["fixture:host", path.join(desktop, "plugin/host.ts")],
  ["fixture:state", path.join(desktop, "storage/state.ts")],
  ["fixture:database", path.join(desktop, "storage/database.ts")],
  ["fixture:sink", path.join(desktop, "ipc-events.ts")],
  ["@opencode/gui-plugins/main", path.join(stage, "builtins.ts")],
])
await Bun.write(path.join(stage, "builtins.ts"), [
  'import { primary, child } from "./plugin.ts"',
  'export const builtins = [{id:"he-native", mainEntry:async()=>({default:primary})},',
  '{id:"he-native.child", mainEntry:async()=>({default:child})}]',
].join("\n"))
const result = await Bun.build({
  entrypoints: [path.join(stage, "main.ts")], outdir: stage, naming: "main.mjs", target: "node",
  format: "esm", external: ["electron"],
  define: { "import.meta.env.OPENCODE_CHANNEL": '"dev"', "import.meta.env.OPENCODE_VERSION": '"2.3.2"' },
  plugins: [{
    name: "pinned-electron-host-with-test-entries",
    setup(builder) {
      builder.onResolve({ filter: /^(?:fixture:|@opencode\/gui-plugins\/main$)/ },
        ({ path: id }) => ({ path: paths.get(id) }))
    },
  }],
})
if (!result.success) {
  for (const message of result.logs) console.error(message)
  process.exitCode = 1
}
