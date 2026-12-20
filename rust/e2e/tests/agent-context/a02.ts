import { Plugin, Rpc } from "@opencode/plugin"

const definition = Rpc.define({
  id: "fixture.agent-context.a02",
  methods: { probe: { input: {}, output: {} } },
  events: {},
})

export default Plugin.define({
  id: "fixture.agent-context.a02",
  async setup(ctx) {
    await ctx.agent.transform((editor) => {
      editor.update("sc-agent", (agent) => {
        agent.description = "SC seeded agent"
      })
    })
    await ctx.rpc.register(definition, {
      probe: async () => {
        let error
        try {
          await ctx.agent.get({ agentID: "sc-missing-agent" })
        } catch (caught) {
          error = caught instanceof Error ? caught.message : String(caught)
        }
        return {
          error,
          get: await ctx.agent.get({ agentID: "sc-agent" }),
          list: await ctx.agent.list(),
        }
      },
    })
  },
})
