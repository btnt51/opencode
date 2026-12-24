import { appendFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin"

const definition = Rpc.define({
  id: "fixture.agent-context.a14.healthy",
  methods: {
    read: { input: {}, output: {} },
    reload: { input: {}, output: {} },
    plugins: { input: {}, output: {} },
    missing: { input: {}, output: {} },
  },
  events: {},
})

export default Plugin.define({
  id: "fixture.agent-context.a14.healthy",
  async setup(ctx) {
    await ctx.agent.transform((editor) => {
      editor.update("a14-healthy-agent", (agent) => {
        agent.description = "A14 healthy agent"
      })
    })
    await ctx.rpc.register(definition, {
      read: async () => ({
        agent: await ctx.agent.get({ agentID: "a14-healthy-agent" }),
        list: await ctx.agent.list(),
      }),
      reload: async () => ({ voidResult: (await ctx.agent.reload()) === undefined }),
      plugins: async () => {
        const result = await ctx.plugin.list()
        return result.data
          .filter((plugin) => plugin.id === "fixture.agent-context.a14.broken")
          .map((plugin) => ({
            id: plugin.id,
            status: plugin.state.status,
            error: plugin.state.status === "failed" ? plugin.state.error ?? "" : "",
            ref: plugin.state.status === "failed" ? plugin.state.ref ?? "" : "",
          }))
      },
      missing: async () => {
        const errors = await Promise.all(
          ["a14-broken-agent", "a14-partial-agent"].map(async (agentID) => {
            try {
              await ctx.agent.get({ agentID })
              return false
            } catch {
              return true
            }
          }),
        )
        return { missing: errors, list: await ctx.agent.list() }
      },
    })
    return async () => {
      await appendFile(`${ctx.location.directory}/a14-healthy-marker`, "finalized\n")
    }
  },
})
