import { mkdir } from "node:fs/promises"
import { join } from "node:path"
import { fileURLToPath } from "node:url"
import type { Json, Operation, Outcome } from "./evidence"
import { CorpusError } from "./identity"

type Loaded = { path: string; realpath: string; sha256: string }
type Frame = { type: string; value?: unknown; code?: string; options?: Json; bun?: { path: string; version: string; sha256: string }; pid?: number; message?: string }
export async function runtime(settings: { bun: string; root: string; directory: string; caseID: string; operation: (value: Operation) => void; outcome: (value: Outcome) => void }) {
  await mkdir(settings.directory, { recursive: true })
  const child = Bun.spawn([settings.bun, "--no-env-file", fileURLToPath(new URL("worker.ts", import.meta.url))], {
    cwd: settings.directory, detached: process.platform !== "win32", stdin: "ignore", stdout: "pipe", stderr: "pipe",
    env: { PATH: "/usr/bin:/bin", HOME: settings.directory, OPENCODE_TEST_HOME: settings.directory, TMPDIR: settings.directory, TMP: settings.directory, TEMP: settings.directory, XDG_CONFIG_HOME: join(settings.directory, "config"), XDG_DATA_HOME: join(settings.directory, "data"), XDG_CACHE_HOME: join(settings.directory, "cache"), XDG_STATE_HOME: join(settings.directory, "state"), M0F_BASELINE_ROOT: settings.root, M0F_CASE: settings.caseID },
  })
  let ready = false
  let options: Json = null
  let actualBun: Frame["bun"]
  let runtimePID: number | undefined
  let stopped = false
  let timedOut = false
  let streamClosed = false
  let cleanup = { scopes_closed: false, resources_closed: false }
  let loaded: Loaded[] = []
  const errors: { code: string; message: string }[] = []
  const kill = () => {
    if (process.platform === "win32") { if (!stopped) child.kill("SIGKILL"); return }
    try { process.kill(-child.pid, "SIGKILL") } catch (error) { if ((error as NodeJS.ErrnoException).code !== "ESRCH") errors.push({ code: "CLEANUP_FAILED", message: "owned process tree termination failed" }) }
  }
  const timeout = () => { timedOut = true; kill() }
  let operationTimer = setTimeout(timeout, 75000)
  const caseTimer = setTimeout(timeout, settings.caseID === "bootstrap" ? 75000 : 300000)
  const stderr = new Response(child.stderr).text()
  const reader = child.stdout.getReader()
  const decoder = new TextDecoder()
  let buffered = ""
  try {
    while (true) {
      const chunk = await reader.read()
      if (chunk.done) { streamClosed = true; break }
      buffered += decoder.decode(chunk.value, { stream: true })
      while (buffered.includes("\n")) {
        const newline = buffered.indexOf("\n")
        const frame = JSON.parse(buffered.slice(0, newline)) as Frame
        buffered = buffered.slice(newline + 1)
        clearTimeout(operationTimer)
        operationTimer = setTimeout(timeout, 75000)
        if (frame.type === "ready") { ready = true; options = frame.options ?? null; actualBun = frame.bun; runtimePID = frame.pid }
        if (frame.type === "operation") settings.operation(frame.value as Operation)
        if (frame.type === "outcome") settings.outcome(frame.value as Outcome)
        if (frame.type === "loaded") loaded = frame.value as Loaded[]
        if (frame.type === "cleanup") cleanup = frame.value as typeof cleanup
        if (frame.type === "error" || frame.type === "bootstrap-error") errors.push({ code: frame.code ?? "OPERATION_ERROR", message: frame.message ?? "worker failed" })
      }
    }
    const code = await child.exited
    stopped = true
    const diagnostics = await stderr
    if (!ready) throw new CorpusError(errors[0]?.code ?? diagnostics.match(/BASELINE_(IMPORT_ESCAPE|DIRTY|IDENTITY)/)?.[0] ?? "BOOTSTRAP_FAILED", "public runtime bootstrap failed")
    if (timedOut) errors.push({ code: "OPERATION_TIMEOUT", message: "bounded operation or case deadline exceeded" })
    if (code !== 0 && !errors.length) errors.push({ code: cleanup.scopes_closed && cleanup.resources_closed ? "CLEANUP_FAILED" : "OPERATION_ERROR", message: "worker exited unsuccessfully" })
    return { loaded, options, bun: actualBun, runtimePID, cleanup, errors, identity: { role: settings.caseID, pid: child.pid, stopped }, streams_closed: streamClosed }
  } finally {
    clearTimeout(operationTimer)
    clearTimeout(caseTimer)
    kill()
    await reader.cancel().catch(() => {})
    const reaped = await Promise.race([child.exited.then(() => true), new Promise<false>((resolve) => { const timer = setTimeout(() => resolve(false), 10000); timer.unref() })])
    if (!reaped) throw new CorpusError("CLEANUP_FAILED", "owned child could not be reaped")
    await stderr
  }
}
