import { deepStrictEqual, ok, rejects, strictEqual } from "node:assert"
import { appendFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin"
import { Model } from "@opencode/schema/model"
import { Provider } from "@opencode/schema/provider"
import { Schema } from "effect"

const id = "fixture.model-context.d45"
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
    const calls: string[] = []
    const x = Provider.ID.make("zz-x")
    const y = Provider.ID.make("aa-y")
    const z = Provider.ID.make("mm-z")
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
    const changedRecord = record(first, [model(x, "a")])
    const clearedRecord = record(other, [], env)
    type Entry = {
      provider: Provider.Info
      models: ReadonlyMap<string, Model.Info>
      sourceConnection?: unknown
    }
    const records = (entries: readonly Entry[]) => entries.map((entry) => ({
      provider: entry.provider, models: [...entry.models], sourceConnection: entry.sourceConnection,
    }))
    let original: ReturnType<typeof records> | undefined
    function check(
      editor: { list(): readonly Entry[], get(id: string): Entry | undefined },
      expected: (typeof visibleRecord)[],
      references: readonly Entry[],
    ) {
      ok(original)
      const entries = [...editor.list()]
      strictEqual(entries.length, original.length + expected.length)
      references.forEach((entry, index) => strictEqual(entries[index], entry))
      entries.forEach((entry) => strictEqual(editor.get(entry.provider.id), entry))
      deepStrictEqual(records(entries.slice(original.length)), expected)
      for (const id of [x, y, z]) {
        if (!expected.some((entry) => entry.provider.id === id)) strictEqual(editor.get(id), undefined)
      }
      return entries
    }
    function checkOriginal(entries: readonly Entry[]) {
      ok(original)
      strictEqual(Bun.deepEquals(records(entries.slice(0, original.length)), original, true), true)
    }
    const sharedKey = [...hidden, { ...model(y, "z"), name: "Y z" }]
    const sharedRecord = record(other, sharedKey, env)
    const snapshot = { models, hidden, sharedKey }
    let inputs = structuredClone(snapshot)
    function checkInputs() {
      deepStrictEqual(inputs, snapshot)
    }
    const a = await ctx.provider.transform((editor) => {
      calls.push("A")
      const before = [...editor.list()]
      original ??= structuredClone(records(before))
      check(editor, [], before)
      inputs = structuredClone(snapshot)
      editor.add({ info: structuredClone(first), models: inputs.models })
      const added = check(editor, [visibleRecord], before)
      editor.add({ info: structuredClone(other), models: inputs.hidden, sourceConnection: { ...env } })
      checkOriginal(check(editor, [visibleRecord, hiddenRecord], added))
      checkInputs()
    })
    const b = await ctx.provider.transform((editor) => {
      calls.push("B")
      const before = check(editor, [visibleRecord, hiddenRecord], [])
      const target = Model.ID.make("z")
      strictEqual(editor.models.remove(z, target), undefined)
      checkOriginal(check(editor, [visibleRecord, hiddenRecord], before))
      checkInputs()
      strictEqual(editor.models.set(y, inputs.sharedKey), undefined)
      check(editor, [visibleRecord, sharedRecord], before)
      checkInputs()
      strictEqual(editor.models.remove(x, target), undefined)
      checkOriginal(check(editor, [changedRecord, sharedRecord], before))
      checkInputs()
      strictEqual(editor.models.set(x, inputs.models), undefined)
      check(editor, [visibleRecord, sharedRecord], before)
      checkInputs()
      strictEqual(editor.models.set(y, inputs.hidden), undefined)
      checkOriginal(check(editor, [visibleRecord, hiddenRecord], before))
      checkInputs()
      const missing = Model.ID.make("unknown")
      for (const [provider, modelID] of [[x, target], [x, target], [x, missing], [z, target]] as const) {
        strictEqual(editor.models.remove(provider, modelID), undefined)
        check(editor, [changedRecord, hiddenRecord], before)
        checkInputs()
      }
      strictEqual(editor.models.remove(y, Model.ID.make("hidden")), undefined)
      checkOriginal(check(editor, [changedRecord, clearedRecord], before))
      checkInputs()
    })
    let active = "ABC"
    const c = await ctx.provider.transform((editor) => {
      calls.push("C")
      const expected = active === "ABC" ? [changedRecord, clearedRecord] : [visibleRecord, hiddenRecord]
      checkOriginal(check(editor, expected, []))
      checkInputs()
    })
    const byID = (a: { id: string }, b: { id: string }) => a.id.localeCompare(b.id)
    const read = async () => {
      const before = [...calls]
      const visible = active ? first : undefined
      const list = await ctx.provider.list()
      deepStrictEqual(list, { location, data: list.data })
      ok(Array.isArray(list.data))
      const available = visible ? [...baseline.data, visible] : [...baseline.data]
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
      const current = await lookup(x, visible)
      const second = await lookup(y, active ? other : undefined)
      await lookup(z)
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
      await appendFile(`${location.directory}/d45-marker`, "finalized\n")
    }
  },
})
