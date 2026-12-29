import { deepStrictEqual, strictEqual } from "node:assert"
import { appendFileSync } from "node:fs"
import { appendFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin"
import { Model } from "@opencode/schema/model"
import { Provider } from "@opencode/schema/provider"

const id = "fixture.model-context.d86.broken"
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
    const prefix = `${ctx.location.directory}/d86-broken`
    let armed = false
    let calls = 0
    const x = Provider.ID.make("fixture-d86")
    const w = Provider.ID.make("fixture-d86-w")
    const z = { ...Model.Info.default(x, Model.ID.make("z")), name: "z", type: "chat", time: { released: 20 } }
    const i = { ...Model.Info.default(x, Model.ID.make("i")), name: "i", type: "image" }
    const d = { ...Model.Info.default(x, Model.ID.make("d")), name: "d", type: "chat", enabled: false }
    const wz = { ...Model.Info.default(w, z.id), name: "W-z", type: "chat", time: { released: 10 } }
    const f = { ...Model.Info.default(x, Model.ID.make("f")), name: "f", type: "chat", time: { released: 30 } }
    const models = [z, i, d, f]
    const first = { providerID: x, modelID: z.id }
    const second = { providerID: w, modelID: wz.id }
    function setTwice(editor: Parameters<Parameters<typeof ctx.model.transform>[0]>[0], pair: typeof first) {
      deepStrictEqual(editor.list(), [...models, wz])
      for (let attempt = 0; attempt < 2; attempt++) {
        strictEqual(editor.default.set(pair.providerID, pair.modelID), undefined)
        deepStrictEqual(editor.default.get(), pair)
        deepStrictEqual(editor.list(), [...models, wz])
      }
    }
    await ctx.model.transform((editor) => {
      if (armed) appendFileSync(`${prefix}-starts`, "A\n")
      if (!editor.get(x, z.id)) return
      strictEqual(editor.default.get(), undefined)
      strictEqual(editor.default.get(), undefined)
      setTwice(editor, first)
    })
    await ctx.model.transform((editor) => {
      if (armed) appendFileSync(`${prefix}-starts`, "B\n")
      if (!editor.get(x, z.id)) return
      const prior = editor.default.get()
      deepStrictEqual(prior, first)
      setTwice(editor, second)
      const replaced = editor.default.get()
      deepStrictEqual(replaced, second)
      deepStrictEqual(prior, first)
      calls += 1
      if (!armed) return
      setTwice(editor, { providerID: x, modelID: i.id })
      const observed = editor.default.get()
      deepStrictEqual(observed, { providerID: x, modelID: i.id })
      deepStrictEqual(replaced, second)
      deepStrictEqual(prior, first)
      appendFileSync(`${prefix}-trace`, JSON.stringify(observed) + "\n")
      throw new Error("D86 model transform failure")
    })
    await ctx.rpc.register(definition, {
      ping: async () => {
        appendFileSync(`${prefix}-pings`, "ping\n")
        return calls
      },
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
