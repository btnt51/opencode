import { lstatSync, readFileSync, readlinkSync, realpathSync, existsSync } from "node:fs"
import { dirname, isAbsolute, join, relative, resolve } from "node:path"
import { builtinModules } from "node:module"
import ts from "typescript"

export const commit = "3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a"
export class Failure extends Error {
  constructor(readonly code: string) { super(code) }
}
const sha = (bytes: Uint8Array | string) => new Bun.CryptoHasher("sha256").update(bytes).digest("hex")

export const verifiedSources = new WeakMap<object, { path: string; mode: string; git_blob: string; sha256: string }[]>()

export function identity(input: string, state: boolean | "service" = false) {
  const root = realpathSync(input)
  const git = (...args: string[]) => {
    const result = Bun.spawnSync(["/usr/bin/git", ...args], {
      cwd: root, env: { PATH: "/usr/bin:/bin", HOME: "/nonexistent", GIT_CONFIG_NOSYSTEM: "1", GIT_CONFIG_GLOBAL: "/dev/null" },
      stdin: "ignore", timeout: 15000, maxBuffer: 1048576,
    })
    if (result.exitCode !== 0 || result.signalCode) throw new Failure("baseline_unavailable")
    return result.stdout.toString()
  }
  const tree = git("rev-parse", `${commit}^{tree}`).trim()
  const records = git("ls-tree", "-rz", commit).split("\0").filter(Boolean).map((entry) => {
    const tab = entry.indexOf("\t")
    const [mode, type, blob] = entry.slice(0, tab).split(" ")
    const path = entry.slice(tab + 1)
    if (type !== "blob" || !["100644", "100755", "120000"].includes(mode!)) throw new Failure("identity_unverified")
    const target = join(root, path)
    // Resolve parents only: symlink identity is its target text, never its referent.
    if (!realpathSync(dirname(target)).startsWith(root + "/") && realpathSync(dirname(target)) !== root) throw new Failure("identity_unverified")
    const stat = lstatSync(target)
    const bytes = mode === "120000" ? readlinkSync(target, { encoding: "buffer" }) : readFileSync(target)
    if (mode === "120000" ? !stat.isSymbolicLink() : !stat.isFile() || Boolean(stat.mode & 0o111) !== (mode === "100755")) throw new Failure("identity_unverified")
    if (new Bun.CryptoHasher("sha1").update(`blob ${bytes.length}\0`).update(bytes).digest("hex") !== blob) throw new Failure("identity_unverified")
    return { path, mode: mode!, git_blob: blob!, sha256: sha(bytes) }
  }).sort((a, b) => a.path < b.path ? -1 : a.path > b.path ? 1 : 0)
  if (records.length !== 7908 || records.filter((x) => x.mode === "100644").length !== 7816 || records.filter((x) => x.mode === "100755").length !== 34 || records.filter((x) => x.mode === "120000").length !== 58) throw new Failure("identity_unverified")
  const paths = new Set(records.map((x) => x.path))
  const rootManifest = JSON.parse(readFileSync(join(root, "package.json"), "utf8"))
  const patterns: string[] = Array.isArray(rootManifest.workspaces) ? rootManifest.workspaces : rootManifest.workspaces?.packages
  if (!Array.isArray(patterns) || !patterns.every((pattern) => typeof pattern === "string")) throw new Failure("identity_unverified")
  const workspaceManifests = new Map(records.filter((record) => record.mode !== "120000" && record.path.endsWith("/package.json") && patterns.some((pattern) => new Bun.Glob(`${pattern}/package.json`).match(record.path))).map((record) => {
    const manifest = JSON.parse(readFileSync(join(root, record.path), "utf8"))
    if (typeof manifest.name !== "string" || !manifest.name) throw new Failure("identity_unverified")
    return [manifest.name as string, record.path] as const
  }))
  const dependencies = new Map<string, { specifier: string; from: string; resolved: string; realpath: string; package: string; version: string | null; sha256: string }>()
  const recordDependency = (specifier: string, from: string) => {
  const resolved = Bun.resolveSync(specifier, from)
  if (!isAbsolute(resolved)) throw new Failure("identity_unverified")
  const realpath = realpathSync(resolved)
  const workspace = paths.has(relative(root, realpath))
  const packageFile = (() => {
    if (!workspace) {
      const boundary = realpath.lastIndexOf("/node_modules/")
      if (boundary === -1) throw new Failure("identity_unverified")
      const components = realpath.slice(boundary + "/node_modules/".length).split("/")
      const count = components[0]?.startsWith("@") ? 2 : 1
      if (components.length < count || components.slice(0, count).some((part) => !part)) throw new Failure("identity_unverified")
      return join(realpath.slice(0, boundary), "node_modules", ...components.slice(0, count), "package.json")
    }
    for (let directory = dirname(realpath); ; directory = dirname(directory)) {
      if (existsSync(join(directory, "package.json"))) return join(directory, "package.json")
      if (dirname(directory) === directory) throw new Failure("identity_unverified")
    }
  })()
  const pkg: unknown = JSON.parse(readFileSync(packageFile, "utf8"))
  if (!pkg || typeof pkg !== "object" || !("name" in pkg) || typeof pkg.name !== "string" || !pkg.name) throw new Failure("identity_unverified")
  const version = Object.hasOwn(pkg, "version") && "version" in pkg ? pkg.version : null
  if (Object.hasOwn(pkg, "version") ? typeof version !== "string" || !version : !workspace || workspaceManifests.get(pkg.name) !== relative(root, realpathSync(packageFile))) throw new Failure("identity_unverified")
  const requestedPackage = specifier.startsWith("@") ? specifier.split("/").slice(0, 2).join("/") : specifier.split("/")[0]!
  if (!workspace && (workspaceManifests.has(requestedPackage) || workspaceManifests.has(pkg.name) || specifier.startsWith(".") || specifier.startsWith("/") || specifier.startsWith("#"))) throw new Failure("identity_unverified")
  dependencies.set(`${from}\0${specifier}`, { specifier, from, resolved, realpath, package: pkg.name, version: version as string | null, sha256: sha(readFileSync(realpath)) })
  if (workspace) visit(realpath)
  }
  const visited = new Set<string>()
  const visit = (file: string) => {
    const canonical = realpathSync(file)
    if (visited.has(canonical)) return
    if (!paths.has(relative(root, canonical))) throw new Failure("identity_unverified")
    visited.add(canonical)
    if (!/\.[cm]?[jt]sx?$/.test(canonical)) return
    const source = ts.createSourceFile(canonical, readFileSync(canonical, "utf8"), ts.ScriptTarget.Latest, true)
    for (const statement of source.statements) {
      if (!ts.isImportDeclaration(statement) && !ts.isExportDeclaration(statement)) continue
      if (ts.isImportDeclaration(statement) && (statement.importClause?.isTypeOnly || (statement.importClause?.namedBindings && ts.isNamedImports(statement.importClause.namedBindings) && !statement.importClause.name && statement.importClause.namedBindings.elements.length > 0 && statement.importClause.namedBindings.elements.every((x) => x.isTypeOnly)))) continue
      if (ts.isExportDeclaration(statement) && (statement.isTypeOnly || (statement.exportClause && ts.isNamedExports(statement.exportClause) && statement.exportClause.elements.length > 0 && statement.exportClause.elements.every((x) => x.isTypeOnly)))) continue
      if (!statement.moduleSpecifier || !ts.isStringLiteral(statement.moduleSpecifier)) continue
      const specifier = statement.moduleSpecifier.text
      if (specifier === "bun" || specifier.startsWith("bun:") || specifier.startsWith("node:") || builtinModules.includes(specifier)) continue
      const from = dirname(canonical)
      recordDependency(specifier, from)
    }
  }
  if (!["packages/cli/bunfig.toml", "packages/cli/tsconfig.json"].every((path) => paths.has(path))) throw new Failure("identity_unverified")
  visit(join(root, "packages/cli/src/index.ts"))
  if (state) {
    for (const path of (state === "service" ? ["service/get", "service/set", "service/status", "service/stop", "debug/paths"] : ["service/get", "service/set", "service/unset", "debug/paths"])) visit(join(root, `packages/cli/src/commands/handlers/${path}.ts`))
  }
  recordDependency("@opentui/solid/preload", join(root, "packages/cli"))
  recordDependency("@tsconfig/bun/tsconfig.json", join(root, "packages/cli"))
  if (!isAbsolute(process.execPath) || resolve(process.execPath) !== process.execPath) throw new Failure("identity_unverified")
  const result = {
    baseline_commit: commit, baseline_root: root, tree,
    source_manifest: { count: records.length, sha256: sha(JSON.stringify(records) + "\n") },
    lockfile_sha256: sha(readFileSync(join(root, "bun.lock"))),
    bun: { path: process.execPath, sha256: sha(readFileSync(process.execPath)), version: Bun.version },
    resolved_dependencies: [...dependencies.values()].sort((a, b) => a.from < b.from ? -1 : a.from > b.from ? 1 : a.specifier < b.specifier ? -1 : a.specifier > b.specifier ? 1 : 0),
    build_profile: { cli_name: "opencode", version: "local", channel: "local", artifact: "cli", conditions: "bun-default", preload: ["@opentui/solid/preload"], define: false, bun_config: { source: join(root, "packages/cli/bunfig.toml"), effective: "/sandbox/cwd/bunfig.toml", sha256: sha(readFileSync(join(root, "packages/cli/bunfig.toml"))) }, tsconfig: { source: join(root, "packages/cli/tsconfig.json"), effective: "/sandbox/cwd/tsconfig.json", sha256: sha(readFileSync(join(root, "packages/cli/tsconfig.json"))) }, node_modules: { source: join(root, "packages/cli/node_modules"), effective: "/sandbox/cwd/node_modules", readonly: true } },
    verified: true,
  }
  if (state === true) {
    const normalized = result.resolved_dependencies.map((record) => Object.fromEntries(Object.entries(record).map(([key, value]) => [key, typeof value === "string" ? value.replaceAll(root, "B") : value])))
    if (result.resolved_dependencies.length !== 134 || visited.size !== 55 || new Set(result.resolved_dependencies.map((record) => record.package)).size !== 17 || sha(JSON.stringify(normalized) + "\n") !== "ba25631b1fb938482e8ac9366dc79ebaa44b0fbfb827c0df140eb792b48bb7e3") throw new Failure("identity_unverified")
  }
  if (state === "service") {
    const profile = result.build_profile
    const service = {
      baseline_commit: result.baseline_commit, baseline_root: result.baseline_root, tree: result.tree,
      source_manifest: result.source_manifest, lockfile_sha256: result.lockfile_sha256, bun: result.bun,
      resolved_dependencies: result.resolved_dependencies,
      build_profiles: ["latest", "dev", "beta", "next", "local", "prod", "feature/a", "feature?a"].map((channel, index) => {
        const defines = [{ name: "OPENCODE_VERSION", value: "9.8.7" }, { name: "OPENCODE_CLI_NAME", value: "opencode" }, { name: "OPENCODE_CHANNEL", value: channel }, { name: "OPENCODE_ARTIFACT", value: "cli" }]
        return { id: `p${String(index + 1).padStart(2, "0")}`, cli_name: profile.cli_name, version: "9.8.7", channel, artifact: profile.artifact, conditions: profile.conditions, preload: profile.preload, defines, define_argv: defines.flatMap((item) => ["--define", `${item.name}:${JSON.stringify(item.value)}`]), bun_config: profile.bun_config, tsconfig: profile.tsconfig, node_modules: profile.node_modules }
      }), verified: true,
    }
    verifiedSources.set(service, records)
    return service
  }
  verifiedSources.set(result, records)
  return result
}
