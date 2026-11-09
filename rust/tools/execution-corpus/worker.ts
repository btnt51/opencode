import { mkdir, realpath } from "node:fs/promises"
import { join } from "node:path"
import { fileURLToPath } from "node:url"
import { json, request } from "./evidence"
import { within } from "./process"
import type { Json, Operation, Outcome } from "./evidence"
console.log = console.error
const directory = process.env.OPENCODE_TEST_HOME!
const caseID = process.env.M0G_CASE!
await mkdir(join(directory, "project"), { recursive: true })
const anchor = Bun.spawnSync(["git", "init", "--quiet", directory], {
  env: { PATH: "/usr/bin:/bin", GIT_CONFIG_NOSYSTEM: "1", GIT_CONFIG_GLOBAL: "/dev/null" },
})
if (anchor.exitCode) throw new Error("BOOTSTRAP_FAILED")
const emit = (value: unknown) => process.stdout.write(JSON.stringify(value) + "\n")
const operations: Operation[] = []
const record = (
  kind: Operation["kind"],
  input: unknown,
  response: unknown,
  raw: Operation["raw"] = { request: null, response: null },
) => {
  const value: Operation = {
    id: `${caseID}.op${operations.length}`,
    case_id: caseID,
    ordinal: operations.length,
    lane: "sdk-http",
    kind,
    request: json(input),
    response: json(response),
    raw,
    error: null,
  }
  operations.push(value)
  emit({ type: "operation", value })
  return value.id
}
const outcome = (suffix: string, pass: boolean) =>
  emit({
    type: "outcome",
    value: {
      id: `${caseID}.${suffix}`,
      status: pass ? "pass" : "fail",
      operation_ids: operations.map((value) => value.id),
      reason: pass ? null : "ASSERTION_FAILED",
    } satisfies Outcome,
  })
