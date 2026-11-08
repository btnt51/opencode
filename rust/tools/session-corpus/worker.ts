import { createInterface } from "node:readline"
import { appendFileSync, realpathSync, readFileSync } from "node:fs"
import { dirname, isAbsolute, join, relative } from "node:path"
import { fileURLToPath } from "node:url"
import { createRequire } from "node:module"

const root = realpathSync(process.env.M0E_BASELINE_ROOT!)
const evidence = process.env.M0E_EVIDENCE!
const diagnostic = process.env.M0E_DIAGNOSTIC!
const mark = (event: string) => appendFileSync(diagnostic, JSON.stringify({ event, at: performance.now() }) + "\n")
const loaded = new Map<string, { path: string; realpath: string; sha256: string }>()
const commit = "3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a"
const objectFormat = Bun.spawnSync(["git", "rev-parse", "--show-object-format"], { cwd: root })
if (objectFormat.exitCode || objectFormat.stdout.toString().trim() !== "sha1") throw new Error("BASELINE_IDENTITY")
const listing = Bun.spawnSync(["git", "ls-tree", "-rz", commit], { cwd: root })
if (listing.exitCode) throw new Error("BASELINE_IDENTITY")
const blobs = new Map(listing.stdout.toString().split("\0").filter(Boolean).map((entry) => {
  const tab = entry.indexOf("\t")
  const header = entry.slice(0, tab).split(" ")
  return [entry.slice(tab + 1), header[1] === "blob" ? header[2] : ""]
}))
const verify = (path: string) => {
  const canonical = realpathSync(path)
  if (!canonical.startsWith(root + "/")) throw new Error("BASELINE_IMPORT_ESCAPE")
  if (canonical.includes("/node_modules/")) return canonical
  if (loaded.has(canonical)) return canonical
  const bytes = readFileSync(canonical)
  const expected = blobs.get(relative(root, canonical))
  if (!expected) throw new Error("BASELINE_IDENTITY")
  const actual = new Bun.CryptoHasher("sha1").update(`blob ${bytes.length}\0`).update(bytes).digest("hex")
  if (actual !== expected) throw new Error("BASELINE_DIRTY")
  const sha256 = new Bun.CryptoHasher("sha256").update(bytes).digest("hex")
  loaded.set(canonical, { path: canonical, realpath: canonical, sha256 })
  return canonical
}
let resolving = false
Bun.plugin({
  name: "m0e-native-provenance",
  setup(builder) {
    builder.onResolve({ filter: /.*/ }, (args) => {
      if (resolving || args.path.startsWith("node:") || args.path === "bun") return
      resolving = true
      try {
        const request = args.path.startsWith("file:") ? fileURLToPath(args.path) : args.path
        const path = Bun.resolveSync(request, args.importer ? dirname(args.importer) : root)
        if (!isAbsolute(path)) return
        const canonical = realpathSync(path)
        const workspace = args.path.startsWith("@opencode/") || path.startsWith(root + "/packages/") ||
          (args.importer.startsWith(root + "/packages/") && !path.includes("/node_modules/"))
        if (workspace) verify(path)
        return { path: canonical }
      } finally {
        resolving = false
      }
    })
  },
})
mark("provenance.ready")
process.on("beforeExit", () => mark("beforeExit"))
process.on("exit", () => mark("exit"))
process.stdin.on("end", () => mark("stdin.end"))
process.stdin.on("close", () => mark("stdin.close"))
console.log = console.error
const require = createRequire(join(root, "packages/server/package.json"))
const { Effect, Scope, Exit } = await import(require.resolve("effect"))
const { OpenCode } = await import(verify(join(root, "packages/sdk/src/index.ts")))
const { ServerFetch } = await import(verify(join(root, "packages/server/src/fetch.ts")))
const directory = process.env.OPENCODE_TEST_HOME!
const options = {
  database: { path: join(directory, "session.sqlite") },
  config: { directory, project: false, content: "{}" },
  models: { fetch: false },
  fs: { filewatcher: false, fff: false },
  ...(process.env.M0E_RETAIN_EVENTS === "true" ? { events: { persist: true } } : {}),
}
const sdk = await OpenCode.create({ ...options, database: { path: ":memory:" } })
const scope = await Effect.runPromise(Scope.make())
const password = crypto.randomUUID()
const handler = await Effect.runPromise(ServerFetch.make({ ...options, password }).pipe(Scope.provide(scope)))
await Bun.write(evidence, JSON.stringify([...loaded.values()].sort((a, b) => a.path < b.path ? -1 : a.path > b.path ? 1 : 0)))
const write = (value: unknown) => new Promise<void>((resolve, reject) => {
  mark("ack.write")
  process.stdout.write(JSON.stringify(value) + "\n", (error) => {
    mark("ack.callback")
    if (error) return reject(error)
    resolve()
  })
})
const reader = createInterface({ input: process.stdin, crlfDelay: Infinity })
mark("ready")
await write({ ready: true, options })
for await (const line of reader) {
  mark("stdin.data")
  const request = JSON.parse(line)
  if (request.op === "close") {
    mark("close.parsed")
    mark("scope.close.start")
    await Effect.runPromise(Scope.close(scope, Exit.void))
    await sdk.close()
    mark("scope.close.end")
    await write({ id: request.id, ok: true })
    reader.close()
    process.stdin.pause()
    break
  }
  const response = await handler(new Request(`http://localhost${request.path}`, {
    method: request.method,
    headers: { authorization: `Basic ${btoa(`opencode:${password}`)}`, "content-type": "application/json" },
    body: request.body === undefined ? undefined : JSON.stringify(request.body),
  }))
  const text = await response.text()
  await write({ id: request.id, status: response.status, body: text ? response.headers.get("content-type")?.includes("json") ? JSON.parse(text) : text : null })
}
