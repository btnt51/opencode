import { appendFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin"
import { Provider } from "@opencode/schema/provider"
import { Schema } from "effect"

const id = "fixture.model-context.d10.healthy"
const info = Schema.decodeUnknownSync(Provider.Info)
const definition = Rpc.define({
  id,
  methods: {
    ping: { input: {}, output: {} },
    reload: { input: {}, output: {} },
    read: { input: {}, output: {} },
    status: { input: {}, output: {} },
  },
  events: {},
})

export default Plugin.define({
  id,
  async setup(ctx) {
    const enabled = Provider.ID.make("d10-enabled")
    const disabled = Provider.ID.make("d10-disabled")
    let calls = 0
    await ctx.provider.transform((editor) => {
      calls += 1
      editor.add({
        info: info({ id: enabled, name: "D10 enabled", activation: "enabled", package: "" }),
        models: [],
      })
      editor.add({
        info: info({ id: disabled, name: "D10 disabled", activation: "disabled", package: "" }),
        models: [],
      })
    })
    await ctx.rpc.register(definition, {
      ping: async () => calls,
      reload: async () => {
        const before = calls
        await ctx.provider.reload()
        return { before, after: calls, list: await ctx.provider.list(), afterList: calls }
      },
      read: async () => ({
        before: calls,
        list: await ctx.provider.list(),
        afterList: calls,
        enabled: await ctx.provider.get({ providerID: enabled }),
        afterEnabled: calls,
        disabled: await ctx.provider.get({ providerID: disabled }),
        afterDisabled: calls,
      }),
      status: async () => {
        const plugins = await ctx.plugin.list()
        const state = plugins.data.find((plugin) => plugin.id === "fixture.model-context.d10.broken")?.state
        return {
          status: state?.status ?? "",
          error: state?.status === "failed" ? state.error ?? "" : "",
        }
      },
    })
    return async () => {
      await appendFile(`${ctx.location.directory}/d10-healthy-marker`, "finalized\n")
    }
  },
})
