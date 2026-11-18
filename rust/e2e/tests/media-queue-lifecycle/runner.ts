import { serve } from "bun"
import { appendFile } from "node:fs/promises"
import { dirname, join } from "node:path"
import { createHash } from "node:crypto"
import { connect } from "node:net"
import { Effect, Layer } from "effect"
import { Image, ImageClient } from "@opencode/ai"
import { Auth, RequestExecutor } from "@opencode/ai/route"
import { FalImages } from "@opencode/ai/protocols/fal-images"

type Json = null | boolean | number | string | Json[] | { [key: string]: Json }
type Arguments =
  | { mode: "orchestrate"; result: string; lifecycle: string; token: string }
  | { mode: "submit" | "resume"; origin: string; token: string; phaseResult: string }
type WorkerReceipt = { phase: "submit" | "resume"; pid: number; startedAt: number; exitedAt: number; exitCode: number; exitedAwaited: true }
type Failure = { name: string; message: string }

const now = () => Date.now()
const args = parseArgs(Bun.argv.slice(2))
if (args.mode === "orchestrate") await orchestrate(args.result, args.lifecycle, args.token)
else await worker(args.mode, args.origin, args.token, args.phaseResult)

function parseArgs(values: string[]): Arguments {
  const options = new Map<string, string>()
  for (let index = 0; index < values.length; index += 2) {
    const key = values[index]
    const value = values[index + 1]
    if (!key?.startsWith("--") || !value || value.startsWith("--") || options.has(key)) throw new Error("Invalid runner arguments")
    options.set(key, value)
  }
  const mode = options.get("--mode")
  if (mode === "orchestrate") {
    const result = options.get("--result")
    const lifecycle = options.get("--lifecycle")
    const token = options.get("--token")
    if (options.size !== 4 || !result || !lifecycle || !token) throw new Error("Invalid orchestrator arguments")
    return { mode, result, lifecycle, token }
  }
  if (mode === "submit" || mode === "resume") {
    const origin = options.get("--origin")
    const token = options.get("--token")
    const phaseResult = options.get("--phase-result")
    if (options.size !== 4 || !origin || !token || !phaseResult) throw new Error("Invalid worker arguments")
    return { mode, origin, token, phaseResult }
  }
  throw new Error("Invalid runner mode")
}

async function worker(phase: "submit" | "resume", origin: string, tokenPath: string, phaseResultPath: string) {
  const startedAt = now()
  const receipt: Record<string, Json> = { phase, pid: process.pid, startedAt, settledAt: null, tokenSha256: null, utf8Bytes: null }
  let primaryError: Failure | null = null
  try {
    const endpoint = new URL(origin)
    if (endpoint.protocol !== "http:" || endpoint.hostname !== "127.0.0.1" || !endpoint.port) throw new Error("Worker origin must be local HTTP")
    const model = FalImages.model({ id: "fal-ai/flux/schnell", baseURL: origin, auth: Auth.none })
    const client = ImageClient.layer.pipe(Layer.provide(RequestExecutor.fetchLayer))
    if (phase === "submit") {
      const submission = await Effect.runPromise(Effect.scoped(Effect.gen(function* () {
        const generation = yield* Image.start({ model, prompt: "Hi" }).pipe(Effect.provide(client))
        return { token: generation.token, snapshot: snapshot(generation.snapshot) }
      })).pipe(Effect.provide(client)))
      const bytes = new TextEncoder().encode(JSON.stringify(submission.token))
      await Bun.write(tokenPath, bytes)
      receipt.snapshot = submission.snapshot
      receipt.tokenSha256 = digest(bytes)
      receipt.utf8Bytes = bytes.byteLength
    } else {
      const bytes = new Uint8Array(await Bun.file(tokenPath).arrayBuffer())
      const raw: unknown = JSON.parse(new TextDecoder("utf-8", { fatal: true }).decode(bytes))
      requireToken(raw, origin)
      const outcome = await Effect.runPromise(Effect.scoped(Effect.gen(function* () {
        const resumed = yield* Image.resume(model, raw).pipe(Effect.provide(client))
        const runningSnapshot = snapshot(resumed.snapshot)
        const completed = yield* resumed.refresh()
        const completedSnapshot = snapshot(completed.snapshot)
        const value = yield* completed.result()
        if (value.images.length !== 1) throw new Error("Expected one result image")
        const asset = value.images[0]
        if (asset.source.type !== "url") throw new Error("Expected URL image source")
        const image = { mediaType: asset.mediaType, source: { type: "url", url: asset.source.url } }
        yield* completed.cancel()
        return { runningSnapshot, completedSnapshot, cancelledSnapshot: snapshot(completed.snapshot), image }
      })).pipe(Effect.provide(client)))
      receipt.runningSnapshot = outcome.runningSnapshot
      receipt.snapshot = outcome.completedSnapshot
      receipt.cancelledSnapshot = outcome.cancelledSnapshot
      receipt.resultAsset = json(outcome.image)
      receipt.tokenSha256 = digest(bytes)
      receipt.utf8Bytes = bytes.byteLength
      receipt.resumeRead = true
    }
  } catch (error) {
    primaryError = safeError(error)
  }
  receipt.settledAt = now()
  receipt.primaryError = primaryError
  receipt.cleanupErrors = []
  await Bun.write(phaseResultPath, JSON.stringify(receipt))
  if (primaryError) process.exitCode = 1
}

