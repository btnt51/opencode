import { mkdir, mkdtemp, rename, rm } from "node:fs/promises"
import { isAbsolute, join } from "node:path"
import { fileURLToPath } from "node:url"
import { artifact, commit, CorpusError, identify } from "./session-corpus/identity"
import { cases, description } from "./session-corpus/catalog"
import { runtime } from "./session-corpus/runtime"
import type { Operation } from "./session-corpus/runtime"
import { scenario } from "./session-corpus/scenarios"
import type { Observation, Outcome } from "./session-corpus/scenarios"

type Status = "pass" | "fail" | "blocked"
type Clause = { id: string; status: Status; reason: string | null; baseline: Observation | null; rust: Observation | null }
const rank = (statuses: Status[]): Status => statuses.includes("fail") ? "fail" : statuses.includes("blocked") ? "blocked" : "pass"
const counts = (statuses: Status[]) => ({ total: statuses.length, pass: statuses.filter((status) => status === "pass").length, fail: statuses.filter((status) => status === "fail").length, blocked: statuses.filter((status) => status === "blocked").length })
async function main() {
  const args = Bun.argv.slice(2)
  if (args.length === 1 && args[0] === "--describe") { process.stdout.write(JSON.stringify(description) + "\n"); return }
  const options = new Map<string, string>()
  for (let index = 0; index < args.length; index++) {
    const key = args[index]
    if (!["--target", "--baseline-root", "--bun", "--rust-bin", "--host", "--case", "--output"].includes(key) || options.has(key) || !args[index + 1] || args[index + 1].startsWith("--")) throw new CorpusError("USAGE", "invalid options")
    options.set(key, args[++index])
  }
  const target = options.get("--target")
  if (target !== "baseline" && target !== "rust" && target !== "compare") throw new CorpusError("USAGE", "target required")
  for (const key of ["--baseline-root", "--bun", ...(target === "baseline" ? [] : ["--rust-bin", "--host"])]) if (!isAbsolute(options.get(key) ?? "")) throw new CorpusError("USAGE", "required absolute paths")
  for (const key of ["--baseline-root", "--bun", "--rust-bin", "--host", "--output"]) if (options.has(key) && !isAbsolute(options.get(key)!)) throw new CorpusError("USAGE", "paths must be absolute")
  if (target === "baseline" && (options.has("--rust-bin") || options.has("--host"))) throw new CorpusError("USAGE", "baseline rejects Rust inputs")
  const selected = options.has("--case") ? cases.filter((item) => item.id === options.get("--case")) : cases
  if (!selected.length) throw new CorpusError("USAGE", "invalid case")
  const baseline = await identify(options.get("--baseline-root")!)
  const bun = await artifact(options.get("--bun")!, true)
  const rust = target === "baseline" ? null : await artifact(options.get("--rust-bin")!, true)
  const host = target === "baseline" ? null : await artifact(options.get("--host")!)
  const executable = Bun.spawnSync([bun.path, "--no-env-file", "--version"], { cwd: baseline.root, env: { PATH: "/usr/bin:/bin" } })
  if (executable.exitCode || !/^\d+\.\d+\.\d+/.test(executable.stdout.toString())) throw new CorpusError("BOOTSTRAP_FAILED", "Bun unavailable")
  const storage = fileURLToPath(new URL("../target/session-corpus-runs/", import.meta.url))
  await mkdir(storage, { recursive: true })
  const directory = await mkdtemp(join(storage, "run-"))
  const operations: Operation[] = []
  const settings = { bun: bun.path, root: baseline.root, rust: rust?.path, host: host?.path, directory, operations }
  const workers = new Set<Awaited<ReturnType<typeof runtime>>>()
  const cleanup = { workers_stopped: true, streams_closed: true, temp_removed: true }
  let cleanupFailed = false
  let ready = false
  let report: object | undefined
  try {
    const probe = await runtime("baseline", { ...settings, directory: join(directory, "baseline-probe") }, "bootstrap")
    workers.add(probe)
    const imports = await Bun.file(probe.imports).json() as { path: string; realpath: string; sha256: string }[]
    if (!imports.length) throw new CorpusError("BASELINE_IDENTITY", "actual import evidence missing")
    await probe.close()
    workers.delete(probe)
    const cliDirectory = join(directory, "cli-probe")
    await mkdir(cliDirectory, { recursive: true })
    const cliEvidence = join(cliDirectory, "imports.json")
    const cli = Bun.spawn([bun.path, "--no-env-file", fileURLToPath(new URL("benchmark-cli-worker.ts", import.meta.url)), "--version"], {
      cwd: cliDirectory, stdin: "ignore", stdout: "pipe", stderr: "pipe",
      detached: process.platform !== "win32",
      env: { PATH: "/usr/bin:/bin", HOME: cliDirectory, OPENCODE_TEST_HOME: cliDirectory, TMPDIR: cliDirectory, TMP: cliDirectory, TEMP: cliDirectory, XDG_CONFIG_HOME: join(cliDirectory, "config"), XDG_DATA_HOME: join(cliDirectory, "data"), XDG_CACHE_HOME: join(cliDirectory, "cache"), XDG_STATE_HOME: join(cliDirectory, "state"), M0E_BASELINE_ROOT: baseline.root, M0E_EVIDENCE: cliEvidence },
    })
    const stopCLI = () => {
      if (process.platform === "win32") { cli.kill("SIGKILL"); return }
      try { process.kill(-cli.pid, "SIGKILL") }
      catch (error) { if ((error as NodeJS.ErrnoException).code !== "ESRCH") cleanup.workers_stopped = false }
    }
    const cliStreams = [new Response(cli.stdout).text(), new Response(cli.stderr).text()] as const
    const cliDrained = Promise.all([cli.exited, ...cliStreams])
    let cliTimedOut = false
    const cliTimer = setTimeout(() => { cliTimedOut = true; stopCLI() }, 75000)
    const [cliExit, cliOutput, cliErrors] = await cliDrained.finally(async () => {
      clearTimeout(cliTimer)
      stopCLI()
      const drained = await Promise.allSettled([cli.exited, ...cliStreams])
      if (drained[0].status === "rejected") cleanup.workers_stopped = false
      if (drained.slice(1).some((entry) => entry.status === "rejected")) cleanup.streams_closed = false
    })
    if (cliTimedOut || cliExit !== 0 || !cliOutput.trim()) throw new CorpusError(cliErrors.match(/BASELINE_(IMPORT_ESCAPE|DIRTY|IDENTITY)/)?.[0] ?? "BOOTSTRAP_FAILED", "CLI initialization failed")
    const cliImports = await Bun.file(cliEvidence).json() as typeof imports
    if (!cliImports.length) throw new CorpusError("BASELINE_IDENTITY", "CLI imports unavailable")
    const allImports = new Map([...imports, ...cliImports].map((entry) => [entry.path, entry]))
    imports.splice(0, imports.length, ...[...allImports.values()].sort((a, b) => a.path < b.path ? -1 : a.path > b.path ? 1 : 0))
    if (target !== "baseline") {
      const native = await runtime("rust", { ...settings, directory: join(directory, "rust-probe") }, "bootstrap")
      workers.add(native)
      await native.close()
      workers.delete(native)
    }
    ready = true
    const results: { id: string; status: Status; clauses: Clause[] }[] = []
    const errors: string[] = []
    for (const specification of selected) {
      const prefix = crypto.randomUUID().replaceAll("-", "").slice(0, 16) + specification.id.slice(0, 3)
      const observations = { baseline: new Map<string, Outcome>(), rust: new Map<string, Outcome>() }
      for (const side of target === "compare" ? ["baseline", "rust"] as const : [target] as const) {
        let current: Awaited<ReturnType<typeof runtime>> | undefined
        try {
          current = await runtime(side, { ...settings, directory: join(directory, specification.id, side) }, specification.id)
          workers.add(current)
          await scenario(specification.id, current.api, prefix, (suffix, outcome) => observations[side].set(`${specification.id}.${suffix}`, outcome))
          try {
            await current.close()
            workers.delete(current)
          } catch {
            cleanupFailed = true
          }
        } catch {
          const error = `${specification.id}: OPERATION_ERROR: runtime operation failed`
          errors.push(error)
          process.stderr.write(`error: OPERATION_ERROR: ${specification.id}\n`)
          if (current) { await current.dispose().catch(() => { cleanup.workers_stopped = false; cleanup.streams_closed = false }); workers.delete(current) }
        }
      }
      const firstMissing = new Map<string, boolean>()
      const clauses = specification.clauses.map((definition): Clause => {
        const clause: Clause = { id: definition.id, status: "pass", reason: null, baseline: observations.baseline.get(definition.id)?.observation ?? null, rust: observations.rust.get(definition.id)?.observation ?? null }
        if (definition.id === "C09-reopen.sigkill" && process.platform === "win32") return { ...clause, status: "blocked", reason: "UNSUPPORTED_SIGKILL_PLATFORM" }
        const states: Status[] = []
        for (const side of target === "compare" ? ["baseline", "rust"] as const : [target] as const) {
          if (side === "rust" && definition.rust.status === "blocked") { states.push("blocked"); clause.reason ??= definition.rust.reason; continue }
          const outcome = observations[side].get(definition.id)
          if (outcome) { states.push(outcome.pass ? "pass" : "fail"); if (!outcome.pass) clause.reason = "ASSERTION_FAILED"; continue }
          states.push("fail")
          clause.reason = firstMissing.has(side) ? "CASE_ABORTED" : "OPERATION_ERROR"
          firstMissing.set(side, true)
        }
        if (target === "compare" && definition.rust.status === "execute" && clause.baseline && clause.rust && JSON.stringify(clause.baseline.normalized) !== JSON.stringify(clause.rust.normalized)) { states.push("fail"); clause.reason = "TARGET_MISMATCH" }
        clause.status = rank(states)
        return clause
      })
      results.push({ id: specification.id, status: rank(clauses.map((clause) => clause.status)), clauses })
    }
    const summary = { cases: counts(results.map((item) => item.status)), clauses: counts(results.flatMap((item) => item.clauses.map((clause) => clause.status))) }
    report = { schema_version: 1, task: "M0E", target, baseline_commit: commit, status: rank(results.map((item) => item.status)), provenance: { baseline_root: baseline.root, baseline_root_explicit: true, baseline_tree_sha: baseline.tree, source_identity: "verified_pinned_workspace", workspace_imports: imports, bun: { ...bun, version: executable.stdout.toString().trim() }, rust, host }, operations, cases: results, summary, cleanup, limitations: ["Partial R3 admission coverage only; wider API/CLI/plugins/media/execution/Instructions/compaction/controls/jobs/platform/performance remain open"], errors }
  } catch (error) {
    if (!ready) throw error instanceof CorpusError ? error : new CorpusError("BOOTSTRAP_FAILED", "runtime bootstrap failed")
    throw error
  } finally {
    for (const worker of workers) await worker.dispose().catch(() => { cleanup.workers_stopped = false; cleanup.streams_closed = false })
    if (cleanup.workers_stopped && cleanup.streams_closed) await rm(directory, { recursive: true, force: true }).catch(() => { cleanup.temp_removed = false })
    else cleanup.temp_removed = false
  }
  const completed = report as { status: Status; errors: string[] }
  if (cleanupFailed || Object.values(cleanup).some((value) => !value)) { completed.status = "fail"; completed.errors.push("CLEANUP_FAILED") }
  const text = JSON.stringify(report) + "\n"
  const output = options.get("--output")
  if (output) {
    const temporary = output + "." + crypto.randomUUID() + ".tmp"
    try { await Bun.write(temporary, text); await rename(temporary, output) }
    catch { throw new CorpusError("OUTPUT_PUBLICATION", "report publication failed") }
    finally { await rm(temporary, { force: true }).catch(() => {}) }
  }
  process.stdout.write(text)
  process.exitCode = completed.status === "pass" ? 0 : completed.status === "blocked" ? 3 : 1
}
main().catch((error) => {
  const category = error instanceof CorpusError ? error.category : "BOOTSTRAP_FAILED"
  process.stderr.write(`error: ${category}: ${error instanceof CorpusError ? error.message : "runtime operation failed"}\n`)
  process.exitCode = category === "USAGE" ? 2 : 1
})
