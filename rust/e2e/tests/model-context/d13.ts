import { deepStrictEqual, ok, rejects, strictEqual } from "node:assert"
import { appendFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin"
import { Provider } from "@opencode/schema/provider"
import { Schema } from "effect"

const id = "fixture.model-context.d13"
const info = Schema.decodeUnknownSync(Provider.Info)
const definition = Rpc.define({
  id,
  methods: {
    baseline: { input: {}, output: {} },
    calls: { input: {}, output: {} },
    read: { input: {}, output: {} },
    reload: { input: {}, output: {} },
    disposeB: { input: {}, output: {} },
    disposeC: { input: {}, output: {} },
    disposeA: { input: {}, output: {} },
  },
  events: {},
})

export default Plugin.define({
  id,
  async setup(ctx) {
    const location = { directory: ctx.location.directory }
    const initial = await ctx.provider.list()
    deepStrictEqual(initial, { location, data: initial.data })
    ok(Array.isArray(initial.data))
    const baseline = structuredClone(initial)
    const x = info({ id: "d13-x", name: "A", activation: "enabled", package: "" })
    const calls: string[] = []
    const a = await ctx.provider.transform((editor) => {
      calls.push("A")
      editor.add({ info: { ...x }, models: [] })
      deepStrictEqual(editor.get(x.id)?.provider, x)
    })
    const b = await ctx.provider.transform((editor) => {
      calls.push("B")
      deepStrictEqual(editor.get(x.id)?.provider, x)
      const result = editor.update(x.id, (provider) => {
        deepStrictEqual({ ...provider }, x)
        provider.name += "B"
      })
      strictEqual(result, undefined)
      deepStrictEqual(editor.get(x.id)?.provider, { ...x, name: "AB" })
    })
    let name = "ABC"
    const c = await ctx.provider.transform((editor) => {
      calls.push("C")
      const prior = { ...x, name: name === "ABC" ? "AB" : "A" }
      deepStrictEqual(editor.get(x.id)?.provider, prior)
      const result = editor.update(x.id, (provider) => {
        deepStrictEqual({ ...provider }, prior)
        provider.name += "C"
      })
      strictEqual(result, undefined)
      deepStrictEqual(editor.get(x.id)?.provider, { ...x, name })
    })
    const byID = (a: { id: string }, b: { id: string }) => a.id.localeCompare(b.id)
    await ctx.rpc.register(definition, {
      baseline: async () => baseline,
      calls: async () => [...calls],
      read: async () => {
        const before = [...calls]
        const list = await ctx.provider.list()
        deepStrictEqual(list, { location, data: list.data })
        ok(Array.isArray(list.data))
        const entries = [...baseline.data]
        if (name) entries.push({ ...x, name })
        deepStrictEqual([...list.data].sort(byID), entries.sort(byID))
        deepStrictEqual(calls, before)
        if (!name) {
          await rejects(ctx.provider.get({ providerID: x.id }), { message: "Provider not found: d13-x" })
          return { before, list, get: null, after: [...calls] }
        }
        const get = await ctx.provider.get({ providerID: x.id })
        deepStrictEqual(get, { location, data: { ...x, name } })
        return { before, list, get, after: [...calls] }
      },
      reload: async () => {
        const before = [...calls]
        const result = await ctx.provider.reload()
        return { before, isUndefined: result === undefined, after: [...calls] }
      },
      disposeB: async () => {
        const before = [...calls]
        name = "AC"
        await b.dispose()
        return { before, after: [...calls] }
      },
      disposeC: async () => {
        const before = [...calls]
        name = "A"
        await c.dispose()
        return { before, after: [...calls] }
      },
      disposeA: async () => {
        const before = [...calls]
        name = ""
        await a.dispose()
        return { before, after: [...calls] }
      },
    })
    return async () => {
      await appendFile(`${ctx.location.directory}/d13-marker`, "finalized\n")
    }
  },
})
