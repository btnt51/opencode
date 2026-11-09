import { join } from "node:path"
import { mkdir } from "node:fs/promises"
import type { Harness } from "./worker"
import type { Json, Operation } from "./evidence"

const initial = '<context key="test">\nA\n</context>'
const baselineB = '<context key="test">\nB\n</context>'
const changed = 'The context under "test" changed and supersedes the previous value:\n' + baselineB
const removed = 'The context under "test" no longer applies. Disregard it.'
const object = (value: Json) => value as Record<string, Json>
const array = (value: Json) => value as Json[]
function text(value: Json): string {
  if (typeof value === "string") return value
  if (Array.isArray(value)) return value.map(text).join("\n")
  if (value !== null && typeof value === "object") return Object.values(value).map(text).join("\n")
  return ""
}
const contexts = (h: Harness, sessionID: string) => h.snapshots.filter((value) => value.hook === "context" && object(value.fields).sessionID === sessionID)
const current = (h: Harness, sessionID: string) => contexts(h, sessionID).at(-1)!
const instructionEvents = (values: Json[]) => values.filter((value) => object(value).type === "session.instructions.updated")
const entryEvents = (values: Json[]) => instructionEvents(values).filter((value) => Object.keys(object(object(value).data).delta as Record<string, Json>).some((key) => key === "entry/test" || key === "entries/test" || key.endsWith("/test")))
const eventType = (values: Json[], type: string) => values.filter((value) => object(value).type === type)
const entryValue = (values: { key: string; value: Json }[], key = "test") => values.find((value) => value.key === key)?.value
const wire = (h: Harness, start: number) => h.operations.slice(start).filter((value) => value.kind === "provider")
const body = (operation: Operation) => object(object(operation.request).body)
const checkpointIn = (value: Json, checkpoint: Json) => JSON.stringify(value).includes(JSON.stringify(checkpoint))
const fullProfile = (operations: Operation[]) => operations.every((value) => { const input = body(value); return input.store === false && input.previous_response_id === undefined && Array.isArray(input.input) })

export async function scenarios(caseID: string, h: Harness) {
  if (caseID === "M0F01") return crud(h)
  if (caseID === "M0F02") return chronology(h)
  if (caseID === "M0F04") return compaction(h)
  if (caseID === "M0F05") return fork(h)
  if (caseID === "M0F06") return move(h)
  if (caseID === "M0F07") return revert(h)
  throw new Error("unknown case")
}

async function crud(h: Harness) {
  const start = h.operations.length
  const sessionID = `ses_m0f${crypto.randomUUID().replaceAll("-", "")}`
  const secondID = `ses_m0f${crypto.randomUUID().replaceAll("-", "")}`
  const created = await h.httpCall("POST", "/api/session", { id: sessionID, location: { directory: h.project } })
  if (created.status !== 200) throw new Error("create failed")
  await h.httpCall("POST", "/api/session", { id: secondID, location: { directory: h.project } })
  const path = `/api/experimental/session/${sessionID}/instructions/entries`
  const list = async () => { const result = await h.httpCall("GET", path); if (result.status !== 200) throw new Error("list failed"); return array(object(result.body).data) }
  const states: Json[] = []
  const results: boolean[] = []
  for (const value of ["text", true, 7, { nested: [1, "two"] }, [false, null], null]) {
    const put = await h.httpCall("PUT", path + "/test", { value })
    const entries = await list()
    states.push(entries)
    results.push(put.status === 204 && JSON.stringify(object(entries[0]).value) === JSON.stringify(value))
  }
  results.push((await h.httpCall("DELETE", path + "/test")).status === 204 && (await list()).length === 0)
  results.push((await h.httpCall("DELETE", path + "/test")).status === 204)
  results.push((await h.httpCall("PUT", path + "/test", { value: "reinserted" })).status === 204 && object((await list())[0]).value === "reinserted")
  h.outcome("crud", results.every(Boolean), h.ids(start))
  const orderStart = h.operations.length
  await h.httpCall("PUT", path + "/z", { value: "last" })
  await h.httpCall("PUT", path + "/a", { value: "first" })
  const ordered = await list()
  h.outcome("order", JSON.stringify(ordered.map((value) => object(value).key)) === JSON.stringify(["a", "test", "z"]), h.ids(orderStart))
  const isolationStart = h.operations.length
  const separate = await h.httpCall("GET", `/api/experimental/session/${secondID}/instructions/entries`)
  h.outcome("isolation", separate.status === 200 && array(object(separate.body).data).length === 0, h.ids(isolationStart))
  const reopenStart = h.operations.length
  await h.open("sdk")
  const reopened = await h.entries(sessionID)
  h.outcome("reopen", JSON.stringify(reopened) === JSON.stringify(ordered), h.ids(reopenStart))
  await h.open("http")
  const keyStart = h.operations.length
  const invalid = await h.httpCall("PUT", path + "/Bad_key", { value: "invalid" })
  const unknown = await h.httpCall("GET", "/api/experimental/session/ses_m0funknown/instructions/entries")
  h.outcome("key", invalid.status === 400 && unknown.status === 404 && JSON.stringify(await list()) === JSON.stringify(ordered), h.ids(keyStart))
  const bytesStart = h.operations.length
  const accepted = "x".repeat(262142)
  const rejected = "x".repeat(262143)
  const equal = await h.httpCall("PUT", path + "/bytes", { value: accepted })
  const overflow = await h.httpCall("PUT", path + "/bytes", { value: rejected })
  const after = await list()
  h.outcome("bytes", new TextEncoder().encode(JSON.stringify(accepted)).length === 262144 && new TextEncoder().encode(JSON.stringify(rejected)).length === 262145 && equal.status === 204 && overflow.status === 413 && object(after.find((value) => object(value).key === "bytes")!).value === accepted, h.ids(bytesStart))
}