async function orchestrate(resultPath: string, lifecyclePath: string, tokenPath: string) {
  const createdAt = now()
  const requests: { method: string; path: string; body: Json }[] = []
  let statusPolls = 0
  let origin = ""
  const server = serve({
    hostname: "127.0.0.1",
    port: 0,
    async fetch(request) {
      const url = new URL(request.url)
      const bytes = new Uint8Array(await request.arrayBuffer())
      const body: Json = bytes.byteLength ? json(JSON.parse(new TextDecoder().decode(bytes))) : null
      requests.push({ method: request.method, path: url.pathname, body })
      if (request.method === "POST" && url.pathname === "/fal-ai/flux/schnell") {
        return Response.json({ request_id: "j1", status_url: `${origin}/status/j1`, response_url: `${origin}/result/j1`, cancel_url: `${origin}/cancel/j1`, queue_position: 1 })
      }
      if (request.method === "GET" && url.pathname === "/status/j1") {
        statusPolls += 1
        return Response.json({ status: statusPolls === 1 ? "IN_PROGRESS" : "COMPLETED" })
      }
      if (request.method === "GET" && url.pathname === "/result/j1") return Response.json({ images: [{ url: `${origin}/asset.png`, content_type: "image/png" }] })
      if (request.method === "PUT" && url.pathname === "/cancel/j1") return Response.json({})
      return new Response("not found", { status: 404 })
    },
  })
  const port = server.port
  const portValid = typeof port === "number" && Number.isInteger(port) && port > 0 && port <= 65535
  if (portValid) origin = `http://127.0.0.1:${port}`
  const tokenState: { [key: string]: Json } = { existedBefore: false, existedAfterSubmit: false, resumeRead: false }
  const scopeState: { beforeDisposalAt: Json; afterDisposalAt: Json } = { beforeDisposalAt: null, afterDisposalAt: null }
  const receiverState: { port: Json; stopStartedAt: Json; stoppedAt: Json } = { port: portValid ? port : null, stopStartedAt: null, stoppedAt: null }
  const refusalState: { startedAt: Json; completedAt: Json; code: Json } = { startedAt: null, completedAt: null, code: null }
  const result: Record<string, Json> = {
    case: "MQ-FAL-RESUME-1", route: "media:fal-images", baseline: "3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a",
    origin, workers: [], token: tokenState, requests, scope: scopeState, receiver: receiverState, refusal: refusalState,
    primaryError: null, cleanupErrors: [], completedAt: null,
  }
  const receipts: WorkerReceipt[] = []
  const cleanupErrors: { stage: string; name: string; message: string }[] = []
  let primaryError: Failure | null = null
  try {
    await Bun.write(lifecyclePath, "")
    tokenState.existedBefore = await Bun.file(tokenPath).exists()
    if (!portValid) throw new Error("Invalid local server port")
    if (tokenState.existedBefore !== false) throw new Error("Token path already existed")
    await Effect.runPromise(Effect.scoped(Effect.gen(function* () {
      yield* Effect.acquireRelease(Effect.succeed(undefined), () => Effect.tryPromise({
        try: async () => {
          const marked = await marker(lifecyclePath, "before-app-disposal")
          scopeState.beforeDisposalAt = marked.epoch
        },
        catch: (error) => { cleanupErrors.push({ stage: "before-app-disposal", ...safeError(error) }); return error },
      }).pipe(Effect.ignore))
      yield* Effect.tryPromise(() => runWorkers(origin, tokenPath, receipts, tokenState, result))
    })))
  } catch (error) {
    primaryError = safeError(error)
  } finally {
    if (scopeState.beforeDisposalAt !== null) {
      try {
        const afterMarker = await marker(lifecyclePath, "after-app-disposal")
        scopeState.afterDisposalAt = afterMarker.epoch
        if (afterMarker.epoch - Number(scopeState.beforeDisposalAt) > 10000) throw new Error("Application scope exceeded its deadline")
      } catch (error) {
        cleanupErrors.push({ stage: "after-app-disposal", ...safeError(error) })
      }
    }
    if (primaryError === null) {
      try {
        assertContract(result, requests, origin, receipts)
      } catch (error) {
        primaryError = safeError(error)
      }
    }
    if (now() - createdAt > 30000) primaryError ??= { name: "Error", message: "Orchestrator exceeded its deadline" }
    result.workers = receipts.map((receipt) => ({ ...receipt }))
    result.requestCount = requests.length
    result.request = requests[0] ?? null
    result.primaryError = primaryError
    result.cleanupErrors = cleanupErrors
    receiverState.stopStartedAt = now()
    try {
      await Promise.resolve(server.stop(true))
      receiverState.stoppedAt = now()
    } catch (error) {
      cleanupErrors.push({ stage: "server-stop", ...safeError(error) })
    }
    if (portValid && typeof port === "number") {
      try {
        const refused = await tcpRefusal(port)
        refusalState.startedAt = refused.startedAt
        refusalState.completedAt = refused.completedAt
        refusalState.code = refused.code
        if (refused.code !== "ECONNREFUSED" || refused.completedAt - refused.startedAt > 3000) throw new Error("TCP refusal check failed")
      } catch (error) {
        cleanupErrors.push({ stage: "tcp-refusal", ...safeError(error) })
      }
    }
    result.primaryError = primaryError
    result.cleanupErrors = cleanupErrors
    result.completedAt = now()
    await Bun.write(resultPath, JSON.stringify(result))
    if (primaryError || cleanupErrors.length) process.exitCode = 1
  }
}

