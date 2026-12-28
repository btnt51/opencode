import { deepStrictEqual, ok, rejects, strictEqual } from "node:assert"
import { appendFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin"
import { Model } from "@opencode/schema/model"
import { Provider } from "@opencode/schema/provider"
import { Schema } from "effect"

const id = "fixture.model-context.d29"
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
    const anthropic = info({
      id: x, name: "Updated X", activation: "enabled", package: "@opencode/ai/providers/anthropic",
      headers: { "x-fixture": "after" },
    })
    const cleared = { settings: undefined, body: undefined, variants: undefined }
    const updated = { ...anthropic, ...cleared }
    const empty = { id: z, name: z, activation: "auto", package: "" }
    const created = info({ ...empty, name: "Created Z" })
    const other = info({ id: y, name: "Y", activation: "enabled", package: "" })
    const model = (provider: typeof x, name: string) => ({ ...Model.Info.default(provider, Model.ID.make(name)), name })
    const models = [model(x, "z"), model(x, "a")]
    const hidden = [model(y, "hidden")]
    const record = (provider: Provider.Info, items: Model.Info[], sourceConnection?: typeof env) => ({
      provider, models: items.map((item) => [item.id, item]), sourceConnection,
    })
    const visibleRecord = record(first, models)
    const changedRecord = record(updated, models)
    const createdRecord = record(created, [])
    const hiddenRecord = record(other, hidden, env)
    const renamed = info({ ...other, name: "Updated Y" })
    const renamedRecord = record(renamed, hidden, env)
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
    const a = await ctx.provider.transform((editor) => {
      calls.push("A")
      const before = [...editor.list()]
      original ??= structuredClone(records(before))
      check(editor, [], before)
      editor.add({ info: structuredClone(first), models: structuredClone(models) })
      const added = check(editor, [visibleRecord], before)
      editor.add({ info: structuredClone(other), models: structuredClone(hidden), sourceConnection: { ...env } })
      checkOriginal(check(editor, [visibleRecord, hiddenRecord], added))
    })
    const b = await ctx.provider.transform((editor) => {
      calls.push("B")
      const before = check(editor, [visibleRecord, hiddenRecord], [])
      const current = editor.get(x)
      ok(current)
      const provider = current.provider
      let updates = 0
      const result = editor.update(x, (value) => {
        strictEqual(++updates, 1)
        strictEqual(provider, value)
        deepStrictEqual(first, value)
        value.name = "Updated X"
        ok(value.headers)
        value.headers["x-fixture"] = "after"
        value.id = y
        value.package = "@ai-sdk/anthropic"
      })
      strictEqual(result, undefined)
      strictEqual(updates, 1)
      deepStrictEqual(provider, updated)
      strictEqual(current.provider, provider)
      check(editor, [changedRecord, hiddenRecord], before)
      let inserts = 0
      const inserted = editor.update(z, (value) => {
        strictEqual(++inserts, 1)
        deepStrictEqual(empty, value)
        value.name = "Created Z"
      })
      strictEqual(inserted, undefined)
      strictEqual(inserts, 1)
      check(editor, [changedRecord, hiddenRecord, createdRecord], before)
      editor.remove(z)
      checkOriginal(check(editor, [changedRecord, hiddenRecord], before))
      const bound = editor.get(y)
      ok(bound)
      let renames = 0
      const resultY = editor.update(y, (value) => {
        strictEqual(++renames, 1)
        strictEqual(bound.provider, value)
        deepStrictEqual(other, value)
        value.name = "Updated Y"
      })
      strictEqual(resultY, undefined)
      strictEqual(renames, 1)
      checkOriginal(check(editor, [changedRecord, renamedRecord], before))
    })
    let active = "ABC"
    const c = await ctx.provider.transform((editor) => {
      calls.push("C")
      const expected = active === "ABC" ? [changedRecord, renamedRecord] : [visibleRecord, hiddenRecord]
      checkOriginal(check(editor, expected, []))
    })
    const byID = (a: { id: string }, b: { id: string }) => a.id.localeCompare(b.id)
    const publicInfo = (provider: { id: string, settings?: unknown, body?: unknown, variants?: unknown }) => {
      if (provider.id !== x || active !== "ABC") return provider
      strictEqual(provider.settings, undefined)
      strictEqual(provider.body, undefined)
      strictEqual(provider.variants, undefined)
      return { ...cleared, ...provider }
    }
    const read = async () => {
      const before = [...calls]
      const visible = active === "ABC" ? updated : active ? first : undefined
      const list = await ctx.provider.list()
      deepStrictEqual(list, { location, data: list.data })
      ok(Array.isArray(list.data))
      const available = visible ? [...baseline.data, visible] : [...baseline.data]
      deepStrictEqual(list.data.map(publicInfo).sort(byID), available.sort(byID))
      const lookup = async (providerID: typeof x, expected?: Provider.Info) => {
        if (!expected) {
          await rejects(ctx.provider.get({ providerID }), { message: `Provider not found: ${providerID}` })
          return null
        }
        const result = await ctx.provider.get({ providerID })
        deepStrictEqual({ ...result, data: publicInfo(result.data) }, { location, data: expected })
        return result
      }
      const current = await lookup(x, visible)
      const second = await lookup(y, active === "ABC" ? renamed : active ? other : undefined)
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
      await appendFile(`${location.directory}/d29-marker`, "finalized\n")
    }
  },
})