async function chronology(h: Harness) {
  const start = h.operations.length
  const sessionID = await h.create()
  await h.put(sessionID, "A")
  const first = await h.prompt(sessionID, "first boundary")
  const firstContext = current(h, sessionID)
  const initialEvents = await h.log(sessionID)
  h.outcome("initial", text(firstContext.fields).includes(initial) && text(firstContext.fields).includes("M0F origin discovered instruction") && text(firstContext.fields).includes("<env>") && instructionEvents(initialEvents).some((value) => !object(object(value).data).text), h.ids(start))
  const changeStart = h.operations.length
  await h.put(sessionID, "B")
  await h.prompt(sessionID, "second boundary")
  const changedContext = current(h, sessionID)
  const changedEvents = await h.log(sessionID)
  const changedMessages = text(object(changedContext.fields).messages)
  h.outcome("changed", text(object(changedContext.fields).system).includes(initial) && changedMessages.includes(changed) && changedMessages.indexOf("first boundary") < changedMessages.indexOf(changed) && changedMessages.indexOf(changed) < changedMessages.indexOf("second boundary") && instructionEvents(changedEvents).some((value) => text(object(object(value).data).text).includes(changed)), h.ids(changeStart))
  const unchangedStart = h.operations.length
  await h.put(sessionID, "B")
  await h.prompt(sessionID, "unchanged boundary")
  const unchangedEvents = await h.log(sessionID)
  h.outcome("unchanged", entryEvents(changedEvents).length === entryEvents(unchangedEvents).length, h.ids(unchangedStart))
  const removalStart = h.operations.length
  await h.call("session.instructions.entry.remove", { sessionID, key: "test" }, () => h.session().instructions.entry.remove({ sessionID, key: "test" }))
  await h.prompt(sessionID, "removed boundary")
  const removedContext = current(h, sessionID)
  const beforeReopen = await h.log(sessionID)
  h.outcome("removed", text(object(removedContext.fields).messages).includes(removed) && instructionEvents(beforeReopen).some((value) => text(object(object(value).data).text).includes(removed)), h.ids(removalStart))
  const reopenStart = h.operations.length
  await h.open()
  const afterReopen = await h.log(sessionID)
  await h.prompt(sessionID, "reopened boundary")
  h.outcome("reopen", JSON.stringify(beforeReopen) === JSON.stringify(afterReopen) && text(current(h, sessionID).fields).includes(changed) && text(current(h, sessionID).fields).includes(removed), h.ids(reopenStart))
  const orderStart = h.operations.length
  const history = await h.call("session.context", { sessionID }, () => h.session().context({ sessionID }))
  const fields = object(current(h, sessionID).fields)
  const messages = text(fields.messages)
  const chronology = ["first boundary", changed, "second boundary", "unchanged boundary", removed, "removed boundary", "reopened boundary"].map((value) => messages.indexOf(value))
  h.record("lifecycle", "sdk-http", { observation: "context chronology", sessionID, first_message_id: first }, { positions: chronology, history })
  h.outcome("request-order", chronology.every((value, index) => value >= 0 && (index === 0 || value > chronology[index - 1])) && text(history).includes(changed) && text(history).includes(removed), h.ids(orderStart).concat(current(h, sessionID).id))
}

