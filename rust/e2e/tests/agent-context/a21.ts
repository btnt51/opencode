import { Plugin, Rpc } from "@opencode/plugin"

const definition = Rpc.define({
  id: "fixture.agent-context.a21",
  methods: {
    read: { input: {}, output: {} },
    registerB: { input: {}, output: {} },
    reload: { input: {}, output: {} },
    disposeB: { input: {}, output: {} },
    remove: { input: {}, output: {} },
  },
  events: {},
})

function snapshot(agent: { id: unknown; mode?: string; description?: string } | undefined) {
  return { id: agent?.id, mode: agent?.mode, description: agent?.description }
}

export default Plugin.define({
  id: "fixture.agent-context.a21",
  async setup(ctx) {
    const id = "a21-agent"
    const calls: unknown[] = []
    let disposeB: () => Promise<void>
    await ctx.agent.transform((editor) => {
      const missing = editor.get(id) === undefined
      editor.update(id, (agent) => {
        agent.mode = "primary"
        agent.description = "A"
      })
      calls.push({ name: "A", missing, after: snapshot(editor.get(id)) })
    })

    const read = async () => ({
      calls: [...calls],
      get: await ctx.agent.get({ agentID: id }),
      list: await ctx.agent.list(),
    })

    await ctx.rpc.register(definition, {
      read,
      registerB: async () => {
        calls.length = 0
        const registrationB = await ctx.agent.transform((editor) => {
          const before = snapshot(editor.get(id))
          editor.update(id, (agent) => {
            agent.description = "B"
          })
          calls.push({ name: "B", before, after: snapshot(editor.get(id)) })
        })
        disposeB = () => registrationB.dispose()
        return read()
      },
      reload: async () => {
        calls.length = 0
        await ctx.agent.reload()
        return read()
      },
      disposeB: async () => {
        calls.length = 0
        await disposeB()
        return read()
      },
      remove: async () => {
        const removals: unknown[] = []
        await ctx.agent.transform((editor) => {
          const before = snapshot(editor.get(id))
          editor.remove(id)
          removals.push({ before, missing: editor.get(id) === undefined })
        })
        const error = await ctx.agent.get({ agentID: id }).then(
          () => null,
          (reason: unknown) => reason instanceof Error ? reason.message : String(reason),
        )
        return { removals, error, list: await ctx.agent.list() }
      },
    })
  },
})
