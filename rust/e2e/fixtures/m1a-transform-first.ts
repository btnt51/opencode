import { Plugin, Rpc } from "@opencode/plugin"

let registration: { dispose(): Promise<void> | void } | undefined
const definition = Rpc.define({
  id: "fixture.transform.first",
  methods: {
    dispose: { input: {}, output: {} },
    reload: { input: {}, output: {} },
  },
  events: {},
})

export default Plugin.define({
  id: "fixture.transform.first",
  async setup(ctx) {
    await ctx.agent.transform((editor) => {
      editor.update("fixture.agent", (agent) => { agent.description = "seed" })
    })
    registration = await ctx.agent.transform((editor) => {
      editor.update("fixture.agent", (agent) => { agent.description = `${agent.description ?? ""}|first` })
    })
    await ctx.rpc.register(definition, {
      dispose: async () => {
        await registration?.dispose()
        return { ok: true }
      },
      reload: async () => {
        await ctx.agent.reload()
        return { ok: true }
      },
    })
  },
})