async function compaction(h: Harness) {
  const start = h.operations.length
  const sessionID = await h.create()
  await h.put(sessionID, "A")
  await h.prompt(sessionID, "before compaction A")
  await h.put(sessionID, "B")
  await h.prompt(sessionID, "before compaction B")
  const before = current(h, sessionID)
  const compactStart = h.operations.length
  await h.call("session.compact", { sessionID }, () => h.session().compact({ sessionID }))
  await h.call("session.wait", { sessionID }, () => h.session().wait({ sessionID }))
  const completedEvents = await h.log(sessionID)
  await h.prompt(sessionID, "after successful checkpoint")
  const success = current(h, sessionID)
  const compactWires = wire(h, compactStart)
  const trigger = compactWires.find((value) => JSON.stringify(body(value).input).includes('"compaction_trigger"'))
  const following = compactWires.filter((value) => !JSON.stringify(body(value).input).includes('"compaction_trigger"')).at(-1)
  const starts = eventType(completedEvents, "session.compaction.started")
  const ended = eventType(completedEvents, "session.compaction.ended")
  h.outcome("trigger", Boolean(trigger && following && checkpointIn(body(following).input, h.checkpoint) && starts.length === 1 && ended.length === 1 && fullProfile(compactWires) && text(object(ended[0]).data).includes("opaque-fixture")), h.ids(start))
  h.outcome("epoch-success", text(object(before.fields).system).includes(initial) && text(object(before.fields).messages).includes(changed) && text(object(success.fields).system).includes(baselineB) && !text(object(success.fields).system).includes(initial) && !text(object(success.fields).messages).includes(changed) && ended.length === 1 && Boolean(following && checkpointIn(body(following).input, h.checkpoint)), h.ids(start))
  const endpointStart = h.operations.length
  const { Effect, Layer } = await import(h.require.resolve("effect"))
  const { LLM, LLMClient, LLMRequest, Message } = await import(h.provenance.verify(join(h.root, "packages/ai/src/index.ts")))
  const { OpenAI } = await import(h.provenance.verify(join(h.root, "packages/ai/src/providers.ts")))
  const { RequestExecutor } = await import(h.provenance.verify(join(h.root, "packages/ai/src/route.ts")))
  const result = await Effect.runPromise(Effect.gen(function* () {
    const model = OpenAI.configure({ apiKey: "fixture", baseURL: h.providerURL + "/v1" }).responses("fixture")
    const request = LLM.request({ model, prompt: "original" })
    const compacted = yield* LLMClient.compact(request)
    const following = yield* LLMClient.generate(LLMRequest.update(request, { messages: [...compacted.replacement, Message.user("after checkpoint")] }))
    return { compacted, following }
  }).pipe(Effect.provide(LLMClient.layer.pipe(Layer.provide(RequestExecutor.fetchLayer)))))
  h.record("library", "native-provider", { method: "LLMClient.compact/generate", prompt: "original", after: "after checkpoint" }, result)
  const endpointWires = wire(h, endpointStart)
  h.outcome("endpoint", endpointWires.some((value) => text(object(value.request).url).endsWith("/responses/compact")) && endpointWires.some((value) => checkpointIn(body(value).input, h.checkpoint) && text(body(value).input).includes("after checkpoint")) && text(result).includes("fixture answer"), h.ids(endpointStart))
  const failureStart = h.operations.length
  await h.put(sessionID, "C")
  await h.prompt(sessionID, "before failed checkpoint C")
  const failureBefore = current(h, sessionID)
  h.setFail(true)
  await h.call("session.compact", { sessionID }, () => h.session().compact({ sessionID }))
  await h.call("session.wait", { sessionID }, () => h.session().wait({ sessionID }))
  h.setFail(false)
  const failedEvents = await h.log(sessionID)
  await h.prompt(sessionID, "after failed checkpoint")
  const failureAfter = current(h, sessionID)
  const failureWires = wire(h, failureStart)
  const last = failureWires.at(-1)
  h.outcome("epoch-failure", eventType(failedEvents, "session.compaction.failed").length === 1 && eventType(failedEvents, "session.compaction.ended").length === 1 && JSON.stringify(object(failureBefore.fields).system) === JSON.stringify(object(failureAfter.fields).system) && text(object(failureAfter.fields).messages).includes('The context under "test" changed') && text(object(failureAfter.fields).messages).includes('<context key="test">\nC\n</context>') && failureWires.some((value) => object(value.response).status === 400) && Boolean(last && checkpointIn(body(last).input, h.checkpoint)) && fullProfile(failureWires), h.ids(failureStart))
  const summaryStart = h.operations.length
  h.setSummary(true)
  await h.call("session.compact", { sessionID }, () => h.session().compact({ sessionID }))
  await h.call("session.wait", { sessionID }, () => h.session().wait({ sessionID }))
  h.setSummary(false)
  const summaryEvents = await h.log(sessionID)
  await h.prompt(sessionID, "after labelled hook summary")
  h.outcome("hook-summary", eventType(summaryEvents, "session.compaction.ended").some((value) => text(object(value).data).includes("M0F labelled hook summary")) && wire(h, summaryStart).every((value) => !JSON.stringify(body(value).input).includes('"compaction_trigger"')), h.ids(summaryStart))
}

