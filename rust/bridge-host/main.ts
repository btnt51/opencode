import type { ClaudeInput } from "./claude-agent"
import type { VcsInput } from "./vcs"
import { mkdtemp, rm } from "node:fs/promises"
import { statSync } from "node:fs"
import { tmpdir } from "node:os"
import { isAbsolute, join } from "node:path"
import type { PreparedHttpInput, PreparedModelInput } from "../../packages/sdk/src/internal/host"
import type { SessionModelRequest, SessionRetry } from "@opencode/plugin/effect/session"
import { validRetry } from "./retry"
import { generation } from "./generation"
import { Console } from "node:console"
import { isIPv4 } from "node:net"
import type { ShellNetwork } from "./shell-network"
import { validPluginTarget } from "./plugin-target"

// Capture the protocol writer before routing plugin and application logging.
const output = process.stdout.write.bind(process.stdout)
Object.assign(console, new Console(process.stderr, process.stderr))
const formatterEnvironment = Object.fromEntries(Object.entries(process.env).filter((entry): entry is [string, string] => entry[1] !== undefined))
const packageRegistry = process.env.npm_config_registry ?? process.env.NPM_CONFIG_REGISTRY
// An explicit local executable is a host capability, not plugin environment.
const claudeExecutable = process.env.OPENCODE_CLAUDE_PATH || Bun.which("claude") || undefined
const claudeConfigDirectory = process.env.CLAUDE_CONFIG_DIR || (process.env.HOME ? join(process.env.HOME, ".claude") : undefined)
const temporary = await mkdtemp(join(tmpdir(), "opencode-rust-bridge-"))
// Configuration and credentials from the invoking shell are not bridge inputs.
const inherited = new Set([
  "PATH",
  "TMPDIR",
  "TMP",
  "TEMP",
  "LANG",
  "LC_ALL",
  "TERM",
  "NO_COLOR",
  "SYSTEMROOT",
  "WINDIR",
  ...(process.argv.slice(2).join(" ") === "--allow-provider-env OPENROUTER_API_KEY" ? ["OPENROUTER_API_KEY"] : []),
])
for (const key of Object.keys(process.env)) {
  if (!inherited.has(key.toUpperCase())) delete process.env[key]
}
process.env.HOME = temporary
process.env.XDG_CONFIG_HOME = join(temporary, "config")
process.env.XDG_DATA_HOME = join(temporary, "data")
process.env.XDG_CACHE_HOME = join(temporary, "cache")
process.env.XDG_STATE_HOME = join(temporary, "state")

import { createSDK, type Active, type IntegrationInput } from "./sdk"
let networks: ShellNetwork | undefined
let active: Active | undefined
let activeDirectory: string | undefined
const instances = new Map<
  string,
  {
    active: Active
    mode: "promise" | "effect" | "legacy"
    directory: string
    plugins: string[]
    formatter?: unknown
    storage?: boolean
    pluginOptions?: Record<string, Record<string, unknown>>
  }
>()
let sequence = 0
const pending = new Map<
  string,
  { resolve: (value: unknown) => void; reject: (error: unknown) => void; timer: ReturnType<typeof setTimeout> }
>()
class BridgeError extends Error {
  constructor(readonly code: string) {
    super(code)
  }
}
async function reverse(method: string, instance?: string, input: unknown = null) {
  const callID = `host-${++sequence}`
  const result = new Promise<unknown>((resolve, reject) => {
    const timer = setTimeout(() => {
      pending.delete(callID)
      reject(new BridgeError("TIMEOUT"))
    }, 1000)
    pending.set(callID, { resolve, reject, timer })
  })
  await respond({ bridge: "m1c", kind: "call", callID, method, instance, input })
  return result
}
async function handle(method: string, instance?: string) {
  return ((await reverse(method, instance)) as { instance: string }).instance
}
let status = 0
const message = (error: unknown) =>
  error instanceof Error ? error.message || error.name : String(error) || "Unknown error"
let writing = Promise.resolve()
const respond = (value: unknown) => {
  const frame = JSON.stringify(value)
  if (Buffer.byteLength(frame) > 1048576) {
    output('{"id":null,"ok":false,"error":{"code":"FRAME_TOO_LARGE","message":"Frame exceeds limit"}}\n', () =>
      process.exit(1),
    )
    return new Promise<void>(() => {})
  }
  writing = writing.then(
    () =>
      new Promise<void>((resolve, reject) => {
        output(frame + "\n", (error) => (error ? reject(error) : resolve()))
      }),
  )
  return writing
}
const failure = (id: unknown, code: string, error: unknown) =>
  respond({ id, ok: false, error: { code, message: message(error) } })

