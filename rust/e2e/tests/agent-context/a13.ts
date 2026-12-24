import { Plugin, Rpc } from "@opencode/plugin"

const definition = Rpc.define({
  id: "fixture.agent-context.a13",
  methods: {
    read: { input: {}, output: {} },
    reset: { input: {}, output: {} },
    reload: { input: {}, output: {} },
    disposeB: { input: {}, output: {} },
  },
  events: {},
})

export default Plugin.define({
  id: "fixture.agent-context.a13",
  async setup(ctx) {
    const calls: string[] = []
    await ctx.agent.transform((editor) => {
      editor.update("a13-agent", (agent) => {
        calls.push("A")
        agent.description = "A"
      })
    })
    const b = await ctx.agent.transform((editor) => {
      editor.update("a13-agent", (agent) => {
        calls.push("B")
        agent.description += "B"
      })
    })
    await ctx.agent.transform((editor) => {
      editor.update("a13-agent", (agent) => {
        calls.push("C")
        agent.description += "C"
      })
    })

    const observe = async () => ({
      calls: [...calls],
      get: await ctx.agent.get({ agentID: "a13-agent" }),
      list: await ctx.agent.list(),
    })

    await ctx.rpc.register(definition, {
      read: observe,
      reset: async () => {
        calls.length = 0
        return observe()
      },
      reload: async () => {
        await ctx.agent.reload()
        return observe()
      },
      disposeB: async () => {
        await b.dispose()
        return observe()
      },
    })
  },
})
