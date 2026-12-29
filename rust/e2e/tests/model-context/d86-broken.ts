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
    const z = Model.ID.make("z")
    const i = Model.ID.make("i")
    const first = { providerID: x, modelID: z }
    const second = { providerID: w, modelID: z }
    await ctx.model.transform((editor) => {
      if (armed) appendFileSync(`${prefix}-starts`, "A\n")
      if (!editor.get(x, z)) return
      strictEqual(editor.default.get(), undefined)
      strictEqual(editor.default.get(), undefined)
      strictEqual(editor.default.set(x, z), undefined)
      deepStrictEqual(editor.default.get(), first)
      strictEqual(editor.default.set(x, z), undefined)
      deepStrictEqual(editor.default.get(), first)
    })
    await ctx.model.transform((editor) => {
      if (armed) appendFileSync(`${prefix}-starts`, "B\n")
      if (!editor.get(x, z)) return
      const prior = editor.default.get()
      deepStrictEqual(prior, first)
      strictEqual(editor.default.set(w, z), undefined)
      const replaced = editor.default.get()
      deepStrictEqual(replaced, second)
      strictEqual(editor.default.set(w, z), undefined)
      deepStrictEqual(editor.default.get(), second)
      deepStrictEqual(prior, first)
      calls += 1
      if (!armed) return
      strictEqual(editor.default.set(x, i), undefined)
      const observed = editor.default.get()
      deepStrictEqual(observed, { providerID: x, modelID: i })
      deepStrictEqual(editor.default.get(), { providerID: x, modelID: i })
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