const streams = generation(respond, failure, { executable: claudeExecutable, configDirectory: claudeConfigDirectory })
async function bounded<T>(work: Promise<T>, ms = 5000): Promise<T> {
  let timer: ReturnType<typeof setTimeout> | undefined
  try {
    return await Promise.race([
      work,
      new Promise<never>((_, reject) => {
        timer = setTimeout(() => reject(new BridgeError("TIMEOUT")), ms)
      }),
    ])
  } finally {
    clearTimeout(timer)
  }
}
const controls = new Set<Promise<void>>()
const constructions = new Set<AbortController>()
async function construct(
  mode: "promise" | "effect" | "legacy",
  directory: string,
  plugins: string[],
  instance?: string,
  formatter?: unknown,
  storage = false,
  pluginOptions: Record<string, Record<string, unknown>> = {},
  credentialScope?: string,
) {
  const abort = new AbortController()
  constructions.add(abort)
  let dispose: (() => Promise<void>) | undefined
  const work = createSDK(
    mode,
    directory,
    plugins,
    temporary,
    instance,
    reverse,
    abort.signal,
    (close) => {
      dispose = close
    },
    formatter === undefined ? undefined : { config: formatter, environment: formatterEnvironment },
    packageRegistry,
    storage,
    pluginOptions,
    credentialScope,
    claudeExecutable,
    claudeConfigDirectory,
  )
  try {
    return await bounded(work, 60000)
  } catch (error) {
    abort.abort()
    const deadline = setTimeout(() => process.exit(1), 4500)
    try {
      await Promise.allSettled([work, dispose?.()])
    } finally {
      clearTimeout(deadline)
    }
    throw error
  } finally {
    constructions.delete(abort)
  }
}
const modelSockets = await (async () => {
  if (process.argv.slice(2).join(" ") !== "--model-ws-worker") return
  const { modelWebSocket } = await import("./model-ws")
  return modelWebSocket(respond)
})()

async function cleanup() {
  await bounded(
    (async () => {
      for (const abort of constructions) abort.abort()
      const controlled = await Promise.allSettled(controls)
      const closing = [networks?.shutdown(), modelSockets?.close(), streams.close(), ...(active ? [active.close()] : [])]
      active = undefined
      activeDirectory = undefined
      for (const [instance, entry] of instances) {
        closing.push(entry.active.close().finally(() => entry.formatter === undefined ? reverse("instance.release", instance).then(() => {}) : Promise.resolve()))
        instances.delete(instance)
      }
      const results = await Promise.allSettled(closing)
      if ([...controlled, ...results].some((result) => result.status === "rejected"))
        throw new Error("Bridge cleanup failed")
    })(),
  )
}

async function* lines() {
  let pending = Buffer.alloc(0)
  for await (const chunk of process.stdin) {
    pending = Buffer.concat([pending, Buffer.from(chunk)])
    while (true) {
      const end = pending.indexOf(10)
      if (end < 0) break
      if (end > 1048576) throw new Error("Frame exceeds limit")
      yield pending.subarray(0, end).toString("utf8")
      pending = pending.subarray(end + 1)
    }
    if (pending.length > 1048576) throw new Error("Frame exceeds limit")
  }
  if (pending.length) yield pending.toString("utf8")
}

type Envelope = Record<string, unknown> & { id: string | number; op: string }
type Job = {
  request: Envelope
  cancelled: boolean
  responded: boolean
  abort: AbortController
  settled: Promise<void>
  acknowledgements: Promise<void>
  done: Promise<void>
}
let ordinary: Job | undefined
const modelJobs = new Map<string | number, Job>()
const closingInstances = new Set<string>()
let lifecycleClosing = false
const success = (id: unknown, result: unknown) => respond({ id, ok: true, result })
function validOpen(request: Envelope) {
  const plugins = request.plugins
  if (
    !(request.mode === "promise" || request.mode === "effect" || request.mode === "legacy") ||
    typeof request.directory !== "string" ||
    !isAbsolute(request.directory) ||
    !Array.isArray(plugins) ||
    !plugins.every(validPluginTarget) ||
    (request.pluginOptions !== undefined &&
      (!request.pluginOptions ||
        typeof request.pluginOptions !== "object" ||
        Array.isArray(request.pluginOptions) ||
        Object.entries(request.pluginOptions).some(
          ([target, options]) => !plugins.includes(target) || !options || typeof options !== "object" || Array.isArray(options),
        ))) ||
    (request.credentialScope !== undefined && (request.storage !== true || typeof request.credentialScope !== "string" || !request.credentialScope.length)) ||
    (request.storage !== undefined && (request.op !== "instance.open" || typeof request.storage !== "boolean")) ||
    (request.formatter !== undefined && (request.op !== "instance.open" || request.mode !== "effect" || plugins.length !== 0))
  )
    return false
  try {
    return statSync(request.directory).isDirectory()
  } catch {
    return false
  }
}
function integrationInput(value: unknown): IntegrationInput | undefined {
  if (!value || typeof value !== "object" || Array.isArray(value)) return
  const input = value as Record<string, unknown>
  if (input.operation === "remove" && typeof input.credentialID === "string" && input.credentialID.length) return { operation: "remove", credentialID: input.credentialID }
  if (input.operation === "list" && Object.keys(input).length === 1) return { operation: "list" }
  if (typeof input.integrationID !== "string" || !input.integrationID.length) return
  if (input.operation === "get") return { operation: "get", integrationID: input.integrationID }
  if (
    input.operation === "connect" &&
    typeof input.methodID === "string" &&
    input.methodID.length &&
    (input.label === undefined || typeof input.label === "string")
  )
    return { operation: "connect", integrationID: input.integrationID, methodID: input.methodID, label: input.label }
  if (typeof input.attemptID !== "string" || !input.attemptID.length) return
  if (input.operation === "status")
    return { operation: "status", integrationID: input.integrationID, attemptID: input.attemptID }
  if (input.operation === "complete" && typeof input.code === "string")
    return { operation: "complete", integrationID: input.integrationID, attemptID: input.attemptID, code: input.code }
}

