import { appendFile } from "node:fs/promises"
import { Plugin } from "@opencode/plugin/effect"
import { Effect } from "effect"

const marker = "/sandbox/markers/storage-scan.jsonl"

export default Plugin.define({
  id: "fixture.storage.scan.other",
  effect: (ctx) => Effect.gen(function* () {
    const empty = yield* ctx.storage.scan({ prefix: "" })
    yield* Effect.promise(() => appendFile(marker, JSON.stringify({ phase: "effect-other", empty }) + "\n"))
  }),
})
