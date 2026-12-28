import { deepStrictEqual, ok } from "node:assert"
import { appendFileSync, writeFileSync } from "node:fs"
import { appendFile } from "node:fs/promises"
import { serialize } from "node:v8"
import { Plugin, Rpc } from "@opencode/plugin"
import { Provider } from "@opencode/schema/provider"
import { Schema } from "effect"

const id = "fixture.model-context.d14.broken"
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
    const prefix = `${location.directory}/d14-broken`
    const initial = await ctx.provider.list()
    deepStrictEqual(initial, { location, data: initial.data })
    ok(Array.isArray(initial.data))
    const baseline = structuredClone(initial)
    writeFileSync(`${location.directory}/d14-baseline`, serialize(baseline.data))
    const prior = info({ id: "d14-broken", name: "D14 broken", activation: "enabled", package: "" })
    const partial = info({ id: "d14-partial", name: "D14 partial", activation: "enabled", package: "" })
    let armed = false
    const calls = { first: 0, second: 0 }
    await ctx.provider.transform((editor) => {
      if (armed) appendFileSync(`${prefix}-journal`, "first\n")
      calls.first += 1
      editor.add({ info: { ...prior }, models: [] })
    })
    await ctx.provider.transform((editor) => {
      if (armed) appendFileSync(`${prefix}-journal`, "second\n")
      calls.second += 1
      deepStrictEqual(editor.get(prior.id)?.provider, prior)
      if (!armed) return
      editor.add({ info: { ...partial }, models: [] })
      const observed = editor.get(partial.id)
      ok(observed)
      deepStrictEqual(observed.provider, partial)
      ok(editor.list().includes(observed))
      appendFileSync(`${prefix}-trace`, JSON.stringify({ ...calls, partial: observed.provider }) + "\n")
      throw new Error("D14 transform failure")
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