async function dispatch(request: Envelope, job: Job) {
  const reply = (result: unknown) => {
    if (job.cancelled || job.responded) return Promise.resolve()
    job.responded = true
    return success(request.id, result)
  }
  try {
    if (request.op === "open" || request.op === "instance.open") {
      if (!validOpen(request)) throw new BridgeError("INVALID_REQUEST")
      if (request.op === "open" && active) throw new BridgeError("INVALID_STATE")
      if (request.op === "instance.open" && (request.formatter === undefined
        ? [...instances.values()].filter((entry) => entry.formatter === undefined).length >= 4
        : [...instances.values()].some((entry) => entry.formatter !== undefined))) throw new BridgeError("LIMIT_EXCEEDED")
      const mode = request.mode as "promise" | "effect" | "legacy"
      const directory = request.directory as string
      const plugins = request.plugins as string[]
      const instance = request.op === "instance.open" ? request.formatter === undefined ? await handle("instance.create") : `formatter-${++sequence}` : undefined
      try {
        const pluginOptions = request.pluginOptions as Record<string, Record<string, unknown>> | undefined
        const sdk = await construct(mode, directory, plugins, instance, request.formatter, request.storage === true, pluginOptions, request.credentialScope as string | undefined)
        if (instance) instances.set(instance, { active: sdk, mode, directory, plugins, formatter: request.formatter, storage: request.storage === true, pluginOptions })
        else { active = sdk; activeDirectory = directory }
        await reply(instance ? { instance } : { mode })
      } catch {
        if (instance && request.formatter === undefined) await reverse("instance.release", instance)
        throw new BridgeError(instance ? "INSTANCE_FAILED" : "OPEN_FAILED")
      }
      return
    }
    if (request.op === "snapshot.project" || request.op === "snapshot.restore") {
      const { project, restore, validFiles, validPairs } = await import("./snapshot")
      if (typeof request.directory !== "string" || !isAbsolute(request.directory) || typeof request.database !== "string" || !isAbsolute(request.database)) throw new BridgeError("INVALID_REQUEST")
      if (request.op === "snapshot.restore") {
        if (!validFiles(request.files) || Object.keys(request).some((key) => !["id", "op", "directory", "database", "files"].includes(key))) throw new BridgeError("INVALID_REQUEST")
        await reply(await restore(request.directory, request.database, temporary, job.abort.signal, request.files))
        return
      }
      if (!validPairs(request.pairs) || request.previous !== null && !validFiles(request.previous) || Object.keys(request).some((key) => !["id", "op", "directory", "database", "pairs", "previous"].includes(key))) throw new BridgeError("INVALID_REQUEST")
      await reply(await project(request.directory, request.database, temporary, job.abort.signal, request.pairs, request.previous === null ? [] : request.previous as { path: string; tree: string }[]))
      return
    }
    if (request.op === "snapshot.diff") {
      const { diff } = await import("./snapshot")
      await reply(await diff(request.directory as string, request.database as string, temporary, job.abort.signal, request.from as string, request.to as string))
      return
    }
    if (request.op === "snapshot.capture") {
      const { capture } = await import("./snapshot")
      await reply(await capture(request.directory as string, request.database as string, temporary, job.abort.signal))
      return
    }
    if (request.op === "shell.network.open") {
      // execute validates the entire policy before importing broker capabilities.
      try {
        const { ShellNetwork } = await import("./shell-network")
        networks ??= new ShellNetwork()
        await reply(await networks.open(request.policy as { allow: [{ host: string; ports: [number]; private: true }] }))
      } catch {
        throw new BridgeError("NETWORK_POLICY_UNAVAILABLE")
      }
      return
    }
    if (request.op === "shell.network.close") {
      if (!networks || !await networks.close(request.lease as string)) throw new BridgeError("INVALID_HANDLE")
      await reply(null)
      return
    }
    if (request.op === "form.scalar") {
      const { scalar } = await import("./form-validation")
      try { await reply(scalar(request.input)) } catch { throw new BridgeError("INVALID_REQUEST") }
      return
    }
    const selected = request.instance === undefined ? active : instances.get(request.instance as string)?.active
    if (!selected) throw new BridgeError(request.instance === undefined ? "INVALID_STATE" : "INVALID_HANDLE")
    const invoke = async (work: Promise<unknown>) => {
      try {
        return await bounded(work, Number(request.timeoutMs ?? 5000))
      } catch (error) {
        job.abort.abort()
        const deadline = setTimeout(() => process.exit(1), 4500)
        try {
          await Promise.allSettled([work])
        } finally {
          clearTimeout(deadline)
        }
        throw error
      }
    }
    if (request.op === "application.call") {
      if (!request.input || typeof request.input !== "object" || Array.isArray(request.input)) throw new BridgeError("INVALID_REQUEST")
      const input = request.input as Record<string, unknown>
      if (input.operation === "commands") {
        await reply(selected.commands ? await selected.commands() : [])
        return
      }
      if (input.operation !== "rpc" || typeof input.rpcID !== "string" || typeof input.method !== "string") throw new BridgeError("INVALID_REQUEST")
      await reply(selected.publicCall ? await invoke(selected.publicCall(input.rpcID, input.method, input.input, job.abort.signal)) : { ok: false, type: "rpc.unavailable", message: `RPC is unavailable: ${input.rpcID}` })
      return
    }
    if (request.op === "plugins.list") {
      await reply(selected.pluginList ? await selected.pluginList() : [])
      return
    }
    if (request.op === "vcs.call") {
      if (!selected.vcs || !["info", "diff"].includes(String(request.operation)) || !validVcsInput(request.input, request.operation)) throw new BridgeError("INVALID_REQUEST")
      await reply(await invoke(selected.vcs(request.operation as "info" | "diff", request.input, job.abort.signal)))
      return
    }
    if (request.op === "claude.call") {
      const input = request.input
      if (!input || typeof input !== "object" || Array.isArray(input)) throw new BridgeError("INVALID_REQUEST")
      const fields = input as Record<string, unknown>
      for (const key of ["settings", "body", "headers"]) {
        const value = fields[key]
        if (value !== undefined && (!value || typeof value !== "object" || Array.isArray(value))) throw new BridgeError("INVALID_REQUEST")
      }
      if (fields.headers !== undefined && Object.values(fields.headers as Record<string, unknown>).some((value) => typeof value !== "string")) throw new BridgeError("INVALID_REQUEST")
      if (!["models", "get", "connect", "text"].includes(String(fields.operation)) ||
        (fields.operation === "connect" && (fields.methodID !== "claude-login" || fields.label !== undefined && typeof fields.label !== "string")) ||
        (fields.operation === "text" && (typeof fields.modelID !== "string" || !fields.modelID.length || typeof fields.prompt !== "string"))) throw new BridgeError("INVALID_REQUEST")
      if (!selected.claude) throw new BridgeError("INVALID_STATE")
      await reply(await invoke(selected.claude(input as ClaudeInput, job.abort.signal)))
      return
    }
    if (request.op === "integration.call") {
      const input = integrationInput(request.input)
      if (!input || !selected.integration) throw new BridgeError("INVALID_REQUEST")
      await reply(await invoke(selected.integration(input, job.abort.signal)))
      return
    }
    const result =
      request.op === "agents.list"
        ? await selected.list()
        : request.op === "skills.list"
          ? await invoke(selected.skills ? selected.skills(job.abort.signal) : Promise.reject(new Error("Unsupported skill registry")))
        : request.op === "model.prepare"
          ? await invoke(selected.modelPrepare ? selected.modelPrepare(request.input as PreparedModelInput, job.abort.signal) : Promise.reject(new Error("Unsupported prepared model hook")))
        : request.op === "model.http"
          ? await invoke(selected.modelHttp ? selected.modelHttp(request.input as PreparedHttpInput, job.abort.signal) : Promise.reject(new Error("Unsupported model HTTP hook")))
        : request.op === "model.execute"
          ? await invoke(selected.modelExecute ? selected.modelExecute(request.input as PreparedModelInput, job.abort.signal) : Promise.reject(new Error("Unsupported prepared model request")))
        : request.op === "model.request"
          ? await invoke(selected.modelRequest ? selected.modelRequest(request.event as SessionModelRequest, job.abort.signal) : Promise.reject(new Error("Unsupported model hook")))
        : request.op === "session.retry"
          ? await invoke(selected.retry(request.event as SessionRetry, job.abort.signal))
          : await invoke(selected.call(request.rpcID as string, request.method as string, request.input, job.abort.signal))
    await reply(result)
  } catch (error) {
    if (!job.cancelled && !job.responded) {
      job.responded = true
      await failure(
        request.id,
        error instanceof BridgeError ? error.code : "CALL_FAILED",
        error instanceof BridgeError ? error.code : "RPC call failed",
      )
    }
    if (error instanceof BridgeError && error.code === "OPEN_FAILED") {
      await writing
      await rm(temporary, { recursive: true, force: true })
      process.exit(1)
    }
    if (error instanceof BridgeError && error.code === "TIMEOUT") job.abort.abort()
  }
}
async function cancelOwned(request: Envelope) {
  if (
    !(typeof request.requestID === "string" || Number.isSafeInteger(request.requestID)) ||
    request.id === request.requestID
  ) {
    await failure(request.id, "INVALID_REQUEST", "Invalid fields")
    return
  }
  const job = modelJobs.get(request.requestID as string | number) ?? ordinary
  if (
    !job ||
    !(request.op === "session.retry.cancel"
      ? ["session.retry", "model.prepare", "model.http", "model.execute"].includes(job.request.op)
      : job.request.op === "rpc.call" && job.request.rpcID === "opencode.bridge.legacyTools" && job.request.method === "execute" &&
        typeof job.request.input === "object" && job.request.input !== null &&
        (job.request.input as { name?: unknown }).name === "echo") ||
    job.request.id !== request.requestID ||
    (job.responded && !job.cancelled)
  ) {
    await success(request.id, { cancelled: false })
    return
  }
  const accepting = !job.cancelled
  if (accepting) {
    job.cancelled = true
    job.abort.abort()
  }
  // Keep the ordinary slot through cleanup, the original reply and ordered acknowledgements.
  job.acknowledgements = job.acknowledgements.then(async () => {
    const deadline = setTimeout(() => process.exit(1), 4500)
    try {
      await job.settled
      if (accepting) {
        job.responded = true
        await failure(job.request.id, "CALL_FAILED", "RPC call failed")
      }
      await success(request.id, { cancelled: accepting })
    } finally {
      clearTimeout(deadline)
    }
  })
  await job.acknowledgements
}
async function control(request: Envelope, eof = false) {
  if (request.op === "close") lifecycleClosing = true
  else if (typeof request.instance === "string") closingInstances.add(request.instance)
  const deadline = setTimeout(() => process.exit(1), 4500)
  const concurrent = [...modelJobs.values()].filter((job) => request.op === "close" || job.request.instance === request.instance)
  for (const job of concurrent) {
    if (!job.cancelled && !job.responded) {
      job.cancelled = true
      job.abort.abort()
      await failure(job.request.id, "CALL_CANCELLED", "Call cancelled")
    }
  }
  const cancelled =
    ordinary &&
    ["vcs.call", "application.call", "plugins.list", "rpc.call", "session.retry", "model.request", "model.execute", "model.prepare", "model.http"].includes(ordinary.request.op) &&
    (typeof ordinary.request.instance === "string" || ordinary.request.op === "session.retry") &&
    (request.op === "close" || ordinary.request.instance === request.instance)
      ? ordinary
      : undefined
  if (cancelled && !cancelled.cancelled && !cancelled.responded) {
    cancelled.cancelled = true
    cancelled.abort.abort()
    await failure(cancelled.request.id, "CALL_CANCELLED", "Call cancelled")
    // SDK closure must interrupt pending handlers; otherwise terminate within the cleanup bound.
  }
  try {
    if (request.op === "close") {
      await bounded(Promise.all([cleanup(), cancelled?.done, ...concurrent.map((job) => job.done)]))
      await rm(temporary, { recursive: true, force: true })
      if (!eof) await success(request.id, null)
      await writing
      process.exit(status)
    }
    await bounded(Promise.all(concurrent.map((job) => job.done)))
    const instance = request.instance as string
    const entry = instances.get(instance)!
    instances.delete(instance)
    try {
      await bounded(Promise.all([entry.active.close(), cancelled?.done]))
      clearTimeout(deadline)
      if (request.op === "instance.dispose") {
        if (entry.formatter === undefined) await reverse("instance.release", instance)
        await success(request.id, null)
        return
      }
      const replacement = entry.formatter === undefined ? await handle("instance.replace", instance) : `formatter-${++sequence}`
      try {
        const sdk = await construct(entry.mode, entry.directory, entry.plugins, replacement, entry.formatter, entry.storage, entry.pluginOptions)
        instances.set(replacement, { ...entry, active: sdk })
        await success(request.id, { instance: replacement })
      } catch {
        if (entry.formatter === undefined) await reverse("instance.release", replacement)
        throw new BridgeError("INSTANCE_FAILED")
      }
    } catch (error) {
      if (entry.formatter === undefined) await reverse("instance.release", instance).catch(() => {})
      if (error instanceof BridgeError && error.code === "TIMEOUT") {
        await failure(request.id, "INSTANCE_FAILED", "Instance cleanup failed")
        await respond({ bridge: "m1c", kind: "terminal" })
        process.exit(1)
      }
      throw error
    }
  } catch {
    await failure(request.id, request.op === "close" ? "CLOSE_FAILED" : "INSTANCE_FAILED", "Instance operation failed")
    if (request.op === "close") process.exit(1)
  } finally {
    clearTimeout(deadline)
    if (typeof request.instance === "string") closingInstances.delete(request.instance)
  }
}

