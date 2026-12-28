import { strictEqual } from "node:assert"
import { appendFileSync } from "node:fs"
import { appendFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin"

const id = "fixture.model-context.d54.broken"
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
    const prefix = `${ctx.location.directory}/d54-broken`
    let armed = false
    let calls = 0
    await ctx.model.transform((editor) => {
      if (!editor.get("fixture-d54", "z")) return
      calls += 1
      editor.update("fixture-d54", "z", (item) => {
        item.name += armed ? "-partial" : "-prior"
      })
      if (!armed) return
      const observed = editor.get("fixture-d54", "z")?.name
      strictEqual(observed, "z-partial")
      appendFileSync(`${prefix}-trace`, observed + "\n")
      throw new Error("D54 model transform failure")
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