const loaded = new Map<string, { path: string; realpath: string; sha256: string }>()
const kinds: { sessionID: string; kind: string; url: string; body: Json; used: boolean }[] = []
let correlated = Promise.withResolvers<void>()
const recovered = Promise.withResolvers<void>()
const arrivals = Promise.withResolvers<void>()
const release = Promise.withResolvers<void>()
let primary = 0
let killed = false
const provider = Bun.serve({
  hostname: "127.0.0.1",
  port: 0,
  async fetch(input) {
    const captured = await request(input)
    while (
      !kinds.some(
        (value) =>
          !value.used && value.url === input.url && JSON.stringify(value.body) === JSON.stringify(captured.value.body),
      )
    )
      await correlated.promise
    const observed = kinds.find(
      (value) =>
        !value.used && value.url === input.url && JSON.stringify(value.body) === JSON.stringify(captured.value.body),
    )!
    observed.used = true
    const kind = observed.kind
    const index = kind === "primary" ? ++primary : 0
    if (index === 2) recovered.resolve()
    const received = record(
      "provider",
      { phase: "received", sessionID: observed?.sessionID, kind, ...captured.value },
      { headers_sent: false },
      { request: captured.raw, response: null },
    )
    if (index === 1) {
      arrivals.resolve()
      await release.promise
    }
    if (killed && index === 1) {
      record(
        "lifecycle",
        { operation: "abandon-killed-owner-request", received_operation_id: received },
        { headers_sent: false, body_sent: false },
      )
      return new Response(null, { status: 499 })
    }
    const failed = caseID === "G02" && index === 1
    const message = {
      type: "message",
      id: `out_${operations.length}`,
      role: "assistant",
      content: [{ type: "output_text", text: "fixture answer" }],
    }
    const frames = [
      { type: "response.output_item.added", output_index: 0, item: { ...message, content: [] } },
      {
        type: "response.output_text.delta",
        output_index: 0,
        content_index: 0,
        item_id: message.id,
        delta: "fixture answer",
      },
      { type: "response.output_item.done", output_index: 0, item: message },
      {
        type: "response.completed",
        response: {
          id: `resp_${operations.length}`,
          status: "completed",
          output: [message],
          usage: { input_tokens: 20, output_tokens: 4, total_tokens: 24 },
        },
      },
    ]
    const text = failed
      ? JSON.stringify({ error: { message: "fixture retry", type: "server_error", code: "server_error" } })
      : frames.map((frame) => `data: ${JSON.stringify(frame)}\n\n`).join("")
    const response = new Response(text, {
      status: failed ? 503 : 200,
      headers: {
        "content-type": failed ? "application/json" : "text/event-stream",
        ...(failed ? { "x-should-retry": "true" } : {}),
      },
    })
    record(
      "provider",
      { phase: "response", received_operation_id: received, sessionID: observed?.sessionID, kind, ...captured.value },
      {
        status: response.status,
        headers: Object.fromEntries(response.headers),
        body: failed ? JSON.parse(text) : text,
        frames: failed ? [] : frames,
        owner_killed_before_response: killed && index === 1,
      },
      { request: captured.raw, response: text },
    )
    return response
  },
})
const options = {
  database: { path: join(directory, "session.sqlite") },
  models: { fetch: false },
  fs: { filewatcher: false, fff: false },
  events: { persist: true },
  config: {
    directory: join(directory, "configuration"),
    project: true,
    content: JSON.stringify({
      model: "fixture/fixture-model",
      compaction: { auto: false },
      providers: {
        fixture: {
          package: "@opencode/ai/providers/openai",
          settings: {
            apiKey: "fixture",
            baseURL: provider.url.origin + "/v1",
            transport: "http",
            compaction: { type: "native" },
          },
          models: {
            "fixture-model": {
              capabilities: { tools: true, input: ["text"], output: ["text"] },
              limit: { context: 200000, output: 32000 },
            },
          },
        },
      },
    }),
  },
}
type Reply = { response?: Json; error?: string }
type Owner = ReturnType<typeof spawn>
let sequence = 0
const owners: Owner[] = []
function spawn() {
  const pending = new Map<number, ReturnType<typeof Promise.withResolvers<Reply>>>()
  const ready = Promise.withResolvers<void>()
  const child = Bun.spawn([process.execPath, "--no-env-file", fileURLToPath(new URL("owner.ts", import.meta.url))], {
    cwd: directory,
    stdin: "pipe",
    stdout: "pipe",
    stderr: "pipe",
    env: { ...process.env, M0G_OPTIONS: JSON.stringify(options) },
  })
  emit({ type: "identity", value: { role: caseID + "-sdk-owner", pid: child.pid, stopped: false } })
  const stderr = new Response(child.stderr).text()
  const reader = (async () => {
    let buffered = ""
    for await (const chunk of child.stdout) {
      buffered += new TextDecoder().decode(chunk)
      while (buffered.includes("\n")) {
        const end = buffered.indexOf("\n")
        const frame = JSON.parse(buffered.slice(0, end))
        buffered = buffered.slice(end + 1)
        if (frame.loaded) for (const value of frame.loaded) loaded.set(value.path, value)
        if (frame.type === "bootstrap-error") ready.reject(new Error(`${frame.code}: ${frame.message}`))
        if (frame.type === "ready") {
          record(
            "lifecycle",
            { operation: "owner-open", options },
            { pid: child.pid, actual_pid: frame.pid, bun: frame.bun },
          )
          ready.resolve()
        }
        if (frame.type === "hook") {
          record("hook", frame.request, frame.response)
          if (frame.request.hook === "http.request") {
            kinds.push({
              sessionID: frame.request.sessionID,
              kind: frame.request.kind,
              url: frame.response.request.url,
              body: frame.response.request.body,
              used: false,
            })
            correlated.resolve()
            correlated = Promise.withResolvers<void>()
          }
        }
        if (frame.type === "reply") {
          pending.get(frame.id)?.resolve(frame)
          pending.delete(frame.id)
        }
      }
    }
  })()
  const done = child.exited.then(async (code) => {
    await reader
    await stderr
    ready.reject(new Error("SDK owner stopped before ready"))
    for (const reply of pending.values()) reply.reject(new Error("SDK owner stopped"))
    pending.clear()
    return code
  })
  // Observe early failures even when no command is currently waiting.
  void done.catch(() => {})
  const call = async (method: string, input: Json = null) => {
    await ready.promise
    const id = sequence++
    const reply = Promise.withResolvers<Reply>()
    pending.set(id, reply)
    await child.stdin.write(JSON.stringify({ id, method, input }) + "\n")
    await child.stdin.flush()
    const deadline = setTimeout(() => reply.reject(new Error("operation deadline exceeded")), 75000)
    const value = await reply.promise.finally(() => clearTimeout(deadline))
    record("sdk", { method: `session.${method}`, input }, value.response ?? { error: value.error })
    if (value.error) throw new Error("SDK operation failed")
    return value.response ?? null
  }
  return { child, ready: ready.promise, call, done, closed: false, expectedKill: false }
}
const start = async () => {
  const owner = spawn()
  owners.push(owner)
  await within(owner.ready, 75000)
  return owner
}
const close = async (owner: Owner) => {
  await owner.call("close")
  owner.child.stdin.end()
  const code = await within(owner.done, 75000)
  record(
    "lifecycle",
    { operation: "owner-close", pid: owner.child.pid },
    { exit_code: code, signal_code: owner.child.signalCode },
  )
  if (code !== 0) throw new Error("SDK owner close failed")
  owner.closed = true
}
type Event = {
  type: string
  data?: {
    inboxID?: string
    assistantMessageID?: string
    attempt?: number
    error?: { status?: number }
    metadata?: { notice?: string }
  }
  durable?: { seq: number }
}
type Message = { id: string; type: string; metadata?: { notice?: string } }
const read = async (owner: Owner, sessionID: string) => {
  const events = (await owner.call("log", { sessionID })) as unknown as Event[]
  events.forEach((event) => record("event", { method: "session.log", sessionID, follow: false }, event))
  const messages = (await owner.call("context", { sessionID })) as unknown as Message[]
  const inbox = (await owner.call("inbox", { sessionID })) as unknown as Json[]
  return { events, messages, inbox }
}
const count = (events: Event[], type: string) => events.filter((event) => event.type === `session.${type}`)
const notice = (value: Awaited<ReturnType<typeof read>>) =>
  value.messages.filter((message) => message.metadata?.notice === "restart").length
