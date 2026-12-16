import { appendFile } from "node:fs/promises"
import { Plugin } from "@opencode/plugin/effect"
import { Effect } from "effect"

const marker = "/sandbox/markers/storage-restart.jsonl"
const key = "fixture"

function present(value: unknown) {
  return value === undefined ? { present: false } : { present: true, value }
}

function returnedVoid(value: unknown) {
  return value === undefined ? { returned: "void" } : { returned: "non-void" }
}

export default Plugin.define({
  id: "fixture.storage.restart.effect",
  effect: (ctx) => Effect.gen(function* () {
    const before = present(yield* ctx.storage.get(key))
    const removeResult = returnedVoid(yield* ctx.storage.remove(key))
    const after = present(yield* ctx.storage.get(key))
    yield* Effect.promise(() => appendFile(marker, JSON.stringify({ cycle: "effect", phase: "B", before, removeResult, after }) + "\n"))
  }),
})