const queue: { bytes: number; barrier: boolean; run: () => Promise<void> }[] = []
let queuedBytes = 0
let draining = false
let admissionClosed = false
let streamAcknowledged = false
function enqueue(bytes: number, run: () => Promise<void>, barrier = false) {
  if (queue.length >= 32 || queuedBytes + bytes > 8 * 1024 * 1024) {
    admissionClosed = true
    setTimeout(() => process.exit(1), 4500)
    void failure(null, "LIMIT_EXCEEDED", "Pending request limit exceeded").then(() => process.exit(1))
    return
  }
  queue.push({ bytes, run, barrier })
  queuedBytes += bytes
  void drain()
}
async function drain() {
  if (draining) return
  draining = true
  try {
    while (queue.length) {
      const entry = queue[0]
      if (!entry.barrier || !ordinary || !["vcs.call", "application.call", "plugins.list", "rpc.call", "session.retry", "model.request", "model.execute", "model.prepare", "model.http"].includes(ordinary.request.op) ||
        (ordinary.request.instance === undefined && ordinary.request.op !== "session.retry"))
        await ordinary?.done
      if (!entry.barrier) await Promise.all([...modelJobs.values()].map((job) => job.done))
      queue.shift()
      queuedBytes -= entry.bytes
      await entry.run()
    }
  } finally {
    draining = false
  }
}
async function execute(request: Envelope, explicit: boolean) {
  const model = ["model.create", "model.release", "stream.start", "stream.cancel"].includes(request.op)
  if (
    !["snapshot.project", "snapshot.restore", "snapshot.capture", "snapshot.diff", "open", "instance.open", "instance.reload", "instance.dispose", "application.call", "plugins.list", "agents.list", "skills.list", "vcs.call", "integration.call", "claude.call", "rpc.call", "session.retry", "model.request", "model.execute", "model.prepare", "model.http", "form.scalar", "shell.network.open", "shell.network.close", "close"].includes(
      request.op,
    ) &&
    !model
  ) {
    await failure(request.id, "UNKNOWN_OP", "Unknown operation")
    return
  }
  if (
    (request.op === "snapshot.diff" && (typeof request.directory !== "string" || !isAbsolute(request.directory) ||
      typeof request.database !== "string" || !isAbsolute(request.database) ||
      typeof request.from !== "string" || !/^[0-9a-f]{40,64}$/.test(request.from) ||
      typeof request.to !== "string" || !/^[0-9a-f]{40,64}$/.test(request.to) ||
      Object.keys(request).some((key) => !["id", "op", "directory", "database", "from", "to"].includes(key)))) ||
    (request.op === "snapshot.capture" && (typeof request.directory !== "string" || !isAbsolute(request.directory) ||
      typeof request.database !== "string" || !isAbsolute(request.database) ||
      Object.keys(request).some((key) => !["id", "op", "directory", "database"].includes(key)))) ||
    (request.op === "shell.network.open" && (!validNetworkPolicy(request.policy) ||
      Object.keys(request).some((key) => !["id", "op", "policy"].includes(key)))) ||
    (request.op === "shell.network.close" && (typeof request.lease !== "string" || !request.lease.length ||
      Object.keys(request).some((key) => !["id", "op", "lease"].includes(key)))) ||
    (model && Object.hasOwn(request, "instance")) ||
    (Object.hasOwn(request, "instance") && (typeof request.instance !== "string" || !request.instance.length)) ||
    (request.op === "model.request" && !validModelRequest(request.event)) ||
    (["model.execute", "model.prepare"].includes(request.op) && !validPreparedModel(request.input)) ||
    (request.op === "model.http" && !validPreparedHttp(request.input)) ||
    (request.op === "session.retry" && (!validRetry(request.event) ||
      (request.timeoutMs !== undefined && (!Number.isInteger(request.timeoutMs) ||
        Number(request.timeoutMs) < 1 || Number(request.timeoutMs) > 45000)))) ||
    (request.op === "rpc.call" &&
      (typeof request.rpcID !== "string" ||
        !request.rpcID.length ||
        typeof request.method !== "string" ||
        !request.method.length ||
        !Object.hasOwn(request, "input") ||
        (request.timeoutMs !== undefined &&
          (!Number.isInteger(request.timeoutMs) ||
            Number(request.timeoutMs) < 1 ||
            Number(request.timeoutMs) > 45000)))) ||
    (["instance.reload", "instance.dispose"].includes(request.op) && request.instance === undefined)
  ) {
    await failure(request.id, "INVALID_REQUEST", "Invalid fields")
    return
  }
  if ((request.op === "open" || request.op === "instance.open") && !validOpen(request)) {
    await failure(request.id, "INVALID_REQUEST", "Invalid open fields")
    return
  }
  if (request.instance !== undefined && !instances.has(request.instance as string)) {
    await failure(request.id, "INVALID_HANDLE", "Unknown instance")
    return
  }
  if (lifecycleClosing || (typeof request.instance === "string" && closingInstances.has(request.instance))) {
    await failure(request.id, "RESOURCE_BUSY", "Bridge is busy")
    return
  }
  if (["instance.reload", "instance.dispose"].includes(request.op)) {
    await control(request)
    return
  }
  if (request.op === "close") {
    await control(request)
    return
  }
  if (model) {
    // generation validates the operation's public fields before its state check.
    await streams.request(request, !!active, activeDirectory)
    if (request.op === "stream.start") streamAcknowledged = true
    return
  }
  if ((["application.call", "plugins.list", "agents.list", "skills.list", "vcs.call", "integration.call", "claude.call", "rpc.call", "session.retry", "model.request", "model.execute", "model.prepare", "model.http"].includes(request.op)) && request.instance === undefined && !active) {
    await failure(request.id, "INVALID_STATE", "SDK is not open")
    return
  }
  if (request.op === "open" && active) {
    await failure(request.id, "INVALID_STATE", "SDK already open")
    return
  }
  const concurrent = request.nativeConcurrent === true &&
    ["skills.list", "agents.list", "plugins.list", "model.request", "session.retry", "model.execute", "model.prepare", "model.http"].includes(request.op) &&
    typeof request.instance === "string" && instances.get(request.instance)?.storage === true
  if (request.nativeConcurrent !== undefined && !concurrent) {
    await failure(request.id, "INVALID_REQUEST", "Invalid fields")
    return
  }
  if (explicit && (ordinary || draining || queue.length || (!concurrent && modelJobs.size) || (concurrent && (modelJobs.size >= 8 || modelJobs.has(request.id))))) {
    await failure(request.id, "RESOURCE_BUSY", "Bridge is busy")
    return
  }
  const job: Job = {
    request,
    cancelled: false,
    responded: false,
    abort: new AbortController(),
    settled: Promise.resolve(),
    acknowledgements: Promise.resolve(),
    done: Promise.resolve(),
  }
  if (concurrent) modelJobs.set(request.id, job)
  else ordinary = job
  job.settled = dispatch(request, job)
  job.done = (async () => {
    try {
      await job.settled
      while (true) {
        const acknowledgements = job.acknowledgements
        await acknowledgements
        if (acknowledgements === job.acknowledgements) break
      }
    } finally {
      if (concurrent) modelJobs.delete(request.id)
      else if (ordinary === job) ordinary = undefined
    }
  })()
  await job.done
}
async function receive(line: string) {
  if (!line.trim()) return
  const bytes = Buffer.byteLength(line)
  let value: unknown
  try {
    value = JSON.parse(line)
  } catch {
    if (!admissionClosed) enqueue(bytes, () => failure(null, "INVALID_REQUEST", "Expected JSON object"))
    return
  }
  if (value && typeof value === "object" && "bridge" in value) {
    const record = value as Record<string, unknown>
    if (record.bridge === "m1c" && record.kind === "reply" && typeof record.callID === "string") {
      const waiter = pending.get(record.callID)
      if (!waiter) return
      pending.delete(record.callID)
      clearTimeout(waiter.timer)
      if (record.ok === true) waiter.resolve(record.result)
      else waiter.reject(new BridgeError((record.error as { code?: string })?.code ?? "INVALID_REQUEST"))
      return
    }
    if (admissionClosed) return
    if (record.bridge === "m1c" && record.kind === "eof") {
      admissionClosed = true
      enqueue(0, () => control({ id: "", op: "close" }, true), true)
      return
    }
    enqueue(record.bridge === "invalid" && typeof record.bytes === "number" ? record.bytes : bytes, () =>
      failure(null, "INVALID_REQUEST", "Private envelope rejected"),
    )
    return
  }
  if (admissionClosed) return
  if (
    !value ||
    typeof value !== "object" ||
    Array.isArray(value) ||
    !("id" in value) ||
    !(typeof value.id === "string" || Number.isSafeInteger(value.id)) ||
    !("op" in value) ||
    typeof value.op !== "string" ||
    !value.op.length
  ) {
    enqueue(bytes, () => failure(null, "INVALID_REQUEST", "Expected id and operation"))
    return
  }
  const request = value as Envelope
  if (modelSockets && ["model.ws.exchange", "model.ws.cancel"].includes(request.op)) {
    void modelSockets.request(request)
    return
  }
  if (["session.retry.cancel", "tool.echo.cancel"].includes(request.op)) {
    const work = cancelOwned(request)
    controls.add(work)
    void work.finally(() => controls.delete(work))
    return
  }
  const controlOp = ["instance.reload", "instance.dispose"].includes(request.op)
  const explicit =
    request.op === "instance.open" || request.op === "session.retry" || request.op === "model.request" || request.op === "model.execute" || request.op === "model.prepare" || request.op === "model.http" ||
    (["rpc.call", "application.call", "plugins.list", "agents.list", "skills.list", "vcs.call", "integration.call"].includes(request.op) && Object.hasOwn(request, "instance"))
  if (controlOp) {
    const work = execute(request, false)
    controls.add(work)
    void work.finally(() => controls.delete(work))
    return
  }
  if (explicit) {
    void execute(request, true)
    return
  }
  if (request.op === "stream.cancel" && !queue.length && !draining && streamAcknowledged) {
    void execute(request, false)
    return
  }
  if (request.op === "close") admissionClosed = true
  enqueue(bytes, () => execute(request, false), request.op === "close")
}
try {
  for await (const line of lines()) await receive(line)
  if (!admissionClosed) {
    admissionClosed = true
    enqueue(0, () => control({ id: "", op: "close" }, true), true)
  }
  while (draining || ordinary || modelJobs.size) await Bun.sleep(10)
} catch {
  await failure(null, "FRAME_TOO_LARGE", "Frame exceeds limit")
  status = 1
} finally {
  await networks?.shutdown()
  await rm(temporary, { recursive: true, force: true })
}
await writing
process.exit(status)

