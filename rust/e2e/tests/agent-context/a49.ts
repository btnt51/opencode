import { appendFileSync } from "node:fs"
import { appendFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin"

const definition = Rpc.define({
  id: "fixture.agent-context.a49",
  methods: {
    baseline: { input: {}, output: {} },
    read: { input: {}, output: {} },
    checks: { input: {}, output: {} },
    reload: { input: {}, output: {} },
    disposeB: { input: {}, output: {} },
    disposeA: { input: {}, output: {} },
  },
  events: {},
})

export default Plugin.define({
  id: "fixture.agent-context.a49",
  async setup(ctx) {
    const baseline = await ctx.command.list()
    const calls: string[] = []
    const checks: boolean[] = []
    const contents = (map: unknown, description: string) =>
      map instanceof Map && map.get("a49-x")?.description === description && map.get("a49-y")?.description === "other"
    const execute = async () => {
      appendFileSync(`${ctx.location.directory}/a49-executed`, "executed\n")
    }
    const a = await ctx.command.transform((editor) => {
      calls.push("A")
      const x: unknown = editor.add({ name: "a49-x", description: "first", execute })
      checks.push(x instanceof Map && x.has("a49-x"))
      const y: unknown = editor.add({ name: "a49-y", description: "other", execute })
      checks.push(y instanceof Map && y.has("a49-y"))
      checks.push(x === y, contents(y, "first"))
    })
    const b = await ctx.command.transform((editor) => {
      calls.push("B")
      const replacement: unknown = editor.add({ name: "a49-x", description: "second", execute })
      checks.push(replacement instanceof Map && replacement.has("a49-x"))
      checks.push(contents(replacement, "second"))
    })
    await ctx.rpc.register(definition, {
      baseline: async () => baseline,
      read: () => ctx.command.list(),
      checks: async () => [...checks],
      reload: async () => {
        calls.length = 0
        const start = checks.length
        const result = await ctx.command.reload()
        return { isUndefined: result === undefined, calls: [...calls], checks: checks.slice(start) }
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
      await appendFile(`${ctx.location.directory}/a49-marker`, "finalized\n")
    }
  },
})
