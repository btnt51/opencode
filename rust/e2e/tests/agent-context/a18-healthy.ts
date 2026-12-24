import { appendFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin"

const definition = Rpc.define({
  id: "fixture.agent-context.a18.healthy",
  methods: {
    read: { input: {}, output: {} },
    reload: { input: {}, output: {} },
    plugins: { input: {}, output: {} },
    missing: { input: {}, output: {} },
  },
  events: {},
})

export default Plugin.define({
  id: "fixture.agent-context.a18.healthy",
  async setup(ctx) {
    await ctx.agent.transform((editor) => {
      editor.update("a18-healthy-fallback", (agent) => {
        agent.description = "A18 healthy fallback"
        agent.mode = "primary"
        agent.hidden = false
      })
      editor.update("a18-healthy-target", (agent) => {
        agent.description = "A18 healthy target"
        agent.mode = "primary"
        agent.hidden = false
      })
      editor.default("a18-healthy-fallback")
    })
    await ctx.rpc.register(definition, {
      read: async () => ({
        fallback: await ctx.agent.get({ agentID: "a18-healthy-fallback" }),
        target: await ctx.agent.get({ agentID: "a18-healthy-target" }),
        list: await ctx.agent.list(),
      }),
      reload: async () => ({ voidResult: (await ctx.agent.reload()) === undefined }),
      plugins: async () => {
        const result = await ctx.plugin.list()
        return result.data
          .filter((plugin) => plugin.id === "fixture.agent-context.a18.broken")
          .map((plugin) => ({
            id: plugin.id,
            status: plugin.state.status,
            error: plugin.state.status === "failed" ? plugin.state.error ?? "" : "",
            ref: plugin.state.status === "failed" ? plugin.state.ref ?? "" : "",
          }))
      },
      missing: async () => {
        const results = await Promise.all(
          ["a18-broken-agent", "a18-partial-agent"].map(async (agentID) => {
            try {
              await ctx.agent.get({ agentID })
              return false
            } catch {
              return true
            }
          }),
        )
        return { missing: results, list: await ctx.agent.list() }
      },
    })
    return async () => {
      await appendFile(`${ctx.location.directory}/a18-healthy-marker`, "finalized\n")
    }
  },
})
