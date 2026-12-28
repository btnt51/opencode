import { deepStrictEqual, ok, rejects, strictEqual } from "node:assert"
import { appendFileSync, existsSync, writeFileSync } from "node:fs"
import { appendFile } from "node:fs/promises"
import { serialize } from "node:v8"
import { Plugin, Rpc } from "@opencode/plugin"
import { Model } from "@opencode/schema/model"
import { Provider } from "@opencode/schema/provider"
import { Schema } from "effect"

const id = "fixture.model-context.d34.broken"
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
    const prefix = `${location.directory}/d34-broken`
    const initial = await ctx.provider.list()
    deepStrictEqual(initial, { location, data: initial.data })
    ok(Array.isArray(initial.data))
    const baseline = structuredClone(initial)
    writeFileSync(`${location.directory}/d34-baseline`, serialize(baseline.data))
    const x = Provider.ID.make("d34-broken")
    const y = Provider.ID.make("d34-partial")
    const z = Provider.ID.make("d34-temporary")
    const env = { type: "env", name: "TEST_UNUSED" } as const
    const first = info({
      id: x, name: "X", activation: "enabled", package: "", headers: { "x-fixture": "before" },
    })
    const unknown = Provider.ID.make("d34-unknown")
    const temporary = info({
      id: z, name: "Z", activation: "enabled", package: "", headers: { "z-fixture": "intact" },
    })
    const other = info({ id: y, name: "Y", activation: "enabled", package: "" })
    const model = (provider: typeof x, name: string) => ({ ...Model.Info.default(provider, Model.ID.make(name)), name })
    const models = [model(x, "z"), model(x, "a")]
    const hidden = [model(y, "hidden")]
    const record = (provider: Provider.Info, items: Model.Info[], sourceConnection?: typeof env) => ({
      provider, models: items.map((item) => [item.id, item]), sourceConnection,
    })
    const visibleRecord = record(first, models)
    const extra = [model(z, "temporary")]
    const temporaryRecord = record(temporary, extra, env)
    const hiddenRecord = record(other, hidden, env)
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
      for (const id of [x, y, z, unknown]) {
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
        writeFileSync(`${location.directory}/d34-editor`, serialize(original))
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
      editor.add({ info: structuredClone(temporary), models: structuredClone(extra), sourceConnection: { ...env } })
      check(editor, [visibleRecord, hiddenRecord, temporaryRecord], before)
      const early = editor.get(z)
      ok(early)
      for (const id of [z, z, unknown]) {
        strictEqual(editor.remove(id), undefined)
        const remaining = check(editor, [visibleRecord, hiddenRecord], before)
        deepStrictEqual(records([early]), [temporaryRecord])
        checkOriginal(remaining)
      }
      const entries = editor.list()
      const retained = entries.at(-2)
      const observed = entries.at(-1)
      ok(retained && observed)
      const trace = {
        ...calls,
        prior: retained.provider,
        removed: early.provider,
        absent: [z, unknown].every((id) => editor.get(id) === undefined),
        partial: observed.provider,
        models: [...retained.models, ...observed.models].map(([key, model]) => [key, model.id, model.providerID]),
      }
      const markers = {
        broken: existsSync(`${prefix}-marker`),
        healthy: existsSync(`${location.directory}/d34-healthy-marker`),
      }
      deepStrictEqual(markers, { broken: false, healthy: false })
      appendFileSync(`${prefix}-trace`, JSON.stringify({ ...trace, markers }) + "\n")
      throw new Error("D34 failure after editor.remove")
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
