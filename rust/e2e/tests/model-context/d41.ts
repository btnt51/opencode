import { deepStrictEqual, ok, rejects, strictEqual } from "node:assert"
import { appendFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin"
import { Model } from "@opencode/schema/model"
import { Provider } from "@opencode/schema/provider"
import { Schema } from "effect"

const id = "fixture.model-context.d41"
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
    const empty = info({ id: z, name: z, activation: "auto", package: "" })
    const other = info({ id: y, name: "Y", activation: "enabled", package: "" })
    const model = (provider: typeof x, name: string) => ({ ...Model.Info.default(provider, Model.ID.make(name)), name })
    const models = [model(x, "z"), model(x, "a")]
    const hidden = [model(y, "hidden")]
    const record = (provider: Provider.Info, items: Model.Info[], sourceConnection?: typeof env) => ({
      provider, models: items.map((item) => [item.id, item]), sourceConnection,
    })
    const visibleRecord = record(first, models)
    const hiddenRecord = record(other, hidden, env)
    const target = model(x, "z")
    const updated = {
      ...target, name: "Updated z", limit: { ...target.limit, output: 4321 },
      package: "@opencode/ai/providers/anthropic", variants: [], settings: undefined, headers: undefined, body: undefined,
    }
    const sibling = model(x, "a")
    const changedRecord = record(first, [{ ...updated, name: "Updated again" }, sibling])
    const addedID = Model.ID.make("new")
    const addedModel = (provider: typeof x) => ({ ...Model.Info.default(provider, addedID), name: "Added" })
    const extendedRecord = record(other, [...hidden, addedModel(y)], env)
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
    const snapshot = { models, hidden }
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
      const current = structuredClone(editor.get(x)?.models.get(target.id))
      deepStrictEqual(current, target)
      let updates = 0
      strictEqual(editor.models.update(x, target.id, (value) => {
        strictEqual(++updates, 1)
        deepStrictEqual(current, value)
        value.name = "Updated z"
        value.limit.output = 4321
        value.id = sibling.id
        value.providerID = y
        value.package = "@ai-sdk/anthropic"
      }), undefined)
      strictEqual(updates, 1)
      check(editor, [record(first, [updated, sibling]), hiddenRecord], before)
      checkInputs()
      const previous = structuredClone(editor.get(x)?.models.get(target.id))
      deepStrictEqual(previous, updated)
      let repeats = 0
      strictEqual(editor.models.update(x, target.id, (value) => {
        strictEqual(++repeats, 1)
        deepStrictEqual(previous, value)
        value.name = "Updated again"
      }), undefined)
      strictEqual(repeats, 1)
      check(editor, [changedRecord, hiddenRecord], before)
      checkInputs()
      for (const provider of [y, z]) {
        let inserts = 0
        strictEqual(editor.models.update(provider, addedID, (value) => {
          strictEqual(++inserts, 1)
          deepStrictEqual(Model.Info.default(provider, addedID), value)
          value.name = "Added"
        }), undefined)
        strictEqual(inserts, 1)
        const extra = provider === z ? [record(empty, [addedModel(z)])] : []
        check(editor, [changedRecord, extendedRecord, ...extra], before)
        checkInputs()
      }
      editor.remove(z)
      checkOriginal(check(editor, [changedRecord, extendedRecord], before))
      checkInputs()
    })
    let active = "ABC"
    const c = await ctx.provider.transform((editor) => {
      calls.push("C")
      const expected = active === "ABC" ? [changedRecord, extendedRecord] : [visibleRecord, hiddenRecord]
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
      await appendFile(`${location.directory}/d41-marker`, "finalized\n")
    }
  },
})
