import { appendFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin"

const definition = Rpc.define({
  id: "fixture.agent-context.a41",
  methods: {
    baseline: { input: {}, output: {} },
    read: { input: {}, output: {} },
    reload: { input: {}, output: {} },
    disposeB: { input: {}, output: {} },
    disposeA: { input: {}, output: {} },
  },
  events: {},
})

export default Plugin.define({
  id: "fixture.agent-context.a41",
  async setup(ctx) {
    const baseline = await ctx.command.list()
    const calls: string[] = []
    const a = await ctx.command.transform((editor) => {
      calls.push("A")
      editor.add({ name: "dc-command", description: "fixture command", execute: async () => undefined })
    })
    const b = await ctx.command.transform((editor) => {
      calls.push("B")
      editor.add({ name: "dc-b", description: "second command", execute: async () => undefined })
    })

    await ctx.rpc.register(definition, {
      baseline: async () => baseline,
      read: () => ctx.command.list(),
      reload: async () => {
        calls.length = 0
        const result = await ctx.command.reload()
        return { calls: [...calls], isUndefined: result === undefined }
      },
      disposeB: async () => {
        await b.dispose()
        return ctx.command.list()
      },
      disposeA: async () => {
        await a.dispose()
        return ctx.command.list()
      },
    })
    return async () => {
      await appendFile(`${ctx.location.directory}/a41-marker`, "finalized\n")
    }
  },
})