let failed = false
const cleanup = { scopes_closed: false, resources_closed: false }
try {
  let owner = await start()
  const executable = await realpath(process.execPath)
  emit({
    type: "ready",
    options,
    pid: process.pid,
    bun: {
      path: executable,
      version: Bun.version,
      sha256: new Bun.CryptoHasher("sha256").update(await Bun.file(executable).arrayBuffer()).digest("hex"),
    },
  })
  if (caseID !== "bootstrap") {
    const sessionID = `ses_m0g${crypto.randomUUID().replaceAll("-", "")}`
    const inputID = `msg_m0g${crypto.randomUUID().replaceAll("-", "")}`
    await owner.call("create", {
      id: sessionID,
      location: { directory: join(directory, "project") },
      model: { providerID: "fixture", id: "fixture-model" },
    })
    await owner.call("prompt", { sessionID, id: inputID, text: "M0G original fixture prompt" })
    await arrivals.promise
    if (caseID === "G03") {
      owner.expectedKill = true
      owner.child.kill("SIGKILL")
      const code = await within(owner.done, 75000)
      killed = true
      record(
        "lifecycle",
        { operation: "SIGKILL", pid: owner.child.pid, primary_received: true, headers_sent: false },
        { exit_code: code, signal_code: owner.child.signalCode },
      )
      outcome("kill", owner.child.signalCode === "SIGKILL" || code === 137)
      owner.closed = true
      release.resolve()
      owner = await start()
      await recovered.promise
    } else release.resolve()
    await owner.call("wait", { sessionID })
    const first = await read(owner, sessionID)
    const identity =
      count(first.events, "inbox.enqueued").filter((event) => event.data?.inboxID === inputID).length === 1 &&
      count(first.events, "inbox.delivered").filter((event) => event.data?.inboxID === inputID).length === 1 &&
      first.messages.filter((message) => message.id === inputID && message.type === "user").length === 1 &&
      first.inbox.length === 0
    const success =
      count(first.events, "execution.succeeded").length === 1 &&
      JSON.stringify(first.messages).includes("fixture answer")
    if (caseID === "G01") {
      outcome("admission", identity)
      outcome("completion", success && primary === 1)
    }
    if (caseID === "G02") {
      const starts = count(first.events, "step.started")
      const retry = count(first.events, "retry.scheduled")
      const ends = count(first.events, "step.ended")
      const terminal = count(first.events, "execution.succeeded")
      const responses = operations.filter(
        (operation) =>
          operation.kind === "provider" &&
          (operation.request as { phase?: string; kind?: string }).phase === "response" &&
          (operation.request as { kind?: string }).kind === "primary",
      )
      outcome(
        "requests",
        primary === 2 &&
          responses.length === 2 &&
          (responses[0].response as { status?: number }).status === 503 &&
          (responses[0].response as { headers?: Record<string, string> }).headers?.["x-should-retry"] === "true" &&
          (responses[1].response as { status?: number }).status === 200 &&
          success,
      )
      outcome(
        "step",
        starts.length === 2 &&
          starts[0].data?.assistantMessageID !== inputID &&
          !!starts[0].data?.assistantMessageID &&
          starts[0].data?.assistantMessageID === starts[1].data?.assistantMessageID &&
          ends.length === 1 &&
          retry.length === 1 &&
          retry[0].data?.attempt === 2 &&
          retry[0].data?.error?.status === 503,
      )
      const order = [starts[0], retry[0], starts[1], ends[0], terminal[0]].map((event) => event?.durable?.seq)
      outcome(
        "ordering",
        order.every((value, index) => value !== undefined && (index === 0 || value > order[index - 1]!)),
      )
    }
    if (caseID === "G03") {
      outcome("recovery", success && notice(first) === 1 && primary === 2)
      outcome("identity", identity)
    }
    if (caseID !== "G02") {
      const requestsBefore = primary
      await close(owner)
      owner = await start()
      await owner.call("wait", { sessionID })
      const reopened = await read(owner, sessionID)
      outcome(
        caseID === "G01" ? "reopen" : "terminal",
        primary === requestsBefore &&
          JSON.stringify(reopened) === JSON.stringify(first) &&
          count(reopened.events, "execution.succeeded").length === 1 &&
          notice(reopened) === (caseID === "G03" ? 1 : 0),
      )
    }
  }
  await close(owner)
  cleanup.scopes_closed = true
} catch (error) {
  failed = true
  const detail = error instanceof Error ? error.message : ""
  const code = detail.match(/BASELINE_(?:IMPORT_ESCAPE|DIRTY|IDENTITY)|BOOTSTRAP_FAILED/)?.[0] ?? "OPERATION_ERROR"
  const stage = detail.match(/stage=[a-z-]+/)?.[0]
  const source = detail.match(/source=[a-zA-Z0-9._/@+?\-]+/)?.[0]
  const reason = detail.match(/reason=[a-z-]+/)?.[0]
  const name = detail.match(/error_name=[a-zA-Z]+/)?.[0]
  emit({
    type: "error",
    code,
    message: ["case public operation failed", stage, name, source, reason].filter(Boolean).join(" "),
  })
} finally {
  release.resolve()
  await Promise.all(
    owners.map(async (owner) => {
      if (!owner.closed) {
        owner.child.kill("SIGKILL")
        failed = true
      }
      const code = await within(owner.done, 5000).catch(() => null)
      if (code === null) {
        failed = true
        cleanup.scopes_closed = false
      }
      emit({ type: "identity", value: { role: caseID + "-sdk-owner", pid: owner.child.pid, stopped: code !== null } })
      record(
        "lifecycle",
        { operation: "owner-reaped", pid: owner.child.pid, expected_sigkill: owner.expectedKill },
        { exit_code: code, signal_code: owner.child.signalCode, graceful: owner.closed && !owner.expectedKill },
      )
    }),
  )
  cleanup.resources_closed = await within(Promise.resolve(provider.stop(true)), 1000).then(
    () => true,
    () => false,
  )
  if (!cleanup.resources_closed) failed = true
  emit({ type: "loaded", value: [...loaded.values()] })
  emit({ type: "cleanup", value: cleanup })
}
process.exitCode = failed ? 1 : 0
