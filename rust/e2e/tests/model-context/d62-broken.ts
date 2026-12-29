import { strictEqual } from "node:assert"
import { appendFileSync } from "node:fs"
import { appendFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin"

const id = "fixture.model-context.d62.broken"
const definition = Rpc.define({
  id,
  methods: {
    ping: { input: {}, output: {} },
    arm: { input: {}, output: {} },
  },
  events: {},
})

export default Plugin.define({
  id,
  async setup(ctx) {
    const prefix = `${ctx.location.directory}/d62-broken`
    let armed = false
    let calls = 0
    await ctx.model.transform((editor) => {
      if (armed) appendFileSync(`${prefix}-starts`, "A\n")
      if (!editor.get("fixture-d62", "z")) return
      editor.update("fixture-d62", "z", (item) => {
        strictEqual(item.name, "z")
        item.name = "A"
      })
    })
    await ctx.model.transform((editor) => {
      if (armed) appendFileSync(`${prefix}-starts`, "B\n")
      if (!editor.get("fixture-d62", "z")) return
      calls += 1
      editor.update("fixture-d62", "z", (item) => {
        strictEqual(item.name, "A")
        item.name = armed ? "z-partial" : "B"
      })
      if (!armed) return
      editor.update("fixture-d62", "z", (item) => {
        strictEqual(item.name, "z-partial")
      })
      const observed = editor.get("fixture-d62", "z")?.name
      strictEqual(observed, "z-partial")
      appendFileSync(`${prefix}-trace`, observed + "\n")
      throw new Error("D62 model transform failure")
    })
    await ctx.rpc.register(definition, {
      ping: async () => calls,
      arm: async () => {
        armed = true
        return armed
      },
    })
    return async () => {
      await appendFile(`${prefix}-marker`, "finalized\n")
    }
  },
})
