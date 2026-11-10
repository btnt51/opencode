import { join } from "node:path"
import { readFileSync, statSync, realpathSync, readdirSync } from "node:fs"
import { createRequire } from "node:module"
import { sourceIdentity, verifiedSources } from "./identity"

export const hash = (bytes: string | Uint8Array) => new Bun.CryptoHasher("sha256").update(bytes).digest("hex")
export const digest = (value: unknown) => hash(JSON.stringify(value) + "\n")
export const values = (version: string) => [
  { name: "OPENCODE_VERSION", value: version }, { name: "OPENCODE_CLI_NAME", value: "opencode" },
  { name: "OPENCODE_CHANNEL", value: "dev" }, { name: "OPENCODE_ARTIFACT", value: "cli" },
  { name: "OPENCODE_LIBC", value: "glibc" }, { name: "FFF_LIBC", value: "gnu" },
  { name: "process.env.OPENTUI_LIBC", value: "glibc" },
]
export function configuration(root: string, output: string, id: "a" | "b") {
  const version = id === "a" ? "9.8.7" : "9.8.8"
  return {
    entrypoints: [join(root, "packages/cli/src/index.ts")], tsconfig: join(root, "packages/cli/tsconfig.json"),
    target: "bun", format: "esm", minify: true, bytecode: true, sourcemap: "inline", splitting: true,
    external: ["node-gyp"], compile: {
      autoloadBunfig: false, autoloadDotenv: false, autoloadTsconfig: true, autoloadPackageJson: true,
      target: "bun-linux-arm64", executablePath: null, outfile: join(output, id, "opencode"),
      execArgv: ["--smol", `--user-agent=opencode/dev/${version}/cli`, "--use-system-ca", "--no-warnings", "--"], windows: {},
    }, define: values(version).map((item) => ({ name: item.name, literal: JSON.stringify(item.value) })),
    web_assets: "official-empty-archive", plugins: ["opencode-app-assets", "bun-plugin-solid", "parcel-watcher-binding", "opencode-pty-binary", "opencode-simulation-graph"],
  }
}
export function derive(root: string, output: string) {
  const source = sourceIdentity(root)
  const core = createRequire(join(root, "packages/core/package.json"))
  const cli = createRequire(join(root, "packages/cli/package.json"))
  const pty = createRequire(core.resolve("@opencode-ai/pty/package.json"))
  const fff = createRequire(core.resolve("@ff-labs/fff-bun"))
  const tui = createRequire(cli.resolve("@opentui/core"))
  const nativeRoots = [
    pty.resolve("@opencode-ai/pty-linux-arm64-gnu/package.json"),
    core.resolve("@parcel/watcher-linux-arm64-glibc/package.json"),
    fff.resolve("@ff-labs/fff-bin-linux-arm64-gnu/package.json"),
    core.resolve("@silvia-odwyer/photon-node/package.json"),
    tui.resolve("@opentui/core-linux-arm64/package.json"),
  ]
  const native = new Set<string>()
  const walk = (directory: string) => {
    for (const entry of readdirSync(directory, { withFileTypes: true })) {
      const path = join(directory, entry.name)
      if (entry.isDirectory()) walk(path)
      if (entry.isFile() && (/\.(node|so|wasm)$/.test(path) || (statSync(path).mode & 0o111))) native.add(realpathSync(path))
    }
  }
  for (const path of nativeRoots) walk(path.slice(0, path.lastIndexOf("/")))
  const native_inputs = [...native].sort().map((path) => ({ path, sha256: hash(readFileSync(path)), size: statSync(path).size, mode: statSync(path).mode & 0o777 }))
  const normalize = (value: unknown) => JSON.parse(JSON.stringify(value).replaceAll(root, "B").replaceAll(output, "OUTPUT"))
  const build_configuration_sha256 = digest(normalize([configuration(root, output, "a"), configuration(root, output, "b")]))
  const frozen = {
    schema_version: 1, task: "M0-R1-CLI-LIFECYCLE", baseline_commit: source.baseline_commit, tree: source.tree,
    source_manifest: source.source_manifest, lockfile_sha256: source.lockfile_sha256, bun: source.bun,
    dependency_count: source.resolved_dependencies.length, normalized_dependency_sha256: digest(normalize(source.resolved_dependencies)),
    native_inputs, build_configuration_sha256,
  }
  return { source, records: verifiedSources.get(source)!, frozen, native_inputs, build_configuration_sha256 }
}
