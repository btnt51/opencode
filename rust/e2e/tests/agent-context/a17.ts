import { Plugin, Rpc } from "@opencode/plugin"

const definition = Rpc.define({
  id: "fixture.agent-context.a17",
  methods: {
    read: { input: {}, output: {} },
    registerSecond: { input: {}, output: {} },
    reset: { input: {}, output: {} },
    reload: { input: {}, output: {} },
    disposeSecond: { input: {}, output: {} },
    defaultBuild: { input: {}, output: {} },
  },
  events: {},
})

export default Plugin.define({
  id: "fixture.agent-context.a17",
  async setup(ctx) {
    const calls: string[] = []
    const defaults: boolean[] = []
    let disposeSecond = async () => {}

    await ctx.agent.transform((editor) => {
      editor.update("build", (agent) => {
        agent.description = "A17 build agent"
        agent.mode = "primary"
        agent.hidden = false
      })
      editor.update("a17-first", (agent) => {
        agent.description = "A17 first agent"
        agent.mode = "primary"
        agent.hidden = false
      })
      editor.update("a17-second", (agent) => {
        agent.description = "A17 second agent"
        agent.mode = "primary"
        agent.hidden = false
      })
      calls.push("first")
      defaults.push(editor.default("a17-first") === undefined)
    })

    const read = async () => ({
      calls: [...calls],
      defaults: [...defaults],
      get: await ctx.agent.get({ agentID: "build" }),
      list: await ctx.agent.list(),
    })

    await ctx.rpc.register(definition, {
      read,
      registerSecond: async () => {
        const registration = await ctx.agent.transform((editor) => {
          calls.push("second")
          defaults.push(editor.default("a17-second") === undefined)
        })
        disposeSecond = () => registration.dispose()
        return read()
      },
      reset: async () => {
        calls.length = 0
        return read()
      },
      reload: async () => {
        await ctx.agent.reload()
        return read()
      },
      disposeSecond: async () => {
        await disposeSecond()
        return read()
      },
      defaultBuild: async () => {
        await ctx.agent.transform((editor) => {
          defaults.push(editor.default(undefined) === undefined)
        })
        return read()
      },
    })
  },
})
