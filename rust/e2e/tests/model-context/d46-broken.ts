import { deepStrictEqual, ok, rejects, strictEqual } from "node:assert"
import { appendFileSync, existsSync, writeFileSync } from "node:fs"
import { appendFile } from "node:fs/promises"
import { serialize } from "node:v8"
import { Plugin, Rpc } from "@opencode/plugin"
import { Model } from "@opencode/schema/model"
import { Provider } from "@opencode/schema/provider"
import { Schema } from "effect"

const id = "fixture.model-context.d46.broken"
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
    const prefix = `${location.directory}/d46-broken`
    const initial = await ctx.provider.list()
    deepStrictEqual(initial, { location, data: initial.data })
    ok(Array.isArray(initial.data))
    const baseline = structuredClone(initial)
    writeFileSync(`${location.directory}/d46-baseline`, serialize(baseline.data))
    const x = Provider.ID.make("d46-broken")
    const y = Provider.ID.make("d46-partial")
    const z = Provider.ID.make("d46-temporary")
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
    let armed = false
    const calls = { first: 0, second: 0 }
    await ctx.provider.transform((editor) => {
      if (armed) appendFileSync(`${prefix}-journal`, "first\n")
      calls.first += 1
      const before = [...editor.list()]
      if (!original) {
        original = structuredClone(records(before))
        writeFileSync(`${location.directory}/d46-editor`, serialize(original))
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
      const entries = check(editor, [changedRecord, clearedRecord], before)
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
        healthy: existsSync(`${location.directory}/d46-healthy-marker`),
      }
      deepStrictEqual(markers, { broken: false, healthy: false })
      appendFileSync(`${prefix}-trace`, JSON.stringify({ ...trace, markers }) + "\n")
      throw new Error("D46 failure after editor.models.remove")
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
