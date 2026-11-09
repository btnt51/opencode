import { mkdtemp, rename, rm } from "node:fs/promises"
import { isAbsolute, join, relative } from "node:path"
import { tmpdir } from "node:os"
import { cases, commit, description } from "./execution-corpus/catalog"
import { artifact, CorpusError, identify } from "./execution-corpus/identity"
import { counts, json, rank } from "./execution-corpus/evidence"
import type { Operation, Outcome, Status } from "./execution-corpus/evidence"
import { runtime } from "./execution-corpus/runtime"
import { stop, within } from "./execution-corpus/process"

async function main() {
  const args = Bun.argv.slice(2)
  if (args.length === 1 && args[0] === "--describe") {
    process.stdout.write(JSON.stringify(description) + "\n")
    return
  }
  const options = new Map<string, string>()
  for (let index = 0; index < args.length; index++) {
    const key = args[index]
    if (
      !["--baseline-root", "--bun", "--case", "--output"].includes(key) ||
      options.has(key) ||
      !args[index + 1] ||
      args[index + 1].startsWith("--")
    )
      throw new CorpusError("USAGE", "invalid options")
    options.set(key, args[++index])
  }
  for (const key of ["--baseline-root", "--bun"])
    if (!isAbsolute(options.get(key) ?? "")) throw new CorpusError("USAGE", "absolute baseline and Bun paths required")
  if (options.has("--output") && !isAbsolute(options.get("--output")!))
    throw new CorpusError("USAGE", "absolute output path required")
  const selected = options.has("--case") ? cases.filter((value) => value.id === options.get("--case")) : cases
  if (!selected.length) throw new CorpusError("USAGE", "invalid case")
  const baseline = await identify(options.get("--baseline-root")!)
  const bun = await artifact(options.get("--bun")!, true)
  const startupBudget = 75000 - process.uptime() * 1000
  if (startupBudget <= 0) throw new CorpusError("BOOTSTRAP_FAILED", "Bun startup deadline exceeded stage=preflight")
  const executable = Bun.spawn([bun.path, "--no-env-file", "--version"], {
    cwd: baseline.root,
    detached: true,
    stdin: "ignore",
    stdout: "pipe",
    stderr: "pipe",
    env: { PATH: "/usr/bin:/bin", GIT_CONFIG_NOSYSTEM: "1", GIT_CONFIG_GLOBAL: "/dev/null" },
  })
  const version = Promise.all([
    executable.exited,
    new Response(executable.stdout).text(),
    new Response(executable.stderr).text(),
  ])
  let versionFailure = false
  try {
    const [code, stdout] = await within(version, startupBudget)
    if (code || !/^\d+\.\d+\.\d+/.test(stdout)) versionFailure = true
  } catch {
    versionFailure = true
  }
  const versionStopped = await stop(executable, "bun-version").catch(() => null)
  if (!versionStopped?.stopped) throw new CorpusError("CLEANUP_FAILED", "Bun startup process cleanup incomplete")
  if (versionFailure)
    throw new CorpusError(
      "BOOTSTRAP_FAILED",
      `Bun startup unavailable or deadline exceeded stage=version elapsed_ms=${Math.round(process.uptime() * 1000)}`,
    )
  const git = (...args: string[]) => {
    const result = Bun.spawnSync(["git", ...args], {
      cwd: baseline.root,
      env: { PATH: "/usr/bin:/bin", GIT_CONFIG_NOSYSTEM: "1", GIT_CONFIG_GLOBAL: "/dev/null" },
    })
    if (result.exitCode) throw new CorpusError("BASELINE_IDENTITY", "source identity unavailable")
    return result.stdout.toString().trim()
  }
  const head = git("rev-parse", "HEAD")
  const operations: Operation[] = []
  const outcomes = new Map<string, Outcome>()
  const errors: { code: string; case_id: string | null; operation_id: string | null; message: string }[] = []
  let actualBun: { path: string; version: string; sha256: string } | undefined
  const loaded = new Map<string, { path: string; git_blob: string; sha256: string }>()
  const directory = await mkdtemp(join(tmpdir(), "execution-corpus-"))
  const cleanup = {
    scopes_closed: true,
    processes_stopped: true,
    resources_closed: true,
    state_removed: false,
    identities: [] as { role: string; pid: number; stopped: boolean }[],
    paths: [{ path: directory, removed: false }],
  }
  const observedOptions: { case_id: string; options: unknown }[] = []
  const run = async (caseID: string) => {
    const result = await runtime({
      bun: bun.path,
      root: baseline.root,
      directory: join(directory, caseID),
      caseID,
      operation(value) {
        if (caseID === "bootstrap") return
        operations.push({ ...value, ordinal: operations.length })
      },
      outcome(value) {
        outcomes.set(value.id, value)
      },
    })
    cleanup.identities.push(result.identity, ...result.identities)
    cleanup.scopes_closed &&= result.cleanup.scopes_closed
    cleanup.resources_closed &&= result.cleanup.resources_closed && result.streams_closed
    cleanup.processes_stopped &&= result.identity.stopped && result.identities.every((value) => value.stopped)
    if (!result.runtimePID)
      throw new CorpusError(
        result.errors[0]?.code ?? "BOOTSTRAP_FAILED",
        result.errors[0]?.message ?? "public runtime bootstrap failed",
      )
    if (!result.bun) throw new CorpusError("BASELINE_IDENTITY", "actual Bun identity unavailable")
    const observedBun = await artifact(result.bun.path, true)
    if (
      observedBun.sha256 !== result.bun.sha256 ||
      (actualBun && JSON.stringify(actualBun) !== JSON.stringify(result.bun))
    )
      throw new CorpusError("BASELINE_IDENTITY", "actual Bun identity changed")
    actualBun = result.bun
    if (result.runtimePID !== result.identity.pid) {
      const gone = (() => {
        try {
          process.kill(result.runtimePID!, 0)
          return false
        } catch (error) {
          return (error as NodeJS.ErrnoException).code === "ESRCH"
        }
      })()
      cleanup.identities.push({ role: caseID + "-runtime", pid: result.runtimePID, stopped: gone })
      cleanup.processes_stopped &&= gone
    }
    observedOptions.push({ case_id: caseID, options: result.options })
    for (const value of result.loaded) {
      const path = relative(baseline.root, value.path)
      const input = await artifact(value.path)
      if (input.sha256 !== value.sha256) throw new CorpusError("BASELINE_DIRTY", "loaded source changed")
      const blob = git("rev-parse", `${commit}:${path}`)
      if (!/^[0-9a-f]{40}$/.test(blob)) throw new CorpusError("BASELINE_IDENTITY", "loaded blob unavailable")
      loaded.set(value.path, { path: value.path, git_blob: blob, sha256: value.sha256 })
    }
    result.errors.forEach((value) =>
      errors.push({ ...value, case_id: caseID === "bootstrap" ? null : caseID, operation_id: null }),
    )
    return result
  }
  try {
    const bootstrap = await run("bootstrap")
    if (
      bootstrap.errors.length ||
      !bootstrap.loaded.length ||
      !bootstrap.cleanup.scopes_closed ||
      !bootstrap.cleanup.resources_closed
    )
      throw new CorpusError("BOOTSTRAP_FAILED", "public runtime bootstrap failed")
    for (const item of selected) {
      try {
        await run(item.id)
      } catch (error) {
        errors.push({
          code: error instanceof CorpusError ? error.category : "OPERATION_ERROR",
          case_id: item.id,
          operation_id: null,
          message: "case runtime failed",
        })
        cleanup.scopes_closed = false
        cleanup.resources_closed = false
      }
    }
  } finally {
    if (cleanup.processes_stopped) {
      await rm(directory, { recursive: true, force: true }).then(
        () => {
          cleanup.state_removed = true
          cleanup.paths[0].removed = true
        },
        () => {},
      )
    }
  }
  if (!cleanup.scopes_closed || !cleanup.processes_stopped || !cleanup.resources_closed || !cleanup.state_removed)
    errors.push({
      code: "CLEANUP_FAILED",
      case_id: null,
      operation_id: null,
      message: "owned runtime cleanup incomplete",
    })
  const clauses = selected.flatMap((item) =>
    item.clauses.map((definition) => {
      const observed = outcomes.get(definition.id)
      const valid =
        observed &&
        observed.operation_ids.length > 0 &&
        observed.operation_ids.every((id) => operations.some((value) => value.id === id))
      return {
        ...definition,
        status: valid ? observed.status : ("fail" as Status),
        operation_ids: observed?.operation_ids ?? [],
        reason: valid ? observed.reason : "CASE_ABORTED",
      }
    }),
  )
  const statuses = selected.map((item) =>
    rank(clauses.filter((value) => value.id.startsWith(item.id + ".")).map((value) => value.status)),
  )
  const evidenceStatus: Status = errors.length || !loaded.size ? "fail" : rank(clauses.map((value) => value.status))
  const coverage = [
    ...selected.map((item, index) => ({
      requirement: item.id,
      status: statuses[index],
      clause_ids: item.clauses.map((value) => value.id),
    })),
    { requirement: "M0G06", status: evidenceStatus, clause_ids: clauses.map((value) => value.id) },
  ]
  const inputs: { path: string; sha256: string; git_blob: string | null }[] = await Promise.all(
    ["package.json", "bun.lock", "bun.lockb", "bunfig.toml", "tsconfig.json"].flatMap((path) => {
      const listing = Bun.spawnSync(["git", "cat-file", "-e", `${commit}:${path}`], { cwd: baseline.root })
      if (listing.exitCode) return []
      return [
        (async () => ({
          ...(await artifact(join(baseline.root, path))),
          git_blob: git("rev-parse", `${commit}:${path}`),
        }))(),
      ]
    }),
  )
  inputs.push({ ...bun, git_blob: null })
  const report = {
    schema_version: 1,
    task: "execution-restart-corpus",
    baseline_commit: commit,
    status: rank([...statuses, evidenceStatus]),
    selected_cases: selected.map((value) => value.id),
    provenance: {
      baseline_root: baseline.root,
      head,
      verified: loaded.size > 0,
      bun: actualBun,
      inputs,
      loaded: [...loaded.values()].sort((a, b) => a.path.localeCompare(b.path)),
      options: json({ requested_bun: bun, profiles: observedOptions }),
    },
    operations,
    clauses,
    mappings: [],
    coverage,
    summary: { cases: counts(statuses), clauses: counts(clauses.map((value) => value.status)) },
    cleanup,
    errors,
  }
  const serialized = JSON.stringify(report) + "\n"
  const output = options.get("--output")
  if (output) {
    const temporary = output + "." + crypto.randomUUID() + ".tmp"
    try {
      await Bun.write(temporary, serialized)
      await rename(temporary, output)
    } catch {
      throw new CorpusError("OUTPUT_PUBLICATION", "report publication failed")
    } finally {
      await rm(temporary, { force: true }).catch(() => {})
    }
  }
  process.stdout.write(serialized)
  process.exitCode = report.status === "pass" ? 0 : report.status === "unproven" ? 3 : 1
}
main().catch((error) => {
  const code = error instanceof CorpusError ? error.category : "BOOTSTRAP_FAILED"
  process.stderr.write(
    `error: ${code}: ${error instanceof CorpusError ? error.message : "public runtime unavailable"}\n`,
  )
  process.exitCode = code === "USAGE" ? 2 : 1
})
