import { appendFile } from "node:fs/promises"
import { Plugin } from "@opencode/plugin"

const marker = "/sandbox/markers/storage-restart.jsonl"
const key = "fixture"
const saved = { value: "saved" }

function present(value: unknown) {
  return value === undefined ? { present: false } : { present: true, value }
}

function returnedVoid(value: unknown) {
  return value === undefined ? { returned: "void" } : { returned: "non-void" }
}

export default Plugin.define({
  id: "fixture.storage.restart.promise",
  async setup(ctx) {
    const before = present(await ctx.storage.get(key))
    const setResult = returnedVoid(await ctx.storage.set(key, saved))
    const after = present(await ctx.storage.get(key))
    await appendFile(marker, JSON.stringify({ cycle: "promise", phase: "A", before, setResult, after }) + "\n")
  },
})
