import { realpath } from "node:fs/promises"
import { createRequire } from "node:module"
import { mkdir } from "node:fs/promises"
import { join } from "node:path"
import { installProvenance } from "./provenance"
import { headers, json, parse, request } from "./evidence"
import type { Json, Operation, Outcome } from "./evidence"
import type { Lane } from "./catalog"
import { scenarios } from "./scenarios"
import { library } from "./library"
import { permissionControl, permissionRecovery } from "./permission"

console.log = console.error
const root = process.env.M0F_BASELINE_ROOT!
const directory = process.env.OPENCODE_TEST_HOME!
const caseID = process.env.M0F_CASE!
const project = join(directory, "project")
await Promise.all([directory, project, join(directory, "configuration"), process.env.XDG_CONFIG_HOME!, process.env.XDG_DATA_HOME!, process.env.XDG_CACHE_HOME!, process.env.XDG_STATE_HOME!].map((path) => mkdir(path, { recursive: true })))
const anchor = Bun.spawnSync(["git", "init", "--quiet", directory], { cwd: directory, env: { PATH: "/usr/bin:/bin", HOME: directory, GIT_CONFIG_NOSYSTEM: "1", GIT_CONFIG_GLOBAL: "/dev/null" } })
if (anchor.exitCode !== 0) throw new Error("BOOTSTRAP_FAILED")
await Bun.write(join(project, "AGENTS.md"), "M0F origin discovered instruction")
const provenance = installProvenance(root)
const require = createRequire(join(root, "packages/server/package.json"))
const { Effect, Scope, Exit } = await import(require.resolve("effect"))
const { OpenCode } = await import(provenance.verify(join(root, "packages/sdk/src/index.ts")))
const { ServerFetch } = await import(provenance.verify(join(root, "packages/server/src/fetch.ts")))
const write = (value: unknown) => new Promise<void>((resolve, reject) => process.stdout.write(JSON.stringify(value) + "\n", (error) => error ? reject(error) : resolve()))
const operations: Operation[] = []
const pending = new Set<Promise<void>>()
const emit = (value: unknown) => {
  const promise = write(value)
  pending.add(promise)
  void promise.finally(() => pending.delete(promise))
}
const record = (kind: Operation["kind"], lane: Lane, input: unknown, response: unknown, raw: Operation["raw"] = { request: null, response: null }, error: Operation["error"] = null) => {
  const operation: Operation = { id: `${caseID}.op${operations.length}`, case_id: caseID, lane, ordinal: operations.length, kind, request: json(input), response: json(response), raw, error }
  operations.push(operation)
  emit({ type: "operation", value: operation })
  return operation.id
}
const outcome = (suffix: string, pass: boolean, ids: string[], reason = "ASSERTION_FAILED") => emit({ type: "outcome", value: { id: `${caseID}.${suffix}`, status: pass ? "pass" : "fail", operation_ids: ids, reason: pass ? null : reason } satisfies Outcome })
const ids = (start: number) => operations.slice(start).map((item) => item.id)
const usage = { input_tokens: 20, output_tokens: 4, total_tokens: 24 }
const checkpoint = { type: "compaction", id: "cmp_fixture", encrypted_content: "opaque-fixture" }
let failCompaction = false
let summary = false
let wireSequence = 0
let requestGate: { arrive: () => void; released: Promise<void> } | undefined
const gate = () => {
  const arrived = Promise.withResolvers<void>()
  const released = Promise.withResolvers<void>()
  requestGate = { arrive: () => arrived.resolve(), released: released.promise }
  return { arrived: arrived.promise, release: () => { released.resolve(); requestGate = undefined } }
}
const provider = Bun.serve({ hostname: "127.0.0.1", port: 0, async fetch(input) {
  const captured = await request(input)
  const body = captured.value.body
  const compact = input.url.endsWith("/responses/compact") || JSON.stringify(body).includes('"compaction_trigger"')
  const held = requestGate
  if (held) { requestGate = undefined; held.arrive(); await held.released }
  const index = ++wireSequence
  const message = { type: "message", id: `out_${index}`, role: "assistant", content: [{ type: "output_text", text: "fixture answer" }] }
  const frames = compact ? [{ type: "response.completed", response: { id: `resp_cmp_${index}`, status: "completed", output: [checkpoint], usage } }] : [
    { type: "response.output_item.added", output_index: 0, item: { ...message, content: [] } },
    { type: "response.output_text.delta", output_index: 0, content_index: 0, item_id: message.id, delta: "fixture answer" },
    { type: "response.output_item.done", output_index: 0, item: message },
    { type: "response.completed", response: { id: `resp_${index}`, status: "completed", output: [message], usage } },
  ]
  const failed = compact && failCompaction
  const text = failed ? JSON.stringify({ error: { message: "fixture invalid request", type: "invalid_request_error", code: "invalid_request_error" } }) : input.url.endsWith("/responses/compact") ? JSON.stringify({ object: "response.compaction", output: [checkpoint], usage }) : frames.map((frame) => `data: ${JSON.stringify(frame)}\n\n`).join("")
  const response = new Response(text, { status: failed ? 400 : 200, headers: { "content-type": failed || input.url.endsWith("/responses/compact") ? "application/json" : "text/event-stream", ...(failed ? { "x-should-retry": "false" } : {}) } })
  const operationID = record("provider", "native-provider", captured.value, { status: response.status, headers: Object.fromEntries(response.headers), body: parse(text, response.headers.get("content-type")) }, { request: captured.raw, response: text })
  if (!failed && !input.url.endsWith("/responses/compact")) frames.forEach((frame) => record("event", "native-provider", { provider_operation_id: operationID }, frame, { request: null, response: JSON.stringify(frame) }))
  return response
} })
const options = {
  database: { path: join(directory, "session.sqlite") }, models: { fetch: false }, fs: { filewatcher: false, fff: false }, events: { persist: true },
  config: { directory: join(directory, "configuration"), project: true, content: JSON.stringify({ model: "fixture/fixture-model", compaction: { auto: false }, providers: { fixture: { package: "@opencode/ai/providers/openai", settings: { apiKey: "fixture", baseURL: provider.url.origin + "/v1", transport: "http", compaction: { type: "native" } }, models: { "fixture-model": { capabilities: { tools: true, input: ["text"], output: ["text"] }, limit: { context: 200000, output: 32000 } } } } } }) },
}
let sdk: Awaited<ReturnType<typeof OpenCode.create>> | undefined
let scope: Awaited<ReturnType<typeof Effect.runPromise>> | undefined
let http: ((input: Request) => Promise<Response>) | undefined
const sessions = new Set<string>()
const snapshots: { hook: string; fields: Json; id: string }[] = []
const close = async () => {
  if (scope) { await Effect.runPromise(Scope.close(scope, Exit.void)); scope = undefined; http = undefined }
  if (sdk) { await sdk.close(); sdk = undefined }
  record("lifecycle", "sdk-http", { operation: "close" }, { scopes_closed: true })
}
const open = async (mode: "sdk" | "http" = "sdk") => {
  provenance.entries().forEach((value) => provenance.verify(value.path))
  if (sdk || scope) await close()
  if (mode === "http") {
    scope = await Effect.runPromise(Scope.make())
    http = await Effect.runPromise(ServerFetch.make({ ...options, password: "m0f-owned-password" }).pipe(Scope.provide(scope)))
  }
  if (mode === "sdk") {
    sdk = await OpenCode.create({ ...options, plugins: [{ id: "instructions-corpus-passive", async setup(context: { session: { hook: (name: string, callback: (input: Record<string, unknown>) => Promise<void>) => Promise<unknown> } }) {
      await Promise.all(["context", "compaction", "model.request", "http.request"].map((hook) => context.session.hook(hook, async (input) => {
        const value = hook === "http.request" ? { ...input, request: (await request(input.request as Request)).value } : input
        const fields = json(value)
        const id = record("hook", hook === "compaction" ? "native-provider" : "sdk-http", { hook, sessionID: input.sessionID, agent: input.agent, model: input.model, ...(input.kind === undefined ? {} : { kind: input.kind }) }, fields)
        snapshots.push({ hook, fields, id })
        if (hook === "compaction" && summary) {
          input.result = { summary: "M0F labelled hook summary" }
          record("hook", "sdk-http", { hook: "compaction", sessionID: input.sessionID, agent: input.agent, model: input.model }, { label: "hook-summary compatibility override", result: input.result })
        }
      })))
    } }] })
  }
  record("lifecycle", "sdk-http", { operation: "open", mode, options, isolation: { home: directory, project, upward_boundary: directory, anchor: "owned git repository" } }, { opened: true })
}
const httpCall = async (method: string, path: string, body?: Json) => {
  if (!http) throw new Error("HTTP profile is not open")
  const input = new Request("http://localhost" + path, { method, headers: { authorization: `Basic ${btoa("opencode:m0f-owned-password")}`, "content-type": "application/json" }, body: body === undefined ? undefined : JSON.stringify(body) })
  const captured = await request(input)
  const response = await http(input)
  const text = await response.text()
  const result = { status: response.status, headers: headers(response.headers).headers, body: parse(text, response.headers.get("content-type")) }
  record("http", "sdk-http", captured.value, result, { request: captured.raw, response: text })
  return result
}
const call = async <T>(name: string, input: Json, operation: () => Promise<T>, awaitProvider = true) => {
  const held = awaitProvider && (name === "session.prompt" || (name === "session.compact" && !summary)) ? gate() : undefined
  try {
    const result = await operation()
    if (held) { await held.arrived; held.release() }
    record("sdk", "sdk-http", { method: name, input }, result)
    return json(result)
  } catch (error) {
    const value = error as { _tag?: string; message?: string; status?: number; body?: unknown }
    record("sdk", "sdk-http", { method: name, input }, { tag: value._tag ?? "Error", message: value.message ?? "operation failed", status: value.status ?? null, body: json(value.body) }, { request: null, response: null }, { code: "OPERATION_ERROR", message: "SDK operation failed" })
    throw new Error("SDK operation failed")
  } finally { held?.release() }
}
const session = () => { if (!sdk) throw new Error("SDK profile is not open"); return sdk.session }
const messages = () => { if (!sdk) throw new Error("SDK profile is not open"); return sdk.message }
const create = async (location = project) => {
  const input = { id: `ses_m0f${crypto.randomUUID().replaceAll("-", "")}`, location: { directory: location }, model: { providerID: "fixture", id: "fixture-model" } }
  const result = await call("session.create", input, () => session().create(input))
  const sessionID = (result as { id: string }).id
  sessions.add(sessionID)
  return sessionID
}
const put = (sessionID: string, value: Json, key = "test") => call("session.instructions.entry.put", { sessionID, key, value }, () => session().instructions.entry.put({ sessionID, key, value }))
const entries = async (sessionID: string) => await call("session.instructions.entry.list", { sessionID }, () => session().instructions.entry.list({ sessionID })) as { key: string; value: Json }[]
const prompt = async (sessionID: string, text: string) => {
  const input = { sessionID, id: `msg_m0f${crypto.randomUUID().replaceAll("-", "")}`, text }
  await call("session.prompt", input, () => session().prompt(input))
  await call("session.wait", { sessionID }, () => session().wait({ sessionID }))
  return input.id
}
const durableEvents = new Set<string>()
const log = async (sessionID: string) => {
  const result: Json[] = []
  for await (const event of session().log({ sessionID, follow: false })) {
    result.push(json(event))
    const id = (event as { id?: string }).id
    if (caseID === "M0F03" && id && durableEvents.has(id)) continue
    if (id) durableEvents.add(id)
    record("event", "sdk-http", { method: "session.log", sessionID, follow: false }, event)
  }
  return result
}
const unproven = (ids: string[]) => emit({ type: "outcome", value: { id: "M0F03.runner-gap", status: "unproven", operation_ids: ids, reason: "PROJECT_PERMISSION_DENIAL_UNSUPPORTED" } satisfies Outcome })
const harness = { messages, unproven, root, directory, project, options, operations, snapshots, record, outcome, ids, open, close, httpCall, call, session, create, put, entries, prompt, log, setFail: (value: boolean) => { failCompaction = value }, setSummary: (value: boolean) => { summary = value }, provenance, require, checkpoint, providerURL: provider.url.origin }
export type Harness = typeof harness
let ready = false
let failed = false
const cleanup = { scopes_closed: false, resources_closed: false }
let permission: Awaited<ReturnType<typeof permissionControl>> | undefined
try {
  if (caseID === "M0F03") permission = await permissionControl(harness)
  await open(caseID === "M0F01" ? "http" : "sdk")
  if (caseID === "bootstrap") await open("http")
  ready = true
  const executable = await realpath(process.execPath)
  await write({ type: "ready", options, bun: { path: executable, version: Bun.version, sha256: new Bun.CryptoHasher("sha256").update(await Bun.file(executable).arrayBuffer()).digest("hex") }, pid: process.pid })
  if (caseID === "M0F03") {
    await library(harness)
    await permissionRecovery(harness, permission!)
  }
  if (caseID !== "bootstrap" && caseID !== "M0F03") await scenarios(caseID, harness)
  if (sessions.size) {
    await open("http")
    for (const sessionID of sessions) {
      await httpCall("GET", `/api/experimental/session/${sessionID}/instructions/entries`)
      await httpCall("GET", `/api/session/${sessionID}/context`)
      const replay = await httpCall("GET", `/api/experimental/session/${sessionID}/log?follow=false`)
      if (replay.status !== 200 || typeof replay.body !== "string") throw new Error("durable HTTP replay failed")
      replay.body.split(/\r?\n\r?\n/).filter(Boolean).forEach((frame) => {
        const data = frame.split(/\r?\n/).filter((line) => line.startsWith("data:")).map((line) => line.slice(5).trimStart()).join("\n")
        if (data) {
          const event = JSON.parse(data) as { id?: string }
          if (caseID === "M0F03" && event.id && durableEvents.has(event.id)) return
          if (event.id) durableEvents.add(event.id)
          record("event", "sdk-http", { method: "HTTP durable log", sessionID }, event, { request: null, response: frame + "\n\n" })
        }
      })
    }
  }
} catch (error) {
  failed = true
  const category = error instanceof Error ? error.message.match(/BASELINE_(IMPORT_ESCAPE|DIRTY|IDENTITY)/)?.[0] : undefined
  await write({ type: ready ? "error" : "bootstrap-error", code: category ?? (ready ? "OPERATION_ERROR" : "BOOTSTRAP_FAILED"), message: ready ? "case operation failed" : "public runtime initialization failed" })
} finally {
  if (permission) {
    try { await permission.restore() } catch { failed = true; await write({ type: "error", code: "CLEANUP_FAILED", message: "project permission restoration failed" }) }
  }
  try { await close(); cleanup.scopes_closed = true } catch { failed = true }
  try { await provider.stop(true); cleanup.resources_closed = true } catch { failed = true }
  await Promise.allSettled([...pending])
  await write({ type: "loaded", value: provenance.entries() })
  await write({ type: "cleanup", value: cleanup })
}
process.exitCode = failed ? 1 : 0
