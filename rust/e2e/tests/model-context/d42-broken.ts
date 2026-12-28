import { deepStrictEqual, ok, rejects, strictEqual } from "node:assert"
import { appendFileSync, existsSync, writeFileSync } from "node:fs"
import { appendFile } from "node:fs/promises"
import { serialize } from "node:v8"
import { Plugin, Rpc } from "@opencode/plugin"
import { Model } from "@opencode/schema/model"
import { Provider } from "@opencode/schema/provider"
import { Schema } from "effect"

const id = "fixture.model-context.d42.broken"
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
    const prefix = `${location.directory}/d42-broken`
    const initial = await ctx.provider.list()
    deepStrictEqual(initial, { location, data: initial.data })
    ok(Array.isArray(initial.data))
    const baseline = structuredClone(initial)
    writeFileSync(`${location.directory}/d42-baseline`, serialize(baseline.data))
    const x = Provider.ID.make("d42-broken")
    const y = Provider.ID.make("d42-partial")
    const z = Provider.ID.make("d42-temporary")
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
    let armed = false
    const calls = { first: 0, second: 0 }
    await ctx.provider.transform((editor) => {
      if (armed) appendFileSync(`${prefix}-journal`, "first\n")
      calls.first += 1
      const before = [...editor.list()]
      if (!original) {
        original = structuredClone(records(before))
        writeFileSync(`${location.directory}/d42-editor`, serialize(original))
      }
      check(editor, [], before)
      inputs = structuredClone(snapshot)
      editor.add({ info: structuredClone(first), models: inputs.models })
      checkInputs()
      checkOriginal(check(editor, [visibleRecord], before))
    })
    await ctx.provider.transform((editor) => {
      if (armed) appendFileSync(`${prefix}-journal`, "second\n")
      calls.second += 1
      const prior = check(editor, [visibleRecord], [])
      checkOriginal(prior)
      checkInputs()
      if (!armed) return
      editor.add({ info: structuredClone(other), models: inputs.hidden, sourceConnection: { ...env } })
      const before = check(editor, [visibleRecord, hiddenRecord], prior)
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
      const entries = check(editor, [changedRecord, extendedRecord], before)
      checkInputs()
      checkOriginal(entries)
      const retained = entries.at(-2)
      const observed = entries.at(-1)
      ok(retained && observed)
      const trace = {
        ...calls,
        prior: retained.provider,
        partial: observed.provider,
        models: [...retained.models, ...observed.models].map(([key, model]) => [key, model.id, model.providerID, model.name]),
      }
      const markers = {
        broken: existsSync(`${prefix}-marker`),
        healthy: existsSync(`${location.directory}/d42-healthy-marker`),
      }
      deepStrictEqual(markers, { broken: false, healthy: false })
      appendFileSync(`${prefix}-trace`, JSON.stringify({ ...trace, markers }) + "\n")
      throw new Error("D42 failure after editor.models.update")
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