async function runPhase(phase: "submit" | "resume", origin: string, tokenPath: string, receipts: WorkerReceipt[]) {
  const resultPath = join(dirname(tokenPath), `${phase}-result.json`)
  const stdoutPath = join(dirname(tokenPath), `${phase}-stdout.log`)
  const stderrPath = join(dirname(tokenPath), `${phase}-stderr.log`)
  const startedAt = now()
  const child = Bun.spawn([process.execPath, "--no-env-file", import.meta.path, "--mode", phase, "--origin", origin, "--token", tokenPath, "--phase-result", resultPath], { stdout: "pipe", stderr: "pipe" })
  const output = Promise.all([new Response(child.stdout).text(), new Response(child.stderr).text()])
  let timedOut = false
  const timeout = setTimeout(() => { timedOut = true; child.kill("SIGKILL") }, 8000)
  let exitCode: number
  try {
    exitCode = await child.exited
    const exitedAt = now()
    receipts.push({ phase, pid: child.pid, startedAt, exitedAt, exitCode, exitedAwaited: true })
    const [stdout, stderr] = await output
    await Promise.all([Bun.write(stdoutPath, stdout), Bun.write(stderrPath, stderr)])
  } finally {
    clearTimeout(timeout)
  }
  const receipt = receipts[receipts.length - 1]
  const exitedAt = receipt.exitedAt
  if (timedOut || exitedAt - startedAt > 8000) throw new Error(`${phase} worker exceeded its deadline`)
  if (exitCode !== 0) throw new Error(`${phase} worker failed`)
  const phaseResult = object(json(await Bun.file(resultPath).json()))
  const workerCleanupErrors = member(phaseResult, "cleanupErrors")
  if (member(phaseResult, "primaryError") !== null || !Array.isArray(workerCleanupErrors) || workerCleanupErrors.length) throw new Error(`${phase} worker reported an operation failure`)
  if (member(phaseResult, "phase") !== phase || member(phaseResult, "pid") !== child.pid) throw new Error(`${phase} worker result identity did not match its process`)
  if (typeof member(phaseResult, "settledAt") !== "number") throw new Error(`${phase} worker did not record scope settlement`)
}

