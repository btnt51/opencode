import { appendFile } from "node:fs/promises"
import { Plugin } from "@opencode/plugin"

const sharedValue = { text: "ключ", items: [1, true, null], nested: { ok: false } }
const state = (value) => value === undefined ? { present: false } : { present: true, value }
const markerPath = "/sandbox/markers/storage.jsonl"

export default Plugin.define({
  id: "fixture.storage.shared",
  async setup(ctx) {
    const sharedBefore = await ctx.storage.get("shared")
    const missingBefore = await ctx.storage.get("missing")
    const objectValue = { text: "ключ", items: [1, true, null], nested: { ok: false } }
    const objectSet = await ctx.storage.set("probe", objectValue)
    const afterObject = await ctx.storage.get("probe")
    const nullSet = await ctx.storage.set("probe", null)
    const afterNull = await ctx.storage.get("probe")
    const removeResult = await ctx.storage.remove("probe")
    const afterRemove = await ctx.storage.get("probe")
    const sharedSet = await ctx.storage.set("shared", sharedValue)
    await appendFile(markerPath, JSON.stringify({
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
    }) + "\n")
  },
})
