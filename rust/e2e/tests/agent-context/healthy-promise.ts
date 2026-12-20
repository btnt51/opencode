import { appendFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin"

const definition = Rpc.define({
  id: "fixture.agent-context.a10.healthy",
  methods: {
    read: { input: {}, output: {} },
    healthyRead: { input: {}, output: {} },
    reload: { input: {}, output: {} },
    plugins: { input: {}, output: {} },
  },
  events: {},
})

export default Plugin.define({
  id: "fixture.agent-context.a10.healthy",
  async setup(ctx) {
    await ctx.agent.transform((editor) => {
      editor.update("a10-healthy-agent", (agent) => {
        agent.description = "A10 healthy agent"
      })
    })
    await ctx.rpc.register(definition, {
      read: async () => ({
        broken: await ctx.agent.get({ agentID: "a10-broken-agent" }),
        healthy: await ctx.agent.get({ agentID: "a10-healthy-agent" }),
        list: await ctx.agent.list(),
      }),
      healthyRead: async () => ({
        healthy: await ctx.agent.get({ agentID: "a10-healthy-agent" }),
        list: await ctx.agent.list(),
      }),
      reload: async () => {
        const value = await ctx.agent.reload()
        return { voidResult: value === undefined }
      },
      plugins: async () => {
        const result = await ctx.plugin.list()
        return result.data.filter((plugin) => plugin.id === "fixture.agent-context.a10.broken" || plugin.id === "fixture.agent-context.a10.healthy").map((plugin) => ({
          id: plugin.id,
          status: plugin.state.status,
          error: plugin.state.status === "failed" ? plugin.state.error ?? "" : "",
        }))
      },
    })
    return async () => {
      await appendFile(`${ctx.location.directory}/a10-healthy-marker`, "finalized\n")
    }
  },
})
