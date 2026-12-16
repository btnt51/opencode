import { appendFile } from "node:fs/promises"
import { Plugin } from "@opencode/plugin/effect"
import { Effect } from "effect"

const marker = "/sandbox/markers/storage-restart.jsonl"

function present(value: unknown) {
  return value === undefined ? { present: false } : { present: true, value }
}

export default Plugin.define({
  id: "fixture.storage.restart.effect",
  effect: (ctx) => Effect.gen(function* () {
    const after = present(yield* ctx.storage.get("fixture"))
    yield* Effect.promise(() => appendFile(marker, JSON.stringify({ cycle: "effect", phase: "C", after }) + "\n"))
  }),
})
