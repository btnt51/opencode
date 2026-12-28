import { deepStrictEqual } from "node:assert"
import { appendFileSync } from "node:fs"
import { appendFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin"
import { Provider } from "@opencode/schema/provider"
import { Schema } from "effect"

const id = "fixture.model-context.d10.broken"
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
    const prefix = `${ctx.location.directory}/d10-broken`
    const baseline = structuredClone(await ctx.provider.list())
    const prior = info({ id: "d10-broken", name: "D10 broken", activation: "enabled", package: "" })
    const partial = info({ id: "d10-partial", name: "D10 partial", activation: "enabled", package: "" })
    let armed = false
    let calls = 0
    await ctx.provider.transform((editor) => {
      calls += 1
      editor.add({ info: prior, models: [] })
      if (!armed) return
      editor.add({ info: partial, models: [] })
      const observed = editor.get(partial.id)?.provider
      deepStrictEqual(observed, partial)
      appendFileSync(`${prefix}-trace`, JSON.stringify(observed) + "\n")
      throw new Error("D10 transform failure")
    })
    await ctx.rpc.register(definition, {
      baseline: async () => baseline,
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
