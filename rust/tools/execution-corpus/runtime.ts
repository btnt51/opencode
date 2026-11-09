import { mkdir } from "node:fs/promises"
import { join } from "node:path"
import { fileURLToPath } from "node:url"
import type { Json, Operation, Outcome } from "./evidence"
import { stop, within } from "./process"

type Loaded = { path: string; realpath: string; sha256: string }
type Identity = { role: string; pid: number; stopped: boolean }
type Frame = {
  type: string
  value?: unknown
  code?: string
  options?: Json
  bun?: { path: string; version: string; sha256: string }
  pid?: number
  message?: string
}
export async function runtime(settings: {
  bun: string
  root: string
  directory: string
  caseID: string
  operation: (value: Operation) => void
  outcome: (value: Outcome) => void
}) {
  await mkdir(settings.directory, { recursive: true })
  const child = Bun.spawn([settings.bun, "--no-env-file", fileURLToPath(new URL("worker.ts", import.meta.url))], {
    cwd: settings.directory,
    detached: true,
    stdin: "ignore",
    stdout: "pipe",
    stderr: "pipe",
    env: {
      PATH: "/usr/bin:/bin",
      OPENCODE_TEST_HOME: settings.directory,
      TMPDIR: settings.directory,
      TMP: settings.directory,
      TEMP: settings.directory,
      XDG_CONFIG_HOME: join(settings.directory, "config"),
      XDG_DATA_HOME: join(settings.directory, "data"),
      XDG_CACHE_HOME: join(settings.directory, "cache"),
      XDG_STATE_HOME: join(settings.directory, "state"),
      M0G_BASELINE_ROOT: settings.root,
      M0G_CASE: settings.caseID,
    },
  })
  const identities = new Map<number, Identity>()
  let ready = false
  let options: Json = null
  let actualBun: Frame["bun"]
  let runtimePID: number | undefined
  let stopped = false
  let streamsClosed = false
  let cleanup = { scopes_closed: false, resources_closed: false }
  let loaded: Loaded[] = []
  const errors: { code: string; message: string }[] = []
  const expired = Promise.withResolvers<never>()
  const timeout = () => expired.reject(new Error("operation timeout"))
  let operationTimer = setTimeout(timeout, 75000)
  const caseTimer = setTimeout(timeout, settings.caseID === "bootstrap" ? 75000 : 300000)
  const stderr = new Response(child.stderr).text()
  const reader = child.stdout.getReader()
  const output = (async () => {
    const decoder = new TextDecoder()
    let buffered = ""
    while (true) {
      const chunk = await reader.read()
      if (chunk.done) break
      buffered += decoder.decode(chunk.value, { stream: true })
      while (buffered.includes("\n")) {
        const newline = buffered.indexOf("\n")
        const frame = JSON.parse(buffered.slice(0, newline)) as Frame
        buffered = buffered.slice(newline + 1)
        clearTimeout(operationTimer)
        operationTimer = setTimeout(timeout, 75000)
        if (frame.type === "identity") {
          const value = frame.value as Identity
          identities.set(value.pid, value)
        }
        if (frame.type === "ready") {
          ready = true
          options = frame.options ?? null
          actualBun = frame.bun
          runtimePID = frame.pid
        }
        if (frame.type === "operation") settings.operation(frame.value as Operation)
        if (frame.type === "outcome") settings.outcome(frame.value as Outcome)
        if (frame.type === "loaded") loaded = frame.value as Loaded[]
        if (frame.type === "cleanup") cleanup = frame.value as typeof cleanup
        if (frame.type === "error" || frame.type === "bootstrap-error")
          errors.push({ code: frame.code ?? "OPERATION_ERROR", message: frame.message ?? "worker failed" })
      }
    }
    if (buffered) throw new Error("incomplete worker frame")
    return true
  })()
  try {
    const [code, , diagnostics] = await Promise.race([Promise.all([child.exited, output, stderr]), expired.promise])
    streamsClosed = true
    if (!ready)
      errors.push({
        code: diagnostics.match(/BASELINE_(IMPORT_ESCAPE|DIRTY|IDENTITY)/)?.[0] ?? "BOOTSTRAP_FAILED",
        message: "public runtime bootstrap failed",
      })
    if (code !== 0 && !errors.length) errors.push({ code: "OPERATION_ERROR", message: "worker exited unsuccessfully" })
  } catch {
    errors.push({
      code: ready ? "OPERATION_TIMEOUT" : "BOOTSTRAP_FAILED",
      message: "bounded public runtime operation failed",
    })
  } finally {
    clearTimeout(operationTimer)
    clearTimeout(caseTimer)
    const termination = await stop(child, settings.caseID, [...identities.values()], 9000).catch(() => null)
    if (termination) {
      stopped = termination.stopped
      termination.identities.forEach((value) => identities.set(value.pid, value))
    }
    if (!stopped) errors.push({ code: "CLEANUP_FAILED", message: "owned process tree stop unproven" })
    const drained = await within(Promise.all([output, stderr]), 1000).then(
      () => true,
      () => false,
    )
    if (!drained) {
      cleanup.resources_closed = false
      errors.push({ code: "CLEANUP_FAILED", message: "owned runtime streams did not close" })
      await reader.cancel().catch(() => {})
    }
    streamsClosed = drained
  }
  return {
    identities: [...identities.values()].filter((value) => value.pid !== child.pid),
    loaded,
    options,
    bun: actualBun,
    runtimePID,
    cleanup,
    errors,
    identity: { role: settings.caseID, pid: child.pid, stopped },
    streams_closed: streamsClosed,
  }
}
