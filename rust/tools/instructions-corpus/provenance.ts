import { realpathSync, readFileSync } from "node:fs"
import { dirname, isAbsolute, relative } from "node:path"
import { fileURLToPath } from "node:url"

export function installProvenance(input: string) {
const root = realpathSync(input)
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
  name: "m0f-instructions-provenance",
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
return { verify, entries: () => [...loaded.values()].sort((a, b) => a.path < b.path ? -1 : a.path > b.path ? 1 : 0) }
}