function validModelRequest(value: unknown): value is SessionModelRequest {
  if (value === null || typeof value !== "object") return false
  const event = value as Record<string, unknown>
  if (typeof event.sessionID !== "string" || !event.sessionID.length || event.agent !== "m2a" || event.kind !== "primary") return false
  if (event.model === null || typeof event.model !== "object") return false
  const model = event.model as Record<string, unknown>
  if (typeof model.id !== "string" || !model.id.length || model.providerID !== "native") return false
  if (event.baseURL !== undefined && typeof event.baseURL !== "string") return false
  return event.headers !== null && typeof event.headers === "object" && !Array.isArray(event.headers) && Object.values(event.headers).every((value) => typeof value === "string")
}

function validPreparedModel(value: unknown): value is PreparedModelInput {
  if (value === null || typeof value !== "object") return false
  const input = value as Record<string, unknown>
  if (input.nativeSession === null || typeof input.nativeSession !== "object" || Array.isArray(input.nativeSession)) return false
  if (!["openai-responses", "xai-responses", "openai-chat"].includes(String(input.route)) || !["primary", "compaction"].includes(String(input.kind)) || typeof input.baseURL !== "string") return false
  if (input.headers === null || typeof input.headers !== "object" || Array.isArray(input.headers) || !Object.values(input.headers).every((value) => typeof value === "string")) return false
  if (input.event === null || typeof input.event !== "object") return false
  const event = input.event as Record<string, unknown>
  return typeof event.sessionID === "string" && !!event.sessionID.length && typeof event.agent === "string" && !!event.agent.length && event.model !== null && typeof event.model === "object" && typeof (event.model as Record<string, unknown>).id === "string" && typeof (event.model as Record<string, unknown>).providerID === "string" && Array.isArray(event.system) && Array.isArray(event.messages) && event.tools !== null && typeof event.tools === "object" && event.options !== null && typeof event.options === "object"
}

