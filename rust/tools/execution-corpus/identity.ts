import { constants } from "node:fs"
import { realpath, access, stat } from "node:fs/promises"

export const commit = "3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a"
export class CorpusError extends Error {
  constructor(
    readonly category: string,
    message: string,
  ) {
    super(message)
  }
}
export async function identify(input: string) {
  const root = await realpath(input).catch(() => {
    throw new CorpusError("INPUT_UNAVAILABLE", "baseline unavailable")
  })
  if (!(await stat(root)).isDirectory()) throw new CorpusError("INPUT_UNAVAILABLE", "baseline directory unavailable")
  await access(root, constants.R_OK | constants.X_OK).catch(() => {
    throw new CorpusError("INPUT_UNAVAILABLE", "baseline directory unavailable")
  })
  const git = (...args: string[]) => {
    const result = Bun.spawnSync(["git", ...args], {
      cwd: root,
      env: { PATH: "/usr/bin:/bin", GIT_CONFIG_NOSYSTEM: "1", GIT_CONFIG_GLOBAL: "/dev/null" },
    })
    if (result.exitCode) throw new CorpusError("BASELINE_IDENTITY", "pinned source unavailable")
    return result.stdout.toString().trimEnd()
  }
  const tree = git("rev-parse", `${commit}^{tree}`)
  const pinned = git("ls-tree", "-r", "--name-only", commit).split("\n")
  const manifest = JSON.parse(git("show", `${commit}:package.json`))
  const globs: string[] = Array.isArray(manifest.workspaces) ? manifest.workspaces : manifest.workspaces.packages
  const patterns = globs.map(
    (glob) =>
      new RegExp(
        "^" +
          glob
            .split("/")
            .map((part) => (part === "*" ? "[^/]+" : part.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")))
            .join("/") +
          "/package\\.json$",
      ),
  )
  const workspaces = pinned
    .filter((path) => patterns.some((pattern) => pattern.test(path)))
    .map((path) => path.slice(0, -13))
  if (!workspaces.length) throw new CorpusError("BASELINE_IDENTITY", "workspace manifests unavailable")
  const production = (path: string) =>
    Boolean(path) && !/(^|\/)(test|tests|e2e|__tests__|__snapshots__)(\/|$)/.test(path) && !/\.(test|spec)\./.test(path)
  const runtime = (path: string) =>
    production(path) &&
    (/^(package\.json|bun\.lockb?|bunfig\.toml|tsconfig(?:\.[^/]+)?\.json|package-lock\.json|pnpm-lock\.yaml|yarn\.lock|\.npmrc)$/.test(
      path,
    ) ||
      workspaces.some((directory) => path.startsWith(directory + "/")))
  const tracked = [...new Set([...pinned, ...git("ls-files").split("\n")])].filter(runtime)
  if (git("diff", "--name-only", commit, "--", ...tracked))
    throw new CorpusError("BASELINE_DIRTY", "production or runtime configuration differs from pin")
  const extra = git("ls-files", "--others", "--exclude-standard").split("\n").filter(runtime)
  const ignored = git("ls-files", "--others", "--ignored", "--exclude-standard")
    .split("\n")
    .filter((path) => runtime(path) && !/(^|\/)(node_modules|dist|\.turbo|\.cache)(\/|$)/.test(path))
  if (extra.length || ignored.length) throw new CorpusError("BASELINE_EXTRA_RUNTIME", "additional runtime inputs")
  return { root, tree, manifest }
}
export async function artifact(path: string, executable = false) {
  const canonical = await realpath(path).catch(() => {
    throw new CorpusError("INPUT_UNAVAILABLE", "input unavailable")
  })
  if (!(await stat(canonical)).isFile()) throw new CorpusError("INPUT_UNAVAILABLE", "input file unavailable")
  await access(canonical, constants.R_OK | (executable ? constants.X_OK : 0)).catch(() => {
    throw new CorpusError("INPUT_UNAVAILABLE", "input unavailable")
  })
  const bytes = await Bun.file(canonical)
    .arrayBuffer()
    .catch(() => {
      throw new CorpusError("INPUT_UNAVAILABLE", "input unreadable")
    })
  return { path: canonical, sha256: new Bun.CryptoHasher("sha256").update(bytes).digest("hex") }
}
