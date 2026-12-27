import { Plugin, Rpc } from "@opencode/plugin"

const definition = Rpc.define({
  id: "fixture.agent-context.a25",
  methods: {
    read: { input: {}, output: {} },
    registerB: { input: {}, output: {} },
    disposeB: { input: {}, output: {} },
    reload: { input: {}, output: {} },
  },
  events: {},
})

function snapshot(agents: readonly { id: string; mode?: string; description?: string }[]) {
  return agents
    .filter((agent) => agent.id === "a25-z-x" || agent.id === "a25-a-y")
    .map((agent) => ({ id: agent.id, mode: agent.mode, description: agent.description }))
}

export default Plugin.define({
  id: "fixture.agent-context.a25",
  async setup(ctx) {
    const calls: unknown[] = []
    let disposeB: () => Promise<void>
    await ctx.agent.transform((editor) => {
      const array = Array.isArray(editor.list())
      editor.update("a25-z-x", (agent) => {
        agent.mode = "primary"
        agent.description = "A25 original x"
      })
      editor.update("a25-a-y", (agent) => {
        agent.mode = "primary"
        agent.description = "A25 default y"
      })
      editor.default("a25-a-y")
      calls.push({ name: "A", array, after: snapshot(editor.list()) })
    })

    const read = async () => ({
      calls: [...calls],
      list: await ctx.agent.list(),
      y: await ctx.agent.get({ agentID: "a25-a-y" }),
      x: await ctx.agent.get({ agentID: "a25-z-x" }).then(
        (response) => ({ present: true, response }),
        () => ({ present: false }),
      ),
    })

    await ctx.rpc.register(definition, {
      read,
      registerB: async () => {
        const registration = await ctx.agent.transform((editor) => {
          const before = snapshot(editor.list())
          editor.update("a25-z-x", (agent) => {
            agent.description = "A25 updated x"
          })
          const updated = snapshot(editor.list())
          editor.remove("a25-z-x")
          calls.push({ name: "B", before, updated, after: snapshot(editor.list()) })
        })
        disposeB = () => registration.dispose()
        return read()
      },
      disposeB: async () => {
        await disposeB()
        return read()
      },
      reload: async () => {
        calls.length = 0
        await ctx.agent.reload()
        return read()
      },
    })
  },
})
