import { appendFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin"

const definition = Rpc.define({
  id: "fixture.agent-context.a38.healthy",
  methods: {
    read: { input: {}, output: {} },
    reload: { input: {}, output: {} },
    plugins: { input: {}, output: {} },
  },
  events: {},
})

export default Plugin.define({
  id: "fixture.agent-context.a38.healthy",
  async setup(ctx) {
    await ctx.command.transform((editor) => {
      editor.add({ name: "dc-command", description: "fixture command", execute: async () => undefined })
    })
    await ctx.rpc.register(definition, {
      read: () => ctx.command.list(),
      reload: async () => (await ctx.command.reload()) === undefined,
      plugins: async () => {
        const result = await ctx.plugin.list()
        return result.data
          .filter((plugin) => plugin.id === "fixture.agent-context.a38.broken")
          .map((plugin) => ({
            id: plugin.id,
            status: plugin.state.status,
            error: plugin.state.status === "failed" ? plugin.state.error : undefined,
          }))
      },
    })
    return async () => {
      await appendFile(`${ctx.location.directory}/a38-healthy-marker`, "finalized\n")
    }
  },
})