async function runWorkers(origin: string, tokenPath: string, receipts: WorkerReceipt[], tokenState: { [key: string]: Json }, result: Record<string, Json>) {
  await runPhase("submit", origin, tokenPath, receipts)
  const submitValue = object(json(await Bun.file(join(dirname(tokenPath), "submit-result.json")).json()))
  tokenState.existedAfterSubmit = await Bun.file(tokenPath).exists()
  tokenState.submitSha256 = member(submitValue, "tokenSha256")
  tokenState.utf8Bytes = member(submitValue, "utf8Bytes")
  result.submitSnapshot = member(submitValue, "snapshot")
  await runPhase("resume", origin, tokenPath, receipts)
  const resumeValue = object(json(await Bun.file(join(dirname(tokenPath), "resume-result.json")).json()))
  tokenState.resumeRead = member(resumeValue, "resumeRead")
  tokenState.resumeSha256 = member(resumeValue, "tokenSha256")
  tokenState.resumeUtf8Bytes = member(resumeValue, "utf8Bytes")
  result.resumeSnapshot = member(resumeValue, "runningSnapshot")
  result.completedSnapshot = member(resumeValue, "snapshot")
  result.cancelledSnapshot = member(resumeValue, "cancelledSnapshot")
  result.resultAsset = member(resumeValue, "resultAsset")
  result.cancelOutcome = "success"
  result.remoteCancellationOutcome = "not-observed"
}

async function marker(path: string, event: "before-app-disposal" | "after-app-disposal") {
  const epoch = now()
  const iso = new Date(epoch).toISOString()
  await appendFile(path, `${JSON.stringify({ event, at: iso, pid: process.pid })}\n`)
  return { epoch, iso }
}

async function tcpRefusal(port: number) {
  const startedAt = now()
  const outcome = await new Promise<{ code: string | null }>((resolve, reject) => {
    const socket = connect({ host: "127.0.0.1", port })
    const timer = setTimeout(() => {
      socket.destroy()
      socket.removeAllListeners()
      reject(new Error("TCP refusal check timed out"))
    }, 3000)
    const finish = (code: string | null) => {
      clearTimeout(timer)
      socket.removeAllListeners()
      socket.destroy()
      resolve({ code })
    }
    socket.once("error", (error) => finish(errorCode(error)))
    socket.once("connect", () => finish(null))
  })
  return { startedAt, completedAt: now(), code: outcome.code }
}

