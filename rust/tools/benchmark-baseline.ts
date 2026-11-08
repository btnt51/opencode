import { createInterface } from "node:readline"
import { spawn } from "node:child_process"
import { mkdtemp, rm, rename, chmod, realpath } from "node:fs/promises"
import { tmpdir } from "node:os"
import { isAbsolute, join } from "node:path"
import { fileURLToPath } from "node:url"
const root = fileURLToPath(new URL("../../", import.meta.url))
const commit = "3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a"
class Usage extends Error {}
try {
  const options = new Map<string, string>()
  const args = Bun.argv.slice(2)
  for (let i = 0; i < args.length; i++) {
    const key = args[i]
    if (
      !["--bun", "--rust-bin", "--host", "--samples", "--warmups", "--output", "--baseline-root"].includes(key) ||
      options.has(key) ||
      !args[i + 1]
    )
      throw new Usage("invalid options")
    options.set(key, args[++i])
  }
  for (const key of ["--bun", "--rust-bin", "--host"])
    if (!isAbsolute(options.get(key) ?? "")) throw new Usage(`required absolute ${key}`)
  if (options.has("--output") && !isAbsolute(options.get("--output")!)) throw new Usage("output must be absolute")
  const samples = Number(options.get("--samples") ?? "3")
  const warmups = Number(options.get("--warmups") ?? "1")
  if (
    !Number.isInteger(samples) ||
    samples < 1 ||
    samples > 10 ||
    !Number.isInteger(warmups) ||
    warmups < 0 ||
    warmups > 3
  )
    throw new Usage("invalid sample counts")
  if (options.has("--baseline-root") && !isAbsolute(options.get("--baseline-root")!)) throw new Usage("baseline root must be absolute")
  const baselineRoot = await realpath(options.get("--baseline-root") ?? root)
  const git = (...args: string[]) => {
    const result = Bun.spawnSync(["git", ...args], { cwd: baselineRoot })
    if (result.exitCode) throw new Error("source identity unavailable")
    return result.stdout.toString().trimEnd()
  }
  const pinnedPaths = git("ls-tree", "-r", "--name-only", commit).split("\n")
  const manifest = JSON.parse(git("show", `${commit}:package.json`))
  const workspaceGlobs: string[] = Array.isArray(manifest.workspaces)
    ? manifest.workspaces
    : manifest.workspaces.packages
  const patterns = workspaceGlobs.map(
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
  const workspaceRoots = pinnedPaths
    .filter((path) => patterns.some((pattern) => pattern.test(path)))
    .map((path) => path.slice(0, -"/package.json".length))
  if (!workspaceRoots.length) throw new Error("pinned runtime workspace manifests unavailable")
  const rootInput = (path: string) =>
    /^(package\.json|bun\.lockb?|bunfig\.toml|tsconfig(?:\.[^/]+)?\.json|package-lock\.json|pnpm-lock\.yaml|yarn\.lock|\.npmrc)$/.test(
      path,
    )
  const production = (path: string) =>
    path && !/(^|\/)(test|tests|e2e|__tests__|__snapshots__)(\/|$)/.test(path) && !/\.(test|spec)\./.test(path)
  const currentPaths = git("ls-files").split("\n")
  const sourcePaths = [...new Set([...pinnedPaths, ...currentPaths])]
    .filter(
      (path) =>
        production(path) && (rootInput(path) || workspaceRoots.some((directory) => path.startsWith(directory + "/"))),
    )
    .sort()
  const changed = git("diff", "--name-only", commit, "--", ...sourcePaths)
  const extra = git("ls-files", "--others", "--exclude-standard")
    .split("\n")
    .filter(
      (path) =>
        production(path) && (rootInput(path) || workspaceRoots.some((directory) => path.startsWith(directory + "/"))),
    )
  if (changed || extra.length)
    throw new Error("production source or runtime configuration differs from pinned baseline")
  const directory = await mkdtemp(join(tmpdir(), "opencode-benchmark-"))
  try {
    const env: Record<string, string> = Object.fromEntries(
      ["PATH", "LANG", "LC_ALL", "SYSTEMROOT", "WINDIR"].flatMap((key) =>
        process.env[key] ? [[key, process.env[key]!]] : [],
      ),
    )
    Object.assign(env, {
      OPENCODE_TEST_HOME: directory,
      M0E_BASELINE_ROOT: baselineRoot,
      XDG_CONFIG_HOME: join(directory, "config"),
      XDG_DATA_HOME: join(directory, "data"),
      XDG_CACHE_HOME: join(directory, "cache"),
      XDG_STATE_HOME: join(directory, "state"),
    })
    const bun = options.get("--bun")!
    const runtime = Bun.spawnSync([bun, "--no-env-file", "--version"], { cwd: directory, env })
    if (runtime.exitCode || !/^\d+\.\d+\.\d+/.test(runtime.stdout.toString()))
      throw new Error("requested Bun runtime unavailable")
    const verification = Bun.spawnSync(
      [
        bun,
        "--no-env-file",
        "--eval",
        "process.stdout.write(JSON.stringify({version:Bun.version,path:process.execPath,platform:process.platform,arch:process.arch}))",
      ],
      { cwd: directory, env },
    )
    if (verification.exitCode) throw new Error("requested executable is not a usable Bun runtime")
    const identity: { version: string; path: string; platform: string; arch: string } = JSON.parse(
      verification.stdout.toString(),
    )
    if (
      identity.version !== runtime.stdout.toString().trim() ||
      !isAbsolute(identity.path) ||
      (await realpath(identity.path)) !== (await realpath(bun))
    )
      throw new Error("requested Bun runtime identity mismatch")
    // Rust passes the host as the first argument. This owned shim disables Bun's
    // automatic dotenv loading without changing the frozen host or shell env.
    const shim = join(directory, "bun-no-env")
    await Bun.write(shim, "#!/bin/sh\nexec '" + bun.replaceAll("'", "'\\''") + '\' --no-env-file "$@"\n')
    await chmod(shim, 0o700)
    async function run(command: string[], bridge = false) {
      const start = performance.now()
      const child = spawn(command[0], command.slice(1), {
        cwd: directory,
        env,
        stdio: ["pipe", "pipe", "pipe"],
        detached: process.platform !== "win32",
      })
      const closed = new Promise<void>((resolve) => child.once("close", () => resolve()))
      const exited = new Promise<number>((resolve, reject) => {
        child.on("error", reject)
        child.on("close", (code) => resolve(code ?? 1))
      })
      const collect = (stream: typeof child.stdout | null) =>
        new Promise<string>((resolve, reject) => {
          if (!stream) {
            reject(new Error("benchmark subprocess stream unavailable"))
            return
          }
          const chunks: string[] = []
          stream
            .setEncoding("utf8")
            .on("data", (chunk) => chunks.push(chunk))
            .on("end", () => resolve(chunks.join("")))
            .on("close", () => resolve(chunks.join("")))
            .on("error", reject)
        })
      const kill = () => {
        const pid = child.pid
        if (pid === undefined || pid <= 0) return
        if (process.platform === "win32") {
          child.kill("SIGKILL")
          return
        }
        try {
          process.kill(-pid, "SIGKILL")
        } catch (error) {
          if ((error as NodeJS.ErrnoException).code !== "ESRCH") throw error
        }
      }
      child.stdin?.on("error", () => {})
      const timer = setTimeout(kill, 75000)
      const exchange = async () => {
        const reader = createInterface({ input: child.stdout, crlfDelay: Infinity })
        const iterator = reader[Symbol.asyncIterator]()
        const replies: string[] = []
        const durations: number[] = []
        try {
          for (const request of [
            { id: 1, op: "open", mode: "promise", directory, plugins: [] },
            { id: 2, op: "agents.list" },
            { id: 3, op: "close" },
          ]) {
            const phaseStart = performance.now()
            await new Promise<void>((resolve, reject) =>
              child.stdin.write(JSON.stringify(request) + "\n", (error) => (error ? reject(error) : resolve())),
            )
            const line = await iterator.next()
            if (line.done) throw new Error("bridge closed before operation completed")
            const reply = JSON.parse(line.value)
            if (reply.id !== request.id || !reply.ok)
              throw new Error("bridge operation failed: " + String(reply.error?.code ?? "INVALID_REPLY"))
            durations.push(performance.now() - phaseStart)
            replies.push(line.value)
          }
          child.stdin.end()
          const data = JSON.parse(replies[1]).result?.data
          if (!Array.isArray(data)) throw new Error("invalid agents result")
          return JSON.stringify({
            agent_count: data.length,
            open_ms: durations[0],
            list_ms: durations[1],
            close_ms: durations[2],
          })
        } finally {
          reader.close()
        }
      }
      try {
        const [exit, output] = await Promise.all([
          exited,
          bridge ? exchange() : collect(child.stdout),
          collect(child.stderr),
        ])
        if (exit !== 0)
          throw new Error(
            `benchmark lane failed: ${command.includes("--version") ? "CLI version" : bridge ? "Rust bridge" : "TypeScript SDK"} (exit ${exit})`,
          )
        const frames = output.trim().split("\n").filter(Boolean)
        const details: { agent_count: number; open_ms: number; list_ms: number; close_ms: number } | null =
          bridge || command.includes(fileURLToPath(new URL("benchmark-sdk-worker.ts", import.meta.url)))
            ? JSON.parse(frames.at(-1)!)
            : null
        if (
          details &&
          (!Number.isInteger(details.agent_count) ||
            details.agent_count < 0 ||
            [details.open_ms, details.list_ms, details.close_ms].some((value) => !Number.isFinite(value) || value < 0))
        )
          throw new Error("invalid worker measurement")
        return {
          total_ms: performance.now() - start,
          exit_code: 0 as const,
          ...(details ?? { version_output: output.trim() }),
        }
      } finally {
        clearTimeout(timer)
        kill()
        child.stdin?.destroy()
        child.stdout?.destroy()
        child.stderr?.destroy()
        if (child.pid !== undefined && child.pid > 0) await closed
      }
    }
    const lanes = [
      {
        name: "ts_cli_version",
        command: [
          bun,
          "--no-env-file",
          fileURLToPath(new URL("benchmark-cli-worker.ts", import.meta.url)),
          "--version",
        ],
      },
      { name: "rust_cli_version", command: [options.get("--rust-bin")!, "--version"] },
      {
        name: "ts_sdk_agent_list",
        command: [bun, "--no-env-file", fileURLToPath(new URL("benchmark-sdk-worker.ts", import.meta.url))],
      },
      {
        name: "rust_bridge_agent_list",
        command: [options.get("--rust-bin")!, "bridge", "--bun", shim, "--host", options.get("--host")!],
        bridge: true,
      },
    ]
    const results = []
    for (const lane of lanes) {
      for (let i = 0; i < warmups; i++) await run(lane.command, lane.bridge)
      const raw = []
      for (let i = 0; i < samples; i++) raw.push({ index: i, ...(await run(lane.command, lane.bridge)) })
      const sorted = raw.map((value) => value.total_ms).sort((a, b) => a - b)
      results.push({
        id: lane.name,
        status: "pass",
        samples: raw,
        totals: {
          min_ms: sorted[0],
          median_ms:
            sorted.length % 2
              ? sorted[Math.floor(sorted.length / 2)]
              : (sorted[sorted.length / 2 - 1] + sorted[sorted.length / 2]) / 2,
          p95_ms: sorted[Math.ceil(sorted.length * 0.95) - 1],
          max_ms: sorted.at(-1),
        },
      })
    }
    const locks = Object.fromEntries(
      await Promise.all(
        ["bun.lock", "rust/Cargo.lock"].map(async (path) => [
          path,
          new Bun.CryptoHasher("sha256").update(await Bun.file(join(path === "bun.lock" ? baselineRoot : root, path)).arrayBuffer()).digest("hex"),
        ]),
      ),
    )
    const rustSample = results.find((lane) => lane.id === "rust_cli_version")!.samples[0]
    if (!("version_output" in rustSample)) throw new Error("missing Rust version measurement")
    const report =
      JSON.stringify(
        {
          schema_version: 1,
          baseline: { commit, version: manifest.version, package_manager: manifest.packageManager },
          environment: {
            baseline_tree_sha: git("rev-parse", `${commit}^{tree}`),
            baseline_root_explicit: options.has("--baseline-root"),
            platform: process.platform,
            arch: process.arch,
            bun_version: runtime.stdout.toString().trim(),
            rust_cli_version: rustSample.version_output,
            bun_lock_sha256: locks["bun.lock"],
            cargo_lock_sha256: locks["rust/Cargo.lock"],
            source_identity: "verified_pinned_workspace",
            clock: "performance.now",
          },
          samples,
          warmups,
          lanes: results,
          limitations: [
            "Basic fresh-process CLI and agent-list operations only; no Session or speedup claims",
            "Source identity conservatively checks every pinned workspace non-test file, workspace manifests/configuration and root package/configuration/lock inputs; known test-only deltas are excluded",
            "Concurrent repository validation may affect measurements; timings are not isolated performance comparisons",
            "Allowlisted environment with isolated OPENCODE_TEST_HOME and XDG; frozen host internally assigns its existing temporary HOME",
            "Dotenv disabled using --no-env-file, including the task-owned real-host Bun shim",
            "In-memory database, model fetch and filesystem watchers disabled; no plugins, model calls, tools or Sessions",
          ],
        },
        null,
        2,
      ) + "\n"
    const output = options.get("--output")
    if (output) {
      const temporary = output + "." + crypto.randomUUID() + ".tmp"
      try {
        await Bun.write(temporary, report)
        await rename(temporary, output)
      } finally {
        await rm(temporary, { force: true })
      }
    }
    process.stdout.write(report)
  } finally {
    await rm(directory, { recursive: true, force: true })
  }
} catch (error) {
  console.error(`error: ${error instanceof Error ? error.message.split("\n")[0] : "benchmark failed"}`)
  process.exitCode = error instanceof Usage ? 2 : 1
}