function validPreparedHttp(value: unknown): value is PreparedHttpInput {
  if (value === null || typeof value !== "object") return false
  const input = value as Record<string, unknown>
  return input.nativeSession !== null && typeof input.nativeSession === "object" && !Array.isArray(input.nativeSession) && typeof input.url === "string" && typeof input.body === "string" && input.headers !== null && typeof input.headers === "object" && !Array.isArray(input.headers) && Object.values(input.headers).every((value) => typeof value === "string") && input.scope !== null && typeof input.scope === "object" && typeof (input.scope as Record<string, unknown>).sessionID === "string" && typeof (input.scope as Record<string, unknown>).agent === "string" && (input.scope as Record<string, unknown>).kind === "compaction"
}

function validNetworkPolicy(value: unknown) {
  if (!value || typeof value !== "object" || Array.isArray(value)) return false
  const policy = value as Record<string, unknown>
  if (Object.keys(policy).length !== 1 || !Array.isArray(policy.allow) || policy.allow.length !== 1) return false
  const rule = policy.allow[0]
  if (!rule || typeof rule !== "object" || Array.isArray(rule)) return false
  const entry = rule as Record<string, unknown>
  if (Object.keys(entry).length !== 3 || typeof entry.host !== "string" || !isIPv4(entry.host) ||
    entry.private !== true || !Array.isArray(entry.ports) || entry.ports.length !== 1 ||
    !Number.isInteger(entry.ports[0]) || entry.ports[0] < 1 || entry.ports[0] > 65535) return false
  const octets = entry.host.split(".").map(Number)
  return octets[0] === 10 || (octets[0] === 172 && octets[1] >= 16 && octets[1] <= 31) ||
    (octets[0] === 192 && octets[1] === 168)
}

function validVcsInput(value: unknown, operation: unknown): value is VcsInput {
  if (value === null || typeof value !== "object" || Array.isArray(value)) return false
  const input = value as Record<string, unknown>
  if (!["directory", "worktree", "canonical", "store"].every((key) => {
    const path = input[key]
    return typeof path === "string" && isAbsolute(path)
  })) return false
  if (operation === "info") return true
  return ["working", "branch", "committed"].includes(String(input.mode)) &&
    typeof input.context === "number" && Number.isInteger(input.context) && input.context >= 0 &&
    typeof input.maxOutputBytes === "number" && Number.isInteger(input.maxOutputBytes) && input.maxOutputBytes > 0 &&
    (input.base === undefined || typeof input.base === "string") &&
    (input.untracked === undefined || input.untracked === "files" || input.untracked === "folders")
}
