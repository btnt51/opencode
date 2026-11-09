import { chmod, readFile, stat } from "node:fs/promises"
import { join } from "node:path"
import type { Harness } from "./worker"
import type { Json } from "./evidence"

const fixture = "M0F03 runner permission fixture.\n"
const marker = "M0F03 runner permission fixture."
const hash = (bytes: Uint8Array) => new Bun.CryptoHasher("sha256").update(bytes).digest("hex")
const object = (value: Json) => value as Record<string, Json>
const array = (value: Json) => value as Json[]
const text = (value: Json): string => typeof value === "string" ? value : Array.isArray(value) ? value.map(text).join("\n") : value && typeof value === "object" ? Object.values(value).map(text).join("\n") : ""

export async function permissionControl(h: Harness) {
  const path = join(h.project, "AGENTS.md")
  const observed = {
    platform: process.platform as string, euid: process.geteuid?.() ?? null, path,
    readable: null as null | { mode: number; sha256: string },
    denied: null as null | { mode: number; read_error: string | null },
    supported: false,
    unsupported_reason: null as null | "PLATFORM" | "IDENTITY" | "CHMOD_UNAVAILABLE" | "DENIAL_INEFFECTIVE",
  }
  let restored = false
  const restore = async () => {
    if (restored) return
    const response = { path, mode: null as number | null, sha256: null as string | null, restored: false }
    try {
      await chmod(path, 0o644)
      response.mode = (await stat(path)).mode & 0o777
      response.sha256 = hash(await readFile(path))
      response.restored = response.mode === 0o644 && response.sha256 === hash(new TextEncoder().encode(fixture))
      if (!response.restored) throw new Error("project restoration mismatch")
      h.record("lifecycle", "sdk-http", { operation: "project-permission-restore" }, response)
      restored = true
    } catch (error) {
      h.record("lifecycle", "sdk-http", { operation: "project-permission-restore" }, response, undefined, { code: "OPERATION_ERROR", message: "project permission restoration failed" })
      throw error
    }
  }
  try {
    await Bun.write(path, fixture)
    observed.readable = { mode: (await stat(path)).mode & 0o777, sha256: hash(await readFile(path)) }
    if (observed.readable.sha256 !== hash(new TextEncoder().encode(fixture))) throw new Error("project fixture mismatch")
    if (process.platform !== "linux") observed.unsupported_reason = "PLATFORM"
    if (!observed.unsupported_reason && (observed.euid === null || observed.euid === 0)) observed.unsupported_reason = "IDENTITY"
    if (!observed.unsupported_reason) {
      try { await chmod(path, 0) } catch (error) {
        if (!["ENOSYS", "ENOTSUP", "EOPNOTSUPP"].includes((error as NodeJS.ErrnoException).code ?? "")) throw error
        observed.unsupported_reason = "CHMOD_UNAVAILABLE"
      }
      if (!observed.unsupported_reason) {
        observed.denied = { mode: (await stat(path)).mode & 0o777, read_error: null }
        try { await readFile(path) } catch (error) {
          const code = (error as NodeJS.ErrnoException).code
          if (code !== "EACCES" && code !== "EPERM") throw error
          observed.denied.read_error = code
        }
        observed.supported = observed.denied.mode === 0 && observed.denied.read_error !== null
        if (!observed.supported) observed.unsupported_reason = "DENIAL_INEFFECTIVE"
      }
    }
    const id = h.record("lifecycle", "sdk-http", { operation: "project-permission-control" }, observed)
    return { supported: observed.supported, id, restore }
  } catch (error) {
    h.record("lifecycle", "sdk-http", { operation: "project-permission-control" }, observed, undefined, { code: "OPERATION_ERROR", message: "project permission control failed" })
    await restore()
    throw error
  }
}

