import { deepStrictEqual, strictEqual } from "node:assert"
import { appendFileSync } from "node:fs"
import { appendFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin"
import { Model } from "@opencode/schema/model"
import { Provider } from "@opencode/schema/provider"

const id = "fixture.model-context.d66.broken"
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
    const prefix = `${ctx.location.directory}/d66-broken`
    let armed = false
    let calls = 0
    const x = Provider.ID.make("fixture-d66")
    const z = { ...Model.Info.default(x, Model.ID.make("z")), name: "z", type: "chat" }
    const i = { ...Model.Info.default(x, Model.ID.make("i")), name: "i", type: "image" }
    const d = { ...Model.Info.default(x, Model.ID.make("d")), name: "d", type: "chat", enabled: false }
    const y = Provider.ID.make("fixture-d66-unavailable")
    const models = [z, i, d]
    await ctx.model.transform((editor) => {
      const item = editor.get(x, z.id)
      if (!item) return
      for (const expected of models) {
        const found = editor.get(x, expected.id)
        deepStrictEqual(found, expected)
        strictEqual(editor.get(x, expected.id), found)
        strictEqual(editor.list(x).find((model) => model.id === expected.id), found)
      }
      for (const providerID of [y, "unknown"]) {
        strictEqual(editor.get(providerID, z.id), undefined)
        strictEqual(editor.get(providerID, z.id), undefined)
        deepStrictEqual(editor.list(providerID), [])
      }
      strictEqual(editor.get(x, "missing"), undefined)
      strictEqual(editor.get(x, "missing"), undefined)
      strictEqual(editor.list().length, models.length)
      item.name = "A"
      deepStrictEqual(editor.get(x, z.id), { ...z, name: "A" })
    })
    await ctx.model.transform((editor) => {
      const item = editor.get(x, z.id)
      if (!item) return
      deepStrictEqual(item, { ...z, name: "A" })
      item.name = "B"
      deepStrictEqual(editor.get(x, z.id), { ...z, name: "B" })
      calls += 1
      if (!armed) return
      item.name = "z-partial"
      editor.remove(x, i.id)
      strictEqual(editor.get(x, i.id), undefined)
      const observed = editor.get("fixture-d66", "z")?.name
      strictEqual(observed, "z-partial")
      appendFileSync(`${prefix}-trace`, observed + "\n")
      throw new Error("D66 model transform failure")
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
