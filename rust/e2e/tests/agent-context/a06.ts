import { Plugin, Rpc } from "@opencode/plugin"

const definition = Rpc.define({
  id: "fixture.agent-context.a06",
  methods: {
    read: { input: {}, output: {} },
  },
  events: {},
})

export default Plugin.define({
  id: "fixture.agent-context.a06",
  async setup(ctx) {
    await ctx.agent.transform((editor) => {
      editor.update("sc-agent", (agent) => {
        agent.description = "SC seeded agent"
      })
    })
    await ctx.rpc.register(definition, {
      read: async () => {
        let missing = ""
        try {
          await ctx.agent.get({ agentID: "sc-missing-agent" })
        } catch (error) {
          missing = error instanceof Error ? error.message : String(error)
        }
        const list = await ctx.agent.list()
        const get = await ctx.agent.get({ agentID: "sc-agent" })
        return { missing, list, get }
      },
    })
  },
})