async function fork(h: Harness) {
  const start = h.operations.length
  const parent = await h.create()
  await h.put(parent, "A")
  const old = await h.prompt(parent, "older fork cutoff")
  await h.put(parent, "B")
  await h.prompt(parent, "project newest B before fork")
  const forked = await h.call("session.fork", { sessionID: parent, before: old }, () => h.session().fork({ sessionID: parent, before: old }))
  const child = object(forked).id as string
  await h.entries(parent)
  const childEntries = await h.entries(child)
  await h.prompt(child, "fork next boundary")
  const childContext = current(h, child)
  const history = await h.call("session.context", { sessionID: child }, () => h.session().context({ sessionID: child }))
  h.outcome("latest-cutoff", child !== parent && entryValue(childEntries) === "B" && text(object(childContext.fields).system).includes(baselineB) && !text(history).includes("project newest B before fork"), h.ids(start))
  const isolationStart = h.operations.length
  await h.put(child, "child only")
  await h.put(parent, "parent only")
  const childAfter = await h.entries(child)
  const parentAfter = await h.entries(parent)
  h.outcome("isolation", entryValue(childAfter) === "child only" && entryValue(parentAfter) === "parent only", h.ids(isolationStart))
}

async function move(h: Harness) {
  const start = h.operations.length
  const destination = join(h.directory, "destination")
  await mkdir(destination, { recursive: true })
  await Bun.write(join(destination, "AGENTS.md"), "M0F destination discovered instruction")
  const sessionID = await h.create()
  await h.put(sessionID, "A")
  await h.prompt(sessionID, "origin boundary")
  const origin = current(h, sessionID)
  await h.call("session.move", { sessionID, directory: destination }, () => h.session().move({ sessionID, directory: destination }))
  await h.call("session.wait", { sessionID }, () => h.session().wait({ sessionID }))
  await h.prompt(sessionID, "destination boundary")
  const moved = current(h, sessionID)
  const events = await h.log(sessionID)
  h.outcome("epoch", text(object(origin.fields).system).includes("M0F origin discovered instruction") && text(object(moved.fields).system).includes("M0F origin discovered instruction") && text(object(moved.fields).system).includes(initial), h.ids(start))
  h.outcome("destination", text(object(moved.fields).messages).includes("M0F destination discovered instruction") && instructionEvents(events).some((value) => text(object(object(value).data).text).includes("M0F destination discovered instruction")), h.ids(start))
  const reopenStart = h.operations.length
  await h.open()
  const reopenedEvents = await h.log(sessionID)
  const info = await h.call("session.get", { sessionID }, () => h.session().get({ sessionID }))
  await h.prompt(sessionID, "reopen destination boundary")
  const reopened = current(h, sessionID)
  const routes = h.snapshots.filter((value) => value.hook === "model.request" && object(value.fields).sessionID === sessionID)
  h.outcome("reopen", JSON.stringify(events) === JSON.stringify(reopenedEvents) && text(info).includes(destination) && text(object(reopened.fields).system).includes("M0F origin discovered instruction") && text(object(reopened.fields).messages).includes("M0F destination discovered instruction") && routes.length >= 3 && routes.every((value) => JSON.stringify(object(value.fields).model) === JSON.stringify(object(routes[0].fields).model)) && wire(h, start).every((value) => text(object(value.request).url).startsWith(h.providerURL)), h.ids(reopenStart).concat(routes.map((value) => value.id)))
}

