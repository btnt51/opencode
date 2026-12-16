import { appendFile } from "node:fs/promises"
import { Plugin } from "@opencode/plugin"

const marker = "/sandbox/markers/storage-restart.jsonl"

function present(value: unknown) {
  return value === undefined ? { present: false } : { present: true, value }
}

export default Plugin.define({
  id: "fixture.storage.restart.promise",
  async setup(ctx) {
    const after = present(await ctx.storage.get("fixture"))
    await appendFile(marker, JSON.stringify({ cycle: "promise", phase: "C", after }) + "\n")
  },
})
