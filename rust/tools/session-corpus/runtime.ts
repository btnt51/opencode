import { mkdir, writeFile } from "node:fs/promises"
import { join } from "node:path"
import { fileURLToPath } from "node:url"
import { launch } from "./transport"
import { CorpusError } from "./identity"
import type { Item, Log, Runtime } from "./scenarios"

export type Operation = { index: number; case_id: string; target: "baseline" | "rust"; kind: "http" | "jsonl" | "lifecycle"; request: object; response: object | null }
export type Settings = { bun: string; root: string; rust?: string; host?: string; directory: string; operations: Operation[] }
type Reply = { options?: object; ready?: boolean; event?: string; protocol?: string; id?: string; ok?: boolean; result?: unknown; error?: { code: string; message: string }; status?: number; body?: unknown }
export async function runtime(target: "baseline" | "rust", settings: Settings, caseID: string) {
  const indexes: number[] = []
  let directory = settings.directory
  await mkdir(directory, { recursive: true })
  const env = () => ({
    PATH: "/usr/bin:/bin", HOME: directory, OPENCODE_TEST_HOME: directory,
    TMPDIR: directory, TMP: directory, TEMP: directory,
    XDG_CONFIG_HOME: join(directory, "config"), XDG_DATA_HOME: join(directory, "data"),
    XDG_CACHE_HOME: join(directory, "cache"), XDG_STATE_HOME: join(directory, "state"),
    ...(target === "baseline" && caseID === "C10-log-replay" ? { M0E_RETAIN_EVENTS: "true" } : {}),
    M0E_BASELINE_ROOT: settings.root, M0E_EVIDENCE: join(directory, "imports.json"), M0E_DIAGNOSTIC: join(directory, "milestones.jsonl"),
  })
  const shim = join(directory, "bun-no-env")
  if (target === "rust") {
    await writeFile(shim, "#!/bin/sh\nexec '" + settings.bun.replaceAll("'", "'\\''") + '\' --no-env-file "$@"\n', { mode: 0o700 })
  }
  const command = () => target === "baseline" ? [settings.bun, "--no-env-file", fileURLToPath(new URL("worker.ts", import.meta.url))] : [settings.rust!, "agent", "--db", join(directory, "rust.sqlite"), "--directory", directory, "--base-url", "http://127.0.0.1:1", "--model", "m0e-unused", "--bun", shim, "--host", settings.host!]
  const requestPrefix = crypto.randomUUID()
  let sequence = 0
  const operation = (kind: Operation["kind"], request: object) => {
    const value: Operation = { index: settings.operations.length, case_id: caseID, target, kind, request, response: null }
    settings.operations.push(value)
    indexes.push(value.index)
    return value
  }
  const start = async (reopen = false) => {
    const entry = operation("lifecycle", { op: reopen ? "reopen" : "start" })
    const process = launch(command(), directory, env())
    try {
      const ready = await process.next() as Reply
      if (target === "baseline" ? ready.ready !== true : ready.event !== "ready" || ready.protocol !== "m2a/2") throw new Error("invalid readiness")
      if (target === "baseline") {
        if (!ready.options) throw new Error("constructor options unavailable")
        entry.request = { ...entry.request, options: ready.options }
      }
      entry.response = ready
      return process
    } catch {
      await process.dispose()
      const category = process.stderr().match(/BASELINE_(IMPORT_ESCAPE|DIRTY|IDENTITY)/)?.[0] ?? "BOOTSTRAP_FAILED"
      throw new CorpusError(category, "runtime did not become ready")
    }
  }
  let process = await start()
  const close = async (sigkill = false) => {
    const entry = operation("lifecycle", { op: sigkill ? "SIGKILL" : "close" })
    if (sigkill) {
      process.kill()
      entry.response = { exit_code: await process.wait() }
      await process.dispose()
      return
    }
    const reply = await process.send({ id: `${requestPrefix}_close_${sequence++}`, op: "close" }) as Reply
    if (reply.ok !== true) throw new Error("close failed")
    process.child.stdin.end()
    const code = await process.wait()
    entry.response = { acknowledgement: reply, exit_code: code }
    if (code !== 0) throw new Error("close failed")
    await process.dispose()
  }
  const jsonl = async (op: string, fields: object) => {
    const request = { id: `${requestPrefix}_request_${sequence++}`, op, ...fields }
    const entry = operation("jsonl", request)
    const reply = await process.send(request) as Reply
    entry.response = reply
    if (reply.id !== request.id) throw new Error("invalid reply identity")
    return reply
  }
  const http = async (method: string, path: string, body?: object) => {
    const request = { method, path, ...(body === undefined ? {} : { body }) }
    const entry = operation("http", request)
    const reply = await process.send({ id: `${requestPrefix}_request_${sequence++}`, ...request }) as Reply
    entry.response = { status: reply.status, body: reply.body }
    return reply
  }
  const result = (reply: Reply) => {
    if (reply.ok !== true) throw new Error("operation rejected")
    return reply.result
  }
  const data = (reply: Reply) => {
    if (reply.status !== 200) throw new Error("HTTP operation rejected")
    return (reply.body as { data: unknown }).data
  }
  const api: Runtime = {
    target, indexes,
    async create(session) {
      if (target === "rust") { result(await jsonl("session.create", { sessionID: session })); return }
      data(await http("POST", "/api/session", { id: session, location: { directory } }))
    },
    async admit(session, id, text, options = {}) {
      if (target === "rust") {
        const reply = await jsonl(options.delivery === "queue" ? "session.enqueue" : "session.prompt", { sessionID: session, itemID: id, text, ...(options.delivery === "queue" ? {} : { resume: false }) })
        if (reply.ok === false && reply.error?.code === "CONFLICT") return { id, conflict: true }
        return { id: (result(reply) as { itemID: string }).itemID, conflict: false }
      }
      const reply = await http("POST", `/api/session/${session}/${options.synthetic ? "synthetic" : "prompt"}`, { id, text, resume: false, ...(options.metadata === undefined ? {} : { metadata: options.metadata }), ...(options.description === undefined ? {} : { description: options.description }), ...(options.delivery === undefined ? {} : { delivery: options.delivery }) })
      if (reply.status === 409) return { id, conflict: true }
      return { id: (data(reply) as { id: string }).id, conflict: false }
    },
    async list(session) {
      if (target === "baseline") return (data(await http("GET", `/api/session/${session}/inbox`)) as Item[]).map((item) => ({ id: item.id, sessionID: item.sessionID, type: item.type, payload: item.payload, delivery: item.delivery }))
      const items = result(await jsonl("session.inbox.list", { sessionID: session })) as { itemID: string; text: string; delivery: string }[]
      return items.map((item) => ({ id: item.itemID, sessionID: session, type: "user", payload: { text: item.text }, delivery: item.delivery }))
    },
    async cancel(session, id) {
      if (target === "rust") return (await jsonl("session.inbox.cancel", { sessionID: session, itemID: id })).ok === true
      return (await http("DELETE", `/api/session/${session}/inbox/${id}`)).status === 204
    },
    async update(session, id) {
      if (target === "rust") return (await jsonl("session.inbox.update", { sessionID: session, itemID: id, delivery: "queue" })).ok === true
      return (await http("PATCH", `/api/session/${session}/inbox/${id}`, { delivery: "queue" })).status === 204
    },
    async invisible(session) {
      if (target === "rust") return (result(await jsonl("session.history", { sessionID: session })) as { messages: unknown[] }).messages.length === 0
      const user = data(await http("GET", `/api/session/${session}/message?type=user`)) as unknown[]
      const synthetic = data(await http("GET", `/api/session/${session}/message?type=synthetic`)) as unknown[]
      return user.length === 0 && synthetic.length === 0
    },
    async reopen(sigkill = false) { await close(sigkill); process = await start(true) },
    async fresh() { await close(); directory = join(settings.directory, "fresh-" + crypto.randomUUID()); await mkdir(directory, { recursive: true }); process = await start() },
    async log(session, after) {
      const reply = await http("GET", `/api/experimental/session/${session}/log?follow=false${after === undefined ? "" : `&after=${after}`}`)
      if (reply.status !== 200 || typeof reply.body !== "string") throw new Error("log unavailable")
      const frames: Log["frames"] = reply.body.split(/\r?\n\r?\n/).filter(Boolean).map((frame) => {
        const lines = frame.split(/\r?\n/)
        return { event: lines.find((line) => line.startsWith("event:"))?.slice(6).trim(), data: JSON.parse(lines.filter((line) => line.startsWith("data:")).map((line) => line.slice(5).trimStart()).join("\n")) }
      })
      const entry = settings.operations.at(-1)!
      entry.response = { status: reply.status, body: { text: reply.body, frames } }
      return { frames, text: reply.body }
    },
  }
  return { api, close, dispose: () => process.dispose(), imports: join(directory, "imports.json") }
}