export async function permissionRecovery(h: Harness, control: Awaited<ReturnType<typeof permissionControl>>) {
  if (!control.supported) { h.unproven([control.id]); return }
  const start = h.operations.length
  const sessionID = await h.create()
  const messageID = `msg_m0f${crypto.randomUUID().replaceAll("-", "")}`
  const input = { sessionID, id: messageID, text: "M0F03 original permission recovery prompt" }
  const phase = async (name: "blocked" | "recovered") => {
    const offset = h.operations.length
    await h.call("session.prompt", name === "blocked" ? input : { ...input, resume: true }, () => h.session().prompt(name === "blocked" ? input : { ...input, resume: true }), false)
    await h.call("session.wait", { sessionID }, () => h.session().wait({ sessionID }))
    const inbox = await h.call("session.inbox.list", { sessionID }, () => h.session().inbox.list({ sessionID }))
    const messages = await h.call("message.list", { sessionID, type: "user", order: "asc" }, () => h.messages().list({ sessionID, type: "user", order: "asc" }))
    const context = await h.call("session.context", { sessionID }, () => h.session().context({ sessionID }))
    const events = await h.log(sessionID)
    const operations = h.operations.slice(offset)
    const sdkID = (method: string) => operations.find((value) => value.kind === "sdk" && object(value.request).method === method)!.id
    const hooks = (hook: string) => operations.filter((value) => value.kind === "hook" && object(value.request).hook === hook).map((value) => value.id)
    const operation_ids = {
      prompt: sdkID("session.prompt"), wait: sdkID("session.wait"), inbox: sdkID("session.inbox.list"), messages: sdkID("message.list"), context: sdkID("session.context"),
      events: h.operations.filter((value) => value.kind === "event" && value.lane === "sdk-http" && object(value.request).sessionID === sessionID && (operations.includes(value) || events.some((event) => object(event).id !== undefined && object(event).id === object(value.response).id))).map((value) => value.id),
      context_hooks: hooks("context"), model_hooks: hooks("model.request"), http_hooks: hooks("http.request"), provider: operations.filter((value) => value.kind === "provider").map((value) => value.id),
    }
    h.record("lifecycle", "sdk-http", { operation: "runner-phase", phase: name, sessionID, messageID }, { settled: true, operation_ids })
    const unique = [...new Map(events.filter((value) => typeof object(value).id === "string").map((value) => [object(value).id, value])).values()].sort((a, b) => Number(object(object(a).durable).seq) - Number(object(object(b).durable).seq))
    return { inbox, messages, context, events: unique, operations, operation_ids }
  }
  const blocked = await phase("blocked")
  await control.restore()
  await h.close()
  await h.open()
  const recovered = await phase("recovered")
  const ofType = (events: Json[], type: string) => events.filter((value) => object(value).type === type)
  const originalEvents = (values: Json[]) => values.filter((value) => object(object(value).data).sessionID === sessionID && object(object(value).data).inboxID === messageID)
  const initial = ofType(recovered.events, "session.instructions.updated")
  const failed = ofType(blocked.events, "session.execution.failed")
  const hooks = (kind: string, hook: string) => recovered.operations.filter((value) => value.kind === "hook" && object(value.request).hook === hook && object(value.request).kind === kind)
  const providers = recovered.operations.filter((value) => value.kind === "provider")
  const correlation = ["primary", "title"].map((kind) => {
    const http = hooks(kind, "http.request")
    const model = hooks(kind, "model.request")
    const matches = http.length === 1 ? providers.filter((value) => {
      const sent = object(value.request)
      const supplied = object(object(http[0].response).request)
      return http[0].ordinal < value.ordinal && sent.method === supplied.method && sent.url === supplied.url
        && JSON.stringify(sent.body) === JSON.stringify(supplied.body)
        && JSON.stringify(sent.redacted_headers) === JSON.stringify(supplied.redacted_headers)
        && Object.entries(object(supplied.headers)).every(([key, header]) => object(sent.headers)[key] === header)
        && object(sent.headers)["x-opencode-session"] === sessionID && object(sent.body).model === "fixture-model"
    }) : []
    const linked = http.length === 1 && model.length === 1 && model[0].ordinal < http[0].ordinal
      && object(http[0].request).sessionID === sessionID && object(model[0].request).sessionID === sessionID
      && object(http[0].request).agent === object(model[0].request).agent
      && JSON.stringify(object(http[0].request).model) === JSON.stringify(object(model[0].request).model)
      && object(object(http[0].request).model).providerID === "fixture" && object(object(http[0].request).model).id === "fixture-model"
    return { kind, http, model, matches, linked }
  })
  const primary = correlation[0]
  const contexts = recovered.operations.filter((value) => value.kind === "hook" && object(value.request).hook === "context"
    && object(value.request).sessionID === sessionID && primary.model.length === 1
    && object(value.request).agent === object(primary.model[0].request).agent
    && JSON.stringify(object(value.request).model) === JSON.stringify(object(primary.model[0].request).model)
    && value.ordinal < primary.model[0].ordinal)
  const pass = array(blocked.inbox).length === 1 && array(blocked.inbox).every((value) => object(value).id === messageID && object(value).sessionID === sessionID && object(value).type === "user" && object(object(value).payload).text === input.text) && array(object(blocked.messages).data).length === 0 && array(blocked.context).every((value) => object(value).type !== "user" || object(value).id !== messageID)
    && ofType(blocked.events, "session.instructions.updated").length === 0 && ofType(blocked.events, "session.inbox.delivered").length === 0
    && ofType(blocked.events, "session.inbox.enqueued").length === 1 && originalEvents(ofType(blocked.events, "session.inbox.enqueued")).length === 1
    && failed.some((value) => object(object(object(value).data).error).type === "unknown" && object(object(object(value).data).error).message === "Instruction initialization blocked by unavailable sources: core/instructions")
    && [blocked.operation_ids.context_hooks, blocked.operation_ids.model_hooks, blocked.operation_ids.http_hooks, blocked.operation_ids.provider].every((value) => value.length === 0)
    && array(recovered.inbox).length === 0 && array(object(recovered.messages).data).length === 1 && array(object(recovered.messages).data).every((value) => object(value).id === messageID && object(value).type === "user" && object(value).text === input.text)
    && ofType(recovered.events, "session.inbox.enqueued").length === 1 && originalEvents(ofType(recovered.events, "session.inbox.enqueued")).length === 1
    && ofType(recovered.events, "session.inbox.delivered").length === 1 && originalEvents(ofType(recovered.events, "session.inbox.delivered")).length === 1
    && initial.length === 1 && object(object(initial[0]).data).text === undefined && /^[0-9a-f]{64}$/.test(String(object(object(object(initial[0]).data).delta)["core/instructions"]))
    && ofType(recovered.events, "session.execution.succeeded").length === 1
    && recovered.operation_ids.model_hooks.length === 2 && recovered.operation_ids.http_hooks.length === 2
    && providers.length === 2 && correlation.every((value) => value.linked && value.matches.length === 1)
    && new Set(correlation.flatMap((value) => value.matches.map((operation) => operation.id))).size === 2
    && primary.matches.length === 1 && text(object(object(primary.matches[0].request).body).instructions).includes(marker)
    && contexts.length === 1 && text(object(contexts[0].response).system).includes(marker)
  h.outcome("runner-gap", pass, [control.id, ...h.ids(start)])
}
