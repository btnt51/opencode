import { appendFileSync } from "node:fs"
import { appendFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin"

const definition = Rpc.define({
  id: "fixture.agent-context.a41",
  methods: {
    baseline: { input: {}, output: {} },
    read: { input: {}, output: {} },
    calls: { input: {}, output: {} },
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
    let revision = 0
    const description = (text: string) => revision === 0 ? text : `${text} v${revision}`
    const execute = async () => {
      appendFileSync(`${ctx.location.directory}/a41-executed`, "executed\n")
    }
    const a = await ctx.command.transform((editor) => {
      calls.push("A")
      editor.add({ name: "dc-command", description: description("fixture command"), execute })
    })
    const b = await ctx.command.transform((editor) => {
      calls.push("B")
      editor.add({ name: "dc-b", description: description("second command"), execute })
    })

    await ctx.rpc.register(definition, {
      baseline: async () => baseline,
      read: () => ctx.command.list(),
      calls: async () => [...calls],
      reload: async () => {
        revision += 1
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
