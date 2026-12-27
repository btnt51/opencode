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

function snapshot(agents: readonly { id: unknown; mode?: string; description?: string; hidden?: boolean }[]) {
  return {
    array: Array.isArray(agents),
    entries: agents
      .filter((agent) => agent.id === "a25-z-x" || agent.id === "a25-m-y" || agent.id === "a25-a-z")
      .map((agent) => ({ id: agent.id, mode: agent.mode, description: agent.description, hidden: agent.hidden })),
  }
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
        agent.hidden = false
        agent.description = "A25 original x"
      })
      editor.update("a25-m-y", (agent) => {
        agent.mode = "primary"
        agent.hidden = false
        agent.description = "A25 default y"
      })
      editor.update("a25-a-z", (agent) => {
        agent.mode = "primary"
        agent.hidden = false
        agent.description = "A25 lexical first z"
      })
      const inserted = snapshot(editor.list())
      editor.default("a25-m-y")
      calls.push({ name: "A", array, inserted, after: snapshot(editor.list()) })
    })

    const read = async () => ({
      calls: [...calls],
      list: await ctx.agent.list(),
      y: await ctx.agent.get({ agentID: "a25-m-y" }),
      z: await ctx.agent.get({ agentID: "a25-a-z" }),
      x: await ctx.agent.get({ agentID: "a25-z-x" }).then(
        (response) => ({ present: true, response }),
        (error: unknown) => ({ present: false, error: error instanceof Error ? error.message : String(error) }),
      ),
    })

    await ctx.rpc.register(definition, {
      read,
      registerB: async () => {
        calls.length = 0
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
        calls.length = 0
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
