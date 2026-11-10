import { readFileSync, statSync, chmodSync, realpathSync, openSync, writeFileSync, closeSync } from "node:fs"
import { join, relative } from "node:path"
import type { BunPlugin } from "bun"
import { configuration, hash, digest } from "./configuration"

// This worker is launched only by the build stage, inside its containment boundary.
const [root, output, id, sourceFile] = process.argv.slice(2)
if (!root || !output || (id !== "a" && id !== "b") || !sourceFile) throw new Error("invalid build worker invocation")
// Append each completed observation before allowing its loader to continue. A killed
// compiler leaves a genuine journal prefix, independently recovered by the supervisor.
const journal = openSync(join(output, `${id}.journal.jsonl`), "ax", 0o600)
function append(kind: "input" | "plugin", value: unknown) {
  writeFileSync(journal, JSON.stringify({ kind, value }) + "\n")
}
const sources: { path: string; git_blob: string }[] = JSON.parse(readFileSync(sourceFile, "utf8"))
const blobs = new Map(sources.map((item) => [item.path, item.git_blob]))
const { createSolidTransformPlugin } = await import(Bun.resolveSync("@opentui/solid/bun-plugin", join(root, "packages/cli")))
const { buildAppArchive } = await import(join(root, "packages/cli/script/app-assets.ts"))
const archive = await buildAppArchive("dev", { skipBuild: true })
if (archive !== "{}") throw new Error("official empty archive changed")
const { resolveOpencodePty } = await import(join(root, "packages/cli/script/opencode-pty.ts"))
const { verifyArtifact, verifySimulationGraph } = await import(join(root, "packages/cli/script/verify-artifact.ts"))
const pty = await resolveOpencodePty({ platform: "linux", arch: "arm64", libc: "glibc" })
if (!pty) throw new Error("required PTY asset unavailable")
const inputs = new Map<string, { path: string; kind: "workspace" | "dependency" | "native" | "virtual"; sha256: string; size: number; git_blob: string | null }>()
function record(path: string, virtual?: string) {
  if (virtual !== undefined) {
    const input = { path, kind: "virtual" as const, sha256: hash(virtual), size: Buffer.byteLength(virtual), git_blob: null }
    if (!inputs.has(`${path}\0virtual`)) append("input", input)
    inputs.set(`${path}\0virtual`, input)
    return
  }
  const canonical = realpathSync(path)
  const bytes = readFileSync(canonical)
  const git_blob = blobs.get(relative(root, canonical)) ?? null
  const kind = git_blob ? "workspace" : /\.(node|so|wasm)$/.test(canonical) || canonical === pty.source ? "native" : "dependency"
  const input = { path: canonical, kind, sha256: hash(bytes), size: bytes.length, git_blob } as const
  if (!inputs.has(`${canonical}\0${kind}`)) append("input", input)
  inputs.set(`${canonical}\0${kind}`, input)
}
const graph = new Set<string>()
const observer: BunPlugin = {
  name: "opencode-simulation-graph",
  setup(build) {
    build.onLoad({ filter: /packages[/\\]simulation[/\\]src[/\\](frontend[/\\](simulation|server)|control-server)\.ts$/ }, (args) => void graph.add(args.path))
  },
}
const app: BunPlugin = {
  name: "opencode-app-assets",
  setup(build) {
    build.onLoad({ filter: /.*/ }, (args) => {
      if (args.namespace !== "file") return
      record(args.path)
      graph.add(args.path)
    })
    build.onResolve({ filter: /^virtual:opencode-app-assets$/ }, () => ({ path: "opencode-app-assets", namespace: "opencode" }))
    build.onLoad({ filter: /^opencode-app-assets$/, namespace: "opencode" }, () => {
      record("virtual:opencode-app-assets", `export default ${archive}`)
      return { loader: "js", contents: `export default ${archive}` }
    })
  },
}
const solid = createSolidTransformPlugin()
const parcel: BunPlugin = {
  name: "parcel-watcher-binding",
  setup(build) {
    build.onLoad({ filter: /filesystem[/\\]watcher-binding\.ts$/ }, (args) => {
      record(args.path)
      return { loader: "js", contents: 'export default () => require("@parcel/watcher-linux-arm64-glibc")' }
    })
  },
}
const embedding: BunPlugin = {
  name: "opencode-pty-binary",
  setup(build) {
    build.onLoad({ filter: /persistent-pty[/\\]pty-binding\.ts$/ }, (args) => {
      record(args.path)
      record(pty.source)
      return { loader: "js", contents: `import file from ${JSON.stringify(pty.source)} with { type: "file" }\nexport default { path: file, version: ${JSON.stringify(pty.version)}, sha256: ${JSON.stringify(pty.sha256)} }` }
    })
  },
}
const config = configuration(root, output, id)
const plugins = [
  { role: "app-assets", name: app.name, entrypoint: join(root, "packages/cli/script/app-assets.ts") },
  { role: "solid-transform", name: solid.name, entrypoint: Bun.resolveSync("@opentui/solid/bun-plugin", join(root, "packages/cli")) },
  { role: "parcel-binding", name: parcel.name, entrypoint: join(root, "packages/cli/script/build.ts") },
  { role: "pty-embedding", name: embedding.name, entrypoint: join(root, "packages/cli/script/opencode-pty.ts") },
  { role: "simulation-graph", name: observer.name, entrypoint: join(root, "packages/cli/script/verify-artifact.ts") },
].map((item) => ({ ...item, sha256: hash(readFileSync(item.entrypoint)) }))
const started = performance.now()
const result = await Bun.build({
  entrypoints: config.entrypoints, tsconfig: config.tsconfig, target: "bun", format: "esm", minify: true,
  bytecode: true, sourcemap: "inline", splitting: true, external: ["node-gyp"],
  // Passive input instrumentation is registered by the first official plugin setup.
  plugins: [app, solid, parcel, embedding, observer].map((plugin, index) => ({
    ...plugin,
    setup(build) {
      append("plugin", plugins[index])
      return plugin.setup(build)
    },
  })),
  // Bun validates an explicitly present executablePath even when its value is undefined.
  compile: {
    autoloadBunfig: config.compile.autoloadBunfig,
    autoloadDotenv: config.compile.autoloadDotenv,
    autoloadTsconfig: config.compile.autoloadTsconfig,
    autoloadPackageJson: config.compile.autoloadPackageJson,
    target: "bun-linux-arm64",
    outfile: config.compile.outfile,
    execArgv: config.compile.execArgv,
    windows: config.compile.windows,
  },
  define: Object.fromEntries(config.define.map((item) => [item.name, item.literal])),
})
for (const log of result.logs) console.error(String(log))
if (!result.success) process.exit(1)
verifySimulationGraph(graph)
await verifyArtifact(config.compile.outfile)
chmodSync(config.compile.outfile, 0o755)
const ordered = [...inputs.values()].sort((a, b) => a.path < b.path ? -1 : a.path > b.path ? 1 : a.kind < b.kind ? -1 : a.kind > b.kind ? 1 : 0)
await Bun.write(join(output, `${id}.record.json`), JSON.stringify({
  id: `BUILD:${id}`, profile_id: id, status: "complete", configuration: config, plugins, inputs: ordered,
  input_manifest_sha256: digest(ordered), stdout_base64: "", stderr_base64: "", exit_code: 0, signal: null,
  timed_out: false, output_limited: false, elapsed_ms: Math.floor(performance.now() - started),
  artifact: { path: config.compile.outfile, sha256: hash(readFileSync(config.compile.outfile)), size: statSync(config.compile.outfile).size, mode: 493 },
}, null, 2) + "\n")

closeSync(journal)
