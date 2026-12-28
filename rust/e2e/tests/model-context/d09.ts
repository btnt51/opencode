import { appendFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin"

const id = "fixture.model-context.d09"
const definition = Rpc.define({
  id,
  methods: {
    baseline: { input: {}, output: {} },
    read: { input: {}, output: {} },
    reload: { input: {}, output: {} },
    disposeA: { input: {}, output: {} },
    disposeB: { input: {}, output: {} },
  },
  events: {},
})

export default Plugin.define({
  id,
  async setup(ctx) {
    const baseline = structuredClone(await ctx.provider.list())
    const calls: string[] = []
    const a = await ctx.provider.transform(() => {
      calls.push("A")
    })
    const b = await ctx.provider.transform(() => {
      calls.push("B")
    })
    await ctx.rpc.register(definition, {
      baseline: async () => baseline,
      read: async () => ({ before: [...calls], list: await ctx.provider.list(), after: [...calls] }),
      reload: async () => {
        const before = [...calls]
        const result = await ctx.provider.reload()
        return { before, isUndefined: result === undefined, after: [...calls] }
      },
      disposeA: async () => {
        const before = [...calls]
        await a.dispose()
        return { before, after: [...calls] }
      },
      disposeB: async () => {
        const before = [...calls]
        await b.dispose()
        return { before, after: [...calls] }
      },
    })
    return async () => {
      await appendFile(`${ctx.location.directory}/d09-marker`, "finalized\n")
    }
  },
})