function assertContract(result: Record<string, Json>, requests: { method: string; path: string; body: Json }[], origin: string, receipts: WorkerReceipt[]) {
  const expected = [
    { method: "POST", path: "/fal-ai/flux/schnell", body: { prompt: "Hi" } },
    { method: "GET", path: "/status/j1", body: null },
    { method: "GET", path: "/status/j1", body: null },
    { method: "GET", path: "/result/j1", body: null },
    { method: "PUT", path: "/cancel/j1", body: null },
  ]
  if (stable(requests) !== stable(expected)) throw new Error("Unexpected HTTP request trace")
  if (receipts.length !== 2 || receipts[0].phase !== "submit" || receipts[1].phase !== "resume" || receipts[0].pid === receipts[1].pid || receipts[1].startedAt < receipts[0].exitedAt || receipts.some((receipt) => receipt.exitCode !== 0 || !receipt.exitedAwaited)) throw new Error("Worker process lifecycle did not match the contract")
  if (stable(result.submitSnapshot) !== stable({ id: "j1", status: "queued", position: 1 })) throw new Error("Unexpected submit snapshot")
  const running = object(result.resumeSnapshot)
  const completed = object(result.completedSnapshot)
  if (member(running, "id") !== "j1" || member(running, "status") !== "running" || member(completed, "id") !== "j1" || member(completed, "status") !== "completed") throw new Error("Unexpected resume lifecycle snapshots")
  if (stable(result.cancelledSnapshot) !== stable(result.completedSnapshot)) throw new Error("Cancel changed the local snapshot")
  if (stable(result.resultAsset) !== stable({ mediaType: "image/png", source: { type: "url", url: `${origin}/asset.png` } })) throw new Error("Unexpected result image")
  const token = object(result.token)
  if (member(token, "existedBefore") !== false || member(token, "existedAfterSubmit") !== true || member(token, "resumeRead") !== true) throw new Error("Queue token persistence failed")
  const submitHash = member(token, "submitSha256")
  if (typeof submitHash !== "string" || !/^[0-9a-f]{64}$/.test(submitHash) || submitHash !== member(token, "resumeSha256")) throw new Error("Queue token hash changed")
  const byteLength = member(token, "utf8Bytes")
  if (typeof byteLength !== "number" || byteLength <= 0 || member(token, "resumeUtf8Bytes") !== byteLength) throw new Error("Queue token byte length changed")
}

function snapshot(value: { id: string; status: string; position?: number }): Json {
  const output: { [key: string]: Json } = { id: value.id, status: value.status }
  if (value.position !== undefined) output.position = value.position
  return output
}

function requireToken(value: unknown, origin: string): asserts value is { requestID: string; statusURL: string; responseURL: string; cancelURL: string } {
  const token = object(json(value))
  if (Object.keys(token).length !== 4) throw new Error("Unexpected queue token keys")
  const requestID = member(token, "requestID")
  const statusURL = member(token, "statusURL")
  const responseURL = member(token, "responseURL")
  const cancelURL = member(token, "cancelURL")
  if (requestID !== "j1" || statusURL !== `${origin}/status/j1` || responseURL !== `${origin}/result/j1` || cancelURL !== `${origin}/cancel/j1`) throw new Error("Unexpected queue token")
}

function object(value: Json): { [key: string]: Json } {
  if (typeof value !== "object" || value === null || Array.isArray(value)) throw new Error("Expected JSON object")
  return value
}

function member(value: { [key: string]: Json }, key: string): Json {
  if (!(key in value)) throw new Error(`Missing ${key}`)
  return value[key]
}

function json(value: unknown): Json {
  if (value === null || typeof value === "string" || typeof value === "number" || typeof value === "boolean") return value
  if (Array.isArray(value)) return value.map(json)
  if (typeof value === "object") {
    const output: { [key: string]: Json } = {}
    for (const [key, item] of Object.entries(value)) output[key] = json(item)
    return output
  }
  return null
}

function stable(value: Json): string {
  if (Array.isArray(value)) return `[${value.map(stable).join(",")}]`
  if (typeof value === "object" && value !== null) return `{${Object.keys(value).sort().map((key) => `${JSON.stringify(key)}:${stable(value[key])}`).join(",")}}`
  return JSON.stringify(value)
}

function digest(bytes: Uint8Array) {
  return createHash("sha256").update(bytes).digest("hex")
}

function errorCode(error: unknown): string | null {
  if (typeof error !== "object" || error === null || !("code" in error)) return null
  return typeof error.code === "string" ? error.code : null
}

function safeError(error: unknown): Failure {
  if (error instanceof Error) return { name: error.name, message: error.message }
  return { name: "Error", message: "Unknown failure" }
}
