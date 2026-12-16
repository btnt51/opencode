import { appendFile } from "node:fs/promises"
import { Plugin } from "@opencode/plugin/effect"
import { Effect } from "effect"

const sharedValue = { text: "ключ", items: [1, true, null], nested: { ok: false } }
const state = (value) => value === undefined ? { present: false } : { present: true, value }
const markerPath = "/sandbox/markers/storage.jsonl"

export default Plugin.define({
  id: "fixture.storage.shared",
  effect(ctx) {
    return Effect.gen(function* () {
      const sharedBefore = yield* ctx.storage.get("shared")
      const missingBefore = yield* ctx.storage.get("missing")
      const objectValue = { text: "ключ", items: [1, true, null], nested: { ok: false } }
      const objectSet = yield* ctx.storage.set("probe", objectValue)
      const afterObject = yield* ctx.storage.get("probe")
      const nullSet = yield* ctx.storage.set("probe", null)
      const afterNull = yield* ctx.storage.get("probe")
      const removeResult = yield* ctx.storage.remove("probe")
      const afterRemove = yield* ctx.storage.get("probe")
      const sharedSet = yield* ctx.storage.set("shared", sharedValue)
      const marker = {
        id: "fixture.storage.shared",
        sharedBefore: state(sharedBefore),
        missingBefore: state(missingBefore),
        afterObject: state(afterObject),
        afterNull: state(afterNull),
        afterRemove: state(afterRemove),
        objectSetVoid: objectSet === undefined,
        nullSetVoid: nullSet === undefined,
        removeVoid: removeResult === undefined,
        sharedSetVoid: sharedSet === undefined,
      }
      yield* Effect.promise(() => appendFile(markerPath, JSON.stringify(marker) + "\n"))
    })
  },
})
