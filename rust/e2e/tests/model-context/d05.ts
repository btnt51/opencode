import { appendFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin"
import { Provider } from "@opencode/schema/provider"
import { Schema } from "effect"

const id = "fixture.model-context.d05"
const info = Schema.decodeUnknownSync(Provider.Info)
const definition = Rpc.define({
  id,
  methods: {
    baseline: { input: {}, output: {} },
    list: { input: {}, output: {} },
    get: { input: {}, output: {} },
  },
  events: {},
})

export default Plugin.define({
  id,
  async setup(ctx) {
    const baseline = structuredClone(await ctx.provider.list())
    const enabled = Provider.ID.make("d05-enabled")
    const disabled = Provider.ID.make("d05-disabled")
    let calls = 0
    await ctx.provider.transform((editor) => {
      calls += 1
      editor.add({
        info: info({ id: enabled, name: "D05 enabled", activation: "enabled", package: "" }),
        models: [],
      })
      editor.add({
        info: info({ id: disabled, name: "D05 disabled", activation: "disabled", package: "" }),
        models: [],
      })
    })
    await ctx.rpc.register(definition, {
      baseline: async () => baseline,
      list: async () => ({ before: calls, catalog: await ctx.provider.list(), after: calls }),
      get: async () => ({
        before: calls,
        enabled: await ctx.provider.get({ providerID: enabled }),
        afterEnabled: calls,
        disabled: await ctx.provider.get({ providerID: disabled }),
        afterDisabled: calls,
      }),
    })
    return async () => {
      await appendFile(`${ctx.location.directory}/d05-marker`, "finalized\n")
    }
  },
})