async function revert(h: Harness) {
  const start = h.operations.length
  const sessionID = await h.create()
  await h.put(sessionID, "A")
  await h.prompt(sessionID, "before revert baseline")
  await h.put(sessionID, "B")
  const target = await h.prompt(sessionID, "revert target boundary")
  await h.call("session.revert.stage", { sessionID, messageID: target, files: false }, () => h.session().revert.stage({ sessionID, messageID: target, files: false }))
  await h.call("session.revert.clear", { sessionID }, () => h.session().revert.clear({ sessionID }))
  await h.prompt(sessionID, "after staged revert clear")
  const cleared = current(h, sessionID)
  h.outcome("stage-clear", text(object(cleared.fields).system).includes(initial) && text(object(cleared.fields).messages).includes(changed) && entryValue(await h.entries(sessionID)) === "B", h.ids(start))
  const commitStart = h.operations.length
  const beforeCommit = await h.call("session.context", { sessionID }, () => h.session().context({ sessionID }))
  const targetIndex = array(beforeCommit).findIndex((value) => object(value).id === target)
  const prefix = array(beforeCommit).slice(0, targetIndex)
  const suffix = array(beforeCommit).slice(targetIndex)
  await h.call("session.revert.stage", { sessionID, messageID: target, files: false }, () => h.session().revert.stage({ sessionID, messageID: target, files: false }))
  await h.call("session.revert.commit", { sessionID }, () => h.session().revert.commit({ sessionID }))
  await h.prompt(sessionID, "after committed revert")
  const committed = current(h, sessionID)
  const committedEvents = await h.log(sessionID)
  const afterCommit = await h.call("session.context", { sessionID }, () => h.session().context({ sessionID }))
  const commitEvent = eventType(committedEvents, "session.revert.committed").at(-1)
  const commitSequence = commitEvent ? object(object(commitEvent).durable).seq as number : -1
  const updates = instructionEvents(committedEvents).filter((value) => (object(object(value).durable).seq as number) > commitSequence)
  const hashB = new Bun.CryptoHasher("sha256").update(JSON.stringify("B")).digest("hex")
  const initialized = updates.some((value) => {
    const data = object(object(value).data)
    return data.text === undefined && Object.entries(object(data.delta)).some(([key, hash]) => key.endsWith("/test") && hash === hashB)
  })
  const prefixRetained = JSON.stringify(array(afterCommit).slice(0, prefix.length)) === JSON.stringify(prefix)
  const suffixRemoved = suffix.every((value) => !array(afterCommit).some((retained) => object(retained).id === object(value).id))
  h.outcome("commit-reset", text(object(committed.fields).system).includes(baselineB) && !text(object(committed.fields).system).includes(initial) && entryValue(await h.entries(sessionID)) === "B" && commitSequence >= 0 && initialized && updates.every((value) => !text(object(object(value).data).text).includes(changed)) && targetIndex > 0 && prefixRetained && suffixRemoved, h.ids(commitStart))
}
