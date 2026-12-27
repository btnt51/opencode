import { Plugin, Rpc } from "@opencode/plugin"

const created = ["a33-z", "a33-m", "a33-a", "build"] as const
const ids = [...created, "a33-missing"] as const
const definition = Rpc.define({
  id: "fixture.agent-context.a33",
  methods: {
    read: { input: {}, output: {} },
    removeMissing: { input: {}, output: {} },
    registerB: { input: {}, output: {} },
    reload: { input: {}, output: {} },
    disposeB: { input: {}, output: {} },
  },
  events: {},
})

export default Plugin.define({
  id: "fixture.agent-context.a33",
  async setup(ctx) {
    const calls: unknown[] = []
    let disposeB: () => Promise<void>

    // Capture full values immediately, sharing identical records between snapshots.
    const records: string[] = []
    const record = (value: unknown) => {
      if (value === undefined) return null
      const json = JSON.stringify(value)
      const index = records.indexOf(json)
      return index < 0 ? records.push(json) - 1 : index
    }
    const snapshot = (editor: { get(id: string): unknown; list(): readonly unknown[] }) => {
      const entries = ids.map((id) => editor.get(id))
      const list = editor.list()
      return {
        entries: entries.map(record),
        missing: entries.map((entry) => entry === undefined),
        array: Array.isArray(list),
        list: list.map(record),
      }
    }

    await ctx.agent.transform((editor) => {
      const before = snapshot(editor)
      const removed = editor.remove("build")
      const cleared = { returnedUndefined: removed === undefined, state: snapshot(editor) }
      const steps = created.map((id) => {
        const result = editor.update(id, (agent) => {
          agent.mode = "primary"
          agent.hidden = false
          agent.description = `A33 ${id}`
        })
        return { id, returnedUndefined: result === undefined, state: snapshot(editor) }
      })
      editor.default("a33-m")
      calls.push({ name: "A", before, cleared, steps, selected: snapshot(editor) })
    })

    const read = async () => ({
      calls: [...calls],
      records: [...records],
      list: await ctx.agent.list(),
      gets: await Promise.all(ids.map((agentID) => ctx.agent.get({ agentID }).then(
        (response) => ({ response }),
        (error: unknown) => ({ error: error instanceof Error ? error.message : String(error) }),
      ))),
    })

    const registerB = async (targets: readonly string[]) => {
      calls.length = 0
      const registration = await ctx.agent.transform((editor) => {
        const before = snapshot(editor)
        const steps = targets.map((id) => {
          const result = editor.remove(id)
          return { id, returnedUndefined: result === undefined, state: snapshot(editor) }
        })
        calls.push({ name: "B", before, steps })
      })
      disposeB = () => registration.dispose()
      return read()
    }

    await ctx.rpc.register(definition, {
      read,
      removeMissing: () => registerB(["a33-missing"]),
      registerB: () => registerB(["a33-m", "a33-m", "a33-missing"]),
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
    })
  },
})
