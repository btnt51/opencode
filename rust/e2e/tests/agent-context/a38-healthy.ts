import { appendFileSync } from "node:fs"
import { appendFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin"

const definition = Rpc.define({
  id: "fixture.agent-context.a38.healthy",
  methods: {
    read: { input: {}, output: {} },
    reload: { input: {}, output: {} },
    refresh: { input: {}, output: {} },
    calls: { input: {}, output: {} },
    plugins: { input: {}, output: {} },
  },
  events: {},
})

export default Plugin.define({
  id: "fixture.agent-context.a38.healthy",
  async setup(ctx) {
    let calls = 0
    let description = "fixture command"
    const execute = async () => {
      appendFileSync(`${ctx.location.directory}/a38-executed`, "healthy\n")
    }
    await ctx.command.transform((editor) => {
      calls += 1
      editor.add({ name: "dc-command", description, execute })
    })
    await ctx.rpc.register(definition, {
      read: () => ctx.command.list(),
      reload: async () => (await ctx.command.reload()) === undefined,
      refresh: async () => {
        description = "refreshed command"
        calls = 0
        return "ready"
      },
      calls: async () => calls,
      plugins: async () => {
        const result = await ctx.plugin.list()
        return result.data
          .filter((plugin) =>
            plugin.id === "fixture.agent-context.a38.broken" || plugin.id === "fixture.agent-context.a38.healthy"
          )
          .map((plugin) => {
            const state = { id: plugin.id, status: plugin.state.status }
            return plugin.state.status === "failed" ? { ...state, error: plugin.state.error } : state
          })
      },
    })
    return async () => {
      await appendFile(`${ctx.location.directory}/a38-healthy-marker`, "finalized\n")
    }
  },
})
