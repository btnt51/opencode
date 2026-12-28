import { deepStrictEqual, ok, rejects, strictEqual } from "node:assert"
import { appendFileSync, existsSync, writeFileSync } from "node:fs"
import { appendFile } from "node:fs/promises"
import { serialize } from "node:v8"
import { Plugin, Rpc } from "@opencode/plugin"
import { Model } from "@opencode/schema/model"
import { Provider } from "@opencode/schema/provider"
import { Schema } from "effect"

const id = "fixture.model-context.d30.broken"
const info = Schema.decodeUnknownSync(Provider.Info)
const definition = Rpc.define({
  id,
  methods: {
    baseline: { input: {}, output: {} },
    ping: { input: {}, output: {} },
    arm: { input: {}, output: {} },
  },
  events: {},
})

export default Plugin.define({
  id,
  async setup(ctx) {
    const location = { directory: ctx.location.directory }
    const prefix = `${location.directory}/d30-broken`
    const initial = await ctx.provider.list()
    deepStrictEqual(initial, { location, data: initial.data })
    ok(Array.isArray(initial.data))
    const baseline = structuredClone(initial)
    writeFileSync(`${location.directory}/d30-baseline`, serialize(baseline.data))
    const x = Provider.ID.make("d30-broken")
    const y = Provider.ID.make("d30-partial")
    const z = Provider.ID.make("d30-temporary")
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
    let armed = false
    const calls = { first: 0, second: 0 }
    await ctx.provider.transform((editor) => {
      if (armed) appendFileSync(`${prefix}-journal`, "first\n")
      calls.first += 1
      const before = [...editor.list()]
      if (!original) {
        original = structuredClone(records(before))
        writeFileSync(`${location.directory}/d30-editor`, serialize(original))
      }
      check(editor, [], before)
      editor.add({ info: structuredClone(first), models: structuredClone(models) })
      checkOriginal(check(editor, [visibleRecord], before))
    })
    await ctx.provider.transform((editor) => {
      if (armed) appendFileSync(`${prefix}-journal`, "second\n")
      calls.second += 1
      const prior = check(editor, [visibleRecord], [])
      checkOriginal(prior)
      if (!armed) return
      editor.add({ info: structuredClone(other), models: structuredClone(hidden), sourceConnection: { ...env } })
      const before = check(editor, [visibleRecord, hiddenRecord], prior)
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
      const entries = check(editor, [changedRecord, renamedRecord], before)
      checkOriginal(entries)
      const retained = entries.at(-2)
      const observed = entries.at(-1)
      ok(retained && observed)
      const trace = {
        ...calls,
        prior: retained.provider,
        partial: observed.provider,
        models: [...retained.models, ...observed.models].map(([key, model]) => [key, model.id, model.providerID]),
      }
      const markers = {
        broken: existsSync(`${prefix}-marker`),
        healthy: existsSync(`${location.directory}/d30-healthy-marker`),
      }
      deepStrictEqual(markers, { broken: false, healthy: false })
      appendFileSync(`${prefix}-trace`, JSON.stringify({ ...trace, markers }) + "\n")
      throw new Error("D30 failure after editor.update")
    })
    const list = await ctx.provider.list()
    deepStrictEqual(list, { location, data: list.data })
    ok(Array.isArray(list.data))
    const byID = (a: { id: string }, b: { id: string }) => a.id.localeCompare(b.id)
    deepStrictEqual([...list.data].sort(byID), [...baseline.data, first].sort(byID))
    deepStrictEqual(await ctx.provider.get({ providerID: x }), { location, data: first })
    await rejects(ctx.provider.get({ providerID: y }), { message: `Provider not found: ${y}` })
    await ctx.rpc.register(definition, {
      baseline: async () => baseline,
      ping: async () => ({ ...calls }),
      arm: async () => {
        armed = true
        return armed
      },
    })
    return async () => {
      await appendFile(`${prefix}-marker`, "finalized\n")
    }
  },
})
