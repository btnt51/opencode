import { deepStrictEqual, ok, strictEqual } from "node:assert"
import { appendFileSync, writeFileSync } from "node:fs"
import { appendFile } from "node:fs/promises"
import { serialize } from "node:v8"
import { Plugin, Rpc } from "@opencode/plugin"
import { Model } from "@opencode/schema/model"
import { Provider } from "@opencode/schema/provider"
import { Schema } from "effect"

const id = "fixture.model-context.d18.broken"
const info = Schema.decodeUnknownSync(Provider.Info)
const definition = Rpc.define({
  id,
  methods: {
    baseline: { input: {}, output: {} },
    ping: { input: {}, output: {} },
    arm: { input: {}, output: {} },
  },
  events: {},
})

export default Plugin.define({
  id,
  async setup(ctx) {
    const location = { directory: ctx.location.directory }
    const prefix = `${location.directory}/d18-broken`
    const initial = await ctx.provider.list()
    deepStrictEqual(initial, { location, data: initial.data })
    ok(Array.isArray(initial.data))
    const baseline = structuredClone(initial)
    writeFileSync(`${location.directory}/d18-baseline`, serialize(baseline.data))
    const prior = info({ id: "d18-broken", name: "D18 broken", activation: "enabled", package: "" })
    const partial = info({ id: "d18-partial", name: "D18 partial", activation: "enabled", package: "" })
    let armed = false
    const calls = { first: 0, second: 0 }
    await ctx.provider.transform((editor) => {
      if (armed) appendFileSync(`${prefix}-journal`, "first\n")
      calls.first += 1
      strictEqual(editor.add({ info: { ...prior }, models: [] }), undefined)
    })
    await ctx.provider.transform((editor) => {
      if (armed) appendFileSync(`${prefix}-journal`, "second\n")
      calls.second += 1
      deepStrictEqual(editor.get(prior.id)?.provider, prior)
      if (!armed) return
      const first = Model.Info.default(prior.id, Model.ID.make("d18-first"))
      const second = Model.Info.default(partial.id, Model.ID.make("d18-second"))
      const models = [structuredClone(first), structuredClone(second)]
      strictEqual(editor.add({ info: { ...partial }, models }), undefined)
      deepStrictEqual(models, [first, second])
      const observed = editor.get(partial.id)
      ok(observed)
      deepStrictEqual(observed.provider, partial)
      strictEqual(editor.list().find((entry) => entry.provider.id === partial.id), observed)
      deepStrictEqual([...observed.models], [
        [first.id, { ...first, providerID: partial.id }],
        [second.id, second],
      ])
      const trace = {
        ...calls,
        partial: observed.provider,
        models: [...observed.models].map(([key, model]) => [key, model.id, model.providerID]),
      }
      appendFileSync(`${prefix}-trace`, JSON.stringify(trace) + "\n")
      throw new Error("D18 add failure")
    })
    await ctx.rpc.register(definition, {
      baseline: async () => baseline,
      ping: async () => ({ ...calls }),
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
