import { realpathSync, readFileSync } from "node:fs"
import { dirname, isAbsolute, join, relative } from "node:path"
import { fileURLToPath } from "node:url"

export function installProvenance(input: string) {
  const root = realpathSync(input)
  const loaded = new Map<string, { path: string; realpath: string; sha256: string }>()
  const commit = "3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a"
  const objectFormat = Bun.spawnSync(["git", "rev-parse", "--show-object-format"], { cwd: root })
  if (objectFormat.exitCode || objectFormat.stdout.toString().trim() !== "sha1") throw new Error("BASELINE_IDENTITY")
  const listing = Bun.spawnSync(["git", "ls-tree", "-rz", commit], { cwd: root })
  if (listing.exitCode) throw new Error("BASELINE_IDENTITY")
  const blobs = new Map(
    listing.stdout
      .toString()
      .split("\0")
      .filter(Boolean)
      .map((entry) => {
        const tab = entry.indexOf("\t")
        const header = entry.slice(0, tab).split(" ")
        return [entry.slice(tab + 1), header[1] === "blob" ? header[2] : ""]
      }),
  )
  const verify = (path: string) => {
    const canonical = realpathSync(path)
    const source = canonical.startsWith(root + "/")
      ? relative(root, canonical).replace(/[^a-zA-Z0-9._/@+-]/g, "?")
      : "outside-baseline"
    if (!canonical.startsWith(root + "/"))
      throw new Error(`BASELINE_IMPORT_ESCAPE source=${source} reason=outside-baseline`)
    if (canonical.includes("/node_modules/"))
      throw new Error(`BASELINE_IMPORT_ESCAPE source=${source} reason=dependency-directory`)
    if (loaded.has(canonical)) return canonical
    const bytes = readFileSync(canonical)
    const expected = blobs.get(relative(root, canonical))
    if (!expected) throw new Error(`BASELINE_IDENTITY source=${source} reason=unpinned-source`)
    const actual = new Bun.CryptoHasher("sha1").update(`blob ${bytes.length}\0`).update(bytes).digest("hex")
    if (actual !== expected) throw new Error(`BASELINE_DIRTY source=${source} reason=blob-mismatch`)
    const sha256 = new Bun.CryptoHasher("sha256").update(bytes).digest("hex")
    loaded.set(canonical, { path: canonical, realpath: canonical, sha256 })
    return canonical
  }
  const manifest = JSON.parse(readFileSync(verify(join(root, "package.json")), "utf8")) as {
    workspaces: string[] | { packages: string[] }
  }
  const patterns = (Array.isArray(manifest.workspaces) ? manifest.workspaces : manifest.workspaces.packages).map(
    (glob) =>
      new RegExp(
        "^" +
          glob
            .split("/")
            .map((part) => (part === "*" ? "[^/]+" : part.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")))
            .join("/") +
          "/package\.json$",
      ),
  )
  const workspaces = [...blobs.keys()]
    .filter((path) => patterns.some((pattern) => pattern.test(path)))
    .map((path) => {
      const manifest = JSON.parse(readFileSync(verify(join(root, path)), "utf8")) as { name: string }
      return { name: manifest.name, directory: join(root, dirname(path)) }
    })
  if (!workspaces.length) throw new Error("BASELINE_IDENTITY reason=workspace-manifests-unavailable")
  const sourceWorkspace = (path: string) =>
    !path.includes("/node_modules/") && workspaces.some((workspace) => path.startsWith(workspace.directory + "/"))
  const requestedWorkspace = (request: string) => {
    const boundary = request.lastIndexOf("/node_modules/")
    const name = boundary === -1 ? request : request.slice(boundary + "/node_modules/".length)
    return workspaces.some((workspace) => name === workspace.name || name.startsWith(workspace.name + "/"))
  }
  let resolving = false
  Bun.plugin({
    name: "m0g-execution-provenance",
    setup(builder) {
      builder.onResolve({ filter: /.*/ }, (args) => {
        if (resolving || args.path.startsWith("node:") || args.path === "bun") return
        resolving = true
        try {
          const request = args.path.startsWith("file:") ? fileURLToPath(args.path) : args.path
          const path = Bun.resolveSync(request, args.importer ? dirname(args.importer) : root)
          if (!isAbsolute(path)) return
          const canonical = realpathSync(path)
          const workspace =
            requestedWorkspace(request) ||
            sourceWorkspace(canonical) ||
            (args.importer && sourceWorkspace(realpathSync(args.importer)) && request.startsWith("."))
          if (workspace) verify(path)
          return { path: canonical }
        } finally {
          resolving = false
        }
      })
    },
  })
  return {
    verify,
    entries: () => [...loaded.values()].sort((a, b) => (a.path < b.path ? -1 : a.path > b.path ? 1 : 0)),
  }
}
