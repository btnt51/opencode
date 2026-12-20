import { Plugin, Rpc } from "@opencode/plugin"

const definition = Rpc.define({
  id: "fixture.agent-context.a09",
  methods: {
    read: { input: {}, output: {} },
    reload: { input: {}, output: {} },
    disposeTransform: { input: {}, output: {} },
  },
  events: {},
})

export default Plugin.define({
  id: "fixture.agent-context.a09",
  async setup(ctx) {
    await ctx.agent.transform((editor) => {
      editor.update("sc-agent", (agent) => {
        agent.description = "SC seeded agent"
      })
    })

    let calls = 0
    const registration = await ctx.agent.transform(() => {
      calls += 1
    })

    await ctx.rpc.register(definition, {
      read: async () => ({
        calls,
        get: await ctx.agent.get({ agentID: "sc-agent" }),
        list: await ctx.agent.list(),
      }),
      reload: async () => {
        const result = await ctx.agent.reload()
        return {
          isUndefined: result === undefined,
          calls,
          get: await ctx.agent.get({ agentID: "sc-agent" }),
          list: await ctx.agent.list(),
        }
      },
      disposeTransform: async () => {
        await registration.dispose()
        return {
          calls,
          get: await ctx.agent.get({ agentID: "sc-agent" }),
          list: await ctx.agent.list(),
        }
      },
    })
  },
})
