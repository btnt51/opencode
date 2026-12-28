import { deepStrictEqual, notStrictEqual, ok, rejects, strictEqual } from "node:assert"
import { appendFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin"
import { Model } from "@opencode/schema/model"
import { Provider } from "@opencode/schema/provider"
import { Schema } from "effect"

const id = "fixture.model-context.d25"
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

function checkLists<T extends { provider: { id: string } }>(
  list: () => readonly T[],
  get: (id: string) => T | undefined,
) {
  const entries = list()
  const second = list()
  const third = list()
  ok(Array.isArray(entries) && Array.isArray(second) && Array.isArray(third))
  notStrictEqual(entries, second)
  notStrictEqual(entries, third)
  notStrictEqual(second, third)
  strictEqual(entries.length, second.length)
  strictEqual(entries.length, third.length)
  strictEqual(second.length, third.length)
  for (const [index, entry] of entries.entries()) {
    strictEqual(entry, second[index])
    strictEqual(entry, third[index])
    strictEqual(second[index], third[index])
    const current = get(entry.provider.id)
    strictEqual(entry, current)
    strictEqual(second[index], current)
    strictEqual(third[index], current)
  }
  return entries
}

export default Plugin.define({
  id,
  async setup(ctx) {
    const location = { directory: ctx.location.directory }
    const initial = await ctx.provider.list()
    deepStrictEqual(initial, { location, data: initial.data })
    ok(Array.isArray(initial.data))
    const baseline = structuredClone(initial)
    const calls: string[] = []
    const x = Provider.ID.make("zz-x")
    const y = Provider.ID.make("aa-y")
    const env = { type: "env", name: "TEST_UNUSED" } as const
    const first = info({
      id: x, name: "X", activation: "enabled", package: "", headers: { "x-fixture": "before" },
    })
    const other = info({ id: y, name: "Y", activation: "enabled", package: "" })
    const model = (provider: typeof x, name: string) => ({ ...Model.Info.default(provider, Model.ID.make(name)), name })
    const models = [model(x, "z"), model(x, "a")]
    const hidden = [model(y, "hidden")]
    const record = (provider: Provider.Info, items: Model.Info[], sourceConnection?: typeof env) => ({
      provider, models: items.map((item) => [item.id, item]), sourceConnection,
    })
    const visibleRecord = record(first, models)
    const hiddenRecord = record(other, hidden, env)
    let original: unknown[] | undefined
    function records(entries: readonly {
      provider: Provider.Info
      models: ReadonlyMap<string, Model.Info>
      sourceConnection?: unknown
    }[]) {
      return entries.map((entry) => ({
        provider: entry.provider, models: [...entry.models], sourceConnection: entry.sourceConnection,
      }))
    }
    const a = await ctx.provider.transform((editor) => {
      calls.push("A")
      const list = () => checkLists(() => editor.list(), (id) => editor.get(id))
      const before = records(list())
      original ??= structuredClone(before)
      deepStrictEqual(before, original)
      strictEqual(editor.get(x), undefined)
      strictEqual(editor.get(y), undefined)
      editor.add({ info: structuredClone(first), models: structuredClone(models) })
      deepStrictEqual(records(list()), [...original, visibleRecord])
      editor.add({ info: structuredClone(other), models: structuredClone(hidden), sourceConnection: { ...env } })
      deepStrictEqual(records(list()), [...original, visibleRecord, hiddenRecord])
    })
    const b = await ctx.provider.transform((editor) => {
      calls.push("B")
      ok(original)
      const list = () => checkLists(() => editor.list(), (id) => editor.get(id))
      const early = list()
      const references = [...early]
      deepStrictEqual(records(early), [...original, visibleRecord, hiddenRecord])
      editor.remove(x)
      const current = list()
      strictEqual(editor.get(x), undefined)
      deepStrictEqual(records(current), [...original, hiddenRecord])
      strictEqual(current.at(-1), references.at(-1))
      strictEqual(early.length, references.length)
      references.forEach((entry, index) => strictEqual(early[index], entry))
      deepStrictEqual(records(early), [...original, visibleRecord, hiddenRecord])
    })
    let active = "ABC"
    const c = await ctx.provider.transform((editor) => {
      calls.push("C")
      ok(original)
      const entries = checkLists(() => editor.list(), (id) => editor.get(id))
      const expected = active === "ABC" ? [hiddenRecord] : [visibleRecord, hiddenRecord]
      deepStrictEqual(records(entries), [...original, ...expected])
      if (active === "ABC") strictEqual(editor.get(x), undefined)
    })
    const byID = (a: { id: string }, b: { id: string }) => a.id.localeCompare(b.id)
    const read = async () => {
      const before = [...calls]
      const visible = active === "AC" || active === "A"
      const list = await ctx.provider.list()
      deepStrictEqual(list, { location, data: list.data })
      ok(Array.isArray(list.data))
      const available = visible ? [...baseline.data, first] : [...baseline.data]
      deepStrictEqual([...list.data].sort(byID), available.sort(byID))
      const lookup = async (providerID: typeof x, expected?: Provider.Info) => {
        if (!expected) {
          await rejects(ctx.provider.get({ providerID }), { message: `Provider not found: ${providerID}` })
          return null
        }
        const result = await ctx.provider.get({ providerID })
        deepStrictEqual(result, { location, data: expected })
        return result
      }
      const current = await lookup(x, visible ? first : undefined)
      const second = await lookup(y, active ? other : undefined)
      return { list, before, x: current, y: second, after: [...calls] }
    }
    await read()
    await ctx.rpc.register(definition, {
      baseline: async () => baseline,
      calls: async () => [...calls],
      read,
      reload: async () => {
        const before = [...calls]
        const result = await ctx.provider.reload()
        return { before, isUndefined: result === undefined, after: [...calls] }
      },
      disposeB: async () => {
        const before = [...calls]
        active = "AC"
        await b.dispose()
        return { before, after: [...calls] }
      },
      disposeC: async () => {
        const before = [...calls]
        active = "A"
        await c.dispose()
        return { before, after: [...calls] }
      },
      disposeA: async () => {
        const before = [...calls]
        await a.dispose()
        active = ""
        return { before, after: [...calls] }
      },
    })
    return async () => {
      await appendFile(`${location.directory}/d25-marker`, "finalized\n")
    }
  },
})
