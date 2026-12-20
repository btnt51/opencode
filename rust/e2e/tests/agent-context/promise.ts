import { Plugin, Rpc } from "@opencode/plugin"

const definition = Rpc.define({
  id: "fixture.agent-context.a01",
  methods: {
    read: { input: {}, output: {} },
  },
  events: {},
})

export default Plugin.define({
  id: "fixture.agent-context.a01",
  async setup(ctx) {
    await ctx.agent.transform((editor) => {
      editor.update("sc-agent", (agent) => {
        agent.description = "SC seeded agent"
      })
    })
    await ctx.rpc.register(definition, {
      read: async () => ({
        get: await ctx.agent.get({ agentID: "sc-agent" }),
        list: await ctx.agent.list(),
      }),
    })
  },
})
