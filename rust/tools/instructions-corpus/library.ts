import { join } from "node:path"
import { json } from "./evidence"
import type { Harness } from "./worker"

export async function library(h: Harness) {
  const { Instructions } = await import(h.provenance.verify(join(h.root, "packages/core/src/instructions/index.ts")))
  const { Effect, Option, Schema } = await import(h.require.resolve("effect"))
  const key = Instructions.Key.make("corpus/first")
  const other = Instructions.Key.make("corpus/second")
  const error = (value: { _tag: string; message: string; key?: string; keys?: string[] }) => ({ tag: value._tag, message: value.message, ...(value.key === undefined ? {} : { key: value.key }), ...(value.keys === undefined ? {} : { keys: value.keys }) })
  const diff = async (observed: unknown, previous?: unknown) => Effect.runPromise(Instructions.diff(observed, previous).pipe(Effect.match({ onFailure: (value: { _tag: string; message: string; keys?: string[] }) => ({ error: error(value) }), onSuccess: (value: unknown) => ({ admission: value }) })))
  const source = (sourceKey: string, read: unknown) => Instructions.make({ key: sourceKey, codec: Schema.Json, read: Effect.succeed(read), render: { initial: (value: unknown) => `${sourceKey}:${JSON.stringify(value)}`, changed: (previous: unknown, current: unknown) => `${sourceKey}:${JSON.stringify(previous)}->${JSON.stringify(current)}`, removed: (previous: unknown) => `${sourceKey}:removed:${JSON.stringify(previous)}` } })
  const start = h.operations.length
  const blocked = await diff([{ key, value: Instructions.unavailable }])
  h.record("library", "library", { method: "diff", observed: [{ key, value: { kind: "unavailable" } }] }, blocked)
  h.outcome("initial-blocked", blocked.error?.tag === "Instructions.InitializationBlocked" && blocked.error.message === `Instruction initialization blocked by unavailable sources: ${key}` && JSON.stringify(blocked.error.keys) === JSON.stringify([key]), h.ids(start))
  const initial = await diff([{ key, value: { b: 2, a: 1 } }])
  const hash = Instructions.hash({ a: 1, b: 2 })
  const values = { [key]: hash }
  const retainStart = h.operations.length
  const retained = await diff([{ key, value: Instructions.unavailable }], values)
  const unchanged = await diff([{ key, value: { a: 1, b: 2 } }], values)
  h.record("library", "library", { method: "diff", observed: [{ key, value: { kind: "unavailable" } }], previous: values }, retained)
  h.record("library", "library", { method: "diff", observed: [{ key, value: { kind: "value", value: { a: 1, b: 2 } } }], previous: values }, unchanged)
  h.record("library", "library", { method: "applyHashDelta", values, delta: retained.admission?.delta }, Instructions.applyHashDelta(values, retained.admission.delta))
  h.outcome("retain", JSON.stringify(retained.admission) === '{"delta":{},"blobs":{}}' && JSON.stringify(unchanged.admission) === '{"delta":{},"blobs":{}}', h.ids(retainStart))
  const removedStart = h.operations.length
  const removed = await diff([{ key, value: Instructions.removed }], values)
  const removedValues = Instructions.applyHashDelta(values, removed.admission.delta)
  const list = Instructions.combine([source(key, Instructions.removed), source(other, "second")])
  const renderedRemoved = Instructions.renderUpdate(list, { [key]: { a: 1, b: 2 } }, { [key]: Option.none() })
  h.record("library", "library", { method: "diff", observed: [{ key, value: { kind: "removed" } }], previous: values }, removed)
  h.record("library", "library", { method: "applyHashDelta", values, delta: removed.admission.delta }, removedValues)
  h.record("library", "library", { method: "renderUpdate", previous: { [key]: { a: 1, b: 2 } }, delta: { [key]: { kind: "none" } } }, renderedRemoved)
  h.outcome("removed", removed.admission.delta[key] === "removed" && Object.keys(removedValues).length === 0 && renderedRemoved === `${key}:removed:{"a":1,"b":2}`, h.ids(removedStart))
  const orderStart = h.operations.length
  const hashes = [Instructions.hash({ a: { z: 1, y: 2 }, b: [1, 2] }), Instructions.hash({ b: [1, 2], a: { y: 2, z: 1 } }), Instructions.hash({ a: { z: 1, y: 2 }, b: [2, 1] })]
  const ordered = Instructions.combine([source(other, "B"), source(key, "A")])
  const observed = await Effect.runPromise(Instructions.read(ordered))
  const initialText = Instructions.renderInitial(ordered, { [key]: "A", [other]: "B" })
  const updateText = Instructions.renderUpdate(ordered, { [key]: "A", [other]: "B" }, { [key]: Option.some("C"), [other]: Option.some("D") })
  let duplicate: unknown = null
  try { Instructions.combine([source(key, "A"), source(key, "B")]) } catch (value) { duplicate = error(value as { _tag: string; message: string; key?: string }) }
  h.record("library", "library", { method: "hash", inputs: [{ a: { z: 1, y: 2 }, b: [1, 2] }, { b: [1, 2], a: { y: 2, z: 1 } }, { a: { z: 1, y: 2 }, b: [2, 1] }] }, hashes)
  h.record("library", "library", { method: "read", keys: [other, key] }, observed.map((item: { key: string; value: unknown }) => ({ key: item.key, value: { kind: "value", value: item.value } })))
  h.record("library", "library", { method: "renderInitial/renderUpdate", keys: [other, key], initial: { [key]: "A", [other]: "B" }, previous: { [key]: "A", [other]: "B" }, delta: { [key]: { kind: "some", value: "C" }, [other]: { kind: "some", value: "D" } } }, { initial: initialText, update: updateText })
  h.record("library", "library", { method: "combine", duplicate: key, empty: Instructions.empty }, duplicate)
  h.outcome("hash-order", hashes.every((value: string) => /^[0-9a-f]{64}$/.test(value)) && hashes[0] === hashes[1] && hashes[0] !== hashes[2] && initialText === `${other}:"B"\n\n${key}:"A"` && updateText === `${other}:"B"->"D"\n\n${key}:"A"->"C"` && JSON.stringify(duplicate) === JSON.stringify({ tag: "Instructions.DuplicateKeyError", message: `Duplicate instruction key: ${key}`, key }) && observed[0].key === other && observed[1].key === key, h.ids(orderStart))
  const recoveryStart = h.operations.length
  const recovered = await diff([{ key, value: "recovered" }], values)
  h.record("library", "library", { method: "diff", observed: [{ key, value: { kind: "value", value: "recovered" } }], previous: values }, recovered)
  h.record("library", "library", { method: "initial diff", observed: [{ key, value: { kind: "value", value: { b: 2, a: 1 } } }] }, initial)
  h.outcome("recovery", recovered.admission.delta[key] === Instructions.hash("recovered") && json(recovered.admission.blobs[Instructions.hash("recovered")]) === "recovered" && initial.admission.delta[key] === hash, h.ids(recoveryStart))
}
