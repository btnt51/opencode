import { deepStrictEqual, notStrictEqual, ok, strictEqual } from "node:assert"
import { appendFileSync, existsSync, writeFileSync } from "node:fs"
import { appendFile } from "node:fs/promises"
import { serialize } from "node:v8"
import { Plugin, Rpc } from "@opencode/plugin"
import { Model } from "@opencode/schema/model"
import { Provider } from "@opencode/schema/provider"
import { Schema } from "effect"

const id = "fixture.model-context.d26.broken"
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

function checkLists<T extends { provider: { id: string } }>(
  entries: readonly T[],
  again: readonly T[],
  get: (id: string) => T | undefined,
) {
  ok(Array.isArray(entries) && Array.isArray(again))
  notStrictEqual(again, entries)
  strictEqual(again.length, entries.length)
  entries.forEach((entry, index) => {
    strictEqual(again[index], entry)
    strictEqual(get(entry.provider.id), entry)
  })
  return entries
}

export default Plugin.define({
  id,
  async setup(ctx) {
    const location = { directory: ctx.location.directory }
    const prefix = `${location.directory}/d26-broken`
    const initial = await ctx.provider.list()
    deepStrictEqual(initial, { location, data: initial.data })
    ok(Array.isArray(initial.data))
    const baseline = structuredClone(initial)
    writeFileSync(`${location.directory}/d26-baseline`, serialize(baseline.data))
    const prior = info({ id: "d26-broken", name: "D26 broken", activation: "enabled", package: "" })
    const partial = info({ id: "d26-partial", name: "D26 partial", activation: "enabled", package: "" })
    const first = { ...Model.Info.default(prior.id, Model.ID.make("d26-first")), name: "first" }
    const second = { ...Model.Info.default(partial.id, Model.ID.make("d26-second")), name: "second" }
    let original: unknown[] | undefined
    const records = (items: readonly {
      provider: Provider.Info
      models: ReadonlyMap<string, Model.Info>
      sourceConnection?: unknown
    }[]) => items.map((entry) => ({
      provider: entry.provider, models: [...entry.models], sourceConnection: entry.sourceConnection,
    }))
    let armed = false
    const calls = { first: 0, second: 0 }
    await ctx.provider.transform((editor) => {
      if (armed) appendFileSync(`${prefix}-journal`, "first\n")
      calls.first += 1
      if (!original) {
        original = structuredClone(records(editor.list()))
        writeFileSync(`${location.directory}/d26-editor`, serialize(original))
      }
      strictEqual(editor.add({ info: { ...prior }, models: [structuredClone(first)] }), undefined)
      const entries = editor.list()
      deepStrictEqual(entries.at(-1)?.provider, prior)
      deepStrictEqual(records(entries.slice(0, -1)), original)
    })
    await ctx.provider.transform((editor) => {
      if (armed) appendFileSync(`${prefix}-journal`, "second\n")
      calls.second += 1
      const list = () => checkLists(editor.list(), editor.list(), (id) => editor.get(id))
      const before = list()
      const previous = before.at(-1)
      ok(previous)
      deepStrictEqual(previous.provider, prior)
      deepStrictEqual([...previous.models], [[first.id, first]])
      strictEqual(previous.sourceConnection, undefined)
      strictEqual(editor.get(partial.id), undefined)
      if (!armed) return
      ok(original)
      const snapshot = [...original, { provider: prior, models: [[first.id, first]], sourceConnection: undefined }]
      deepStrictEqual(records(before), snapshot)
      editor.add({ info: { ...partial }, models: [structuredClone(second)] })
      const entries = list()
      const retained = entries.at(-2)
      const observed = entries.at(-1)
      ok(retained && observed)
      strictEqual(retained, previous)
      strictEqual(entries.length, snapshot.length + 1)
      deepStrictEqual(records(before), snapshot)
      deepStrictEqual(retained.provider, prior)
      deepStrictEqual([...retained.models], [[first.id, first]])
      strictEqual(retained.sourceConnection, undefined)
      deepStrictEqual(observed.provider, partial)
      deepStrictEqual([...observed.models], [[second.id, second]])
      strictEqual(observed.sourceConnection, undefined)
      deepStrictEqual(records(entries.slice(0, -1)), snapshot)
      const trace = {
        ...calls,
        prior: retained.provider,
        partial: observed.provider,
        models: [...retained.models, ...observed.models].map(([key, model]) => [key, model.id, model.providerID]),
      }
      const markers = {
        broken: existsSync(`${prefix}-marker`),
        healthy: existsSync(`${location.directory}/d26-healthy-marker`),
      }
      deepStrictEqual(markers, { broken: false, healthy: false })
      appendFileSync(`${prefix}-trace`, JSON.stringify({ ...trace, markers }) + "\n")
      throw new Error("D26 failure after editor.list")
    })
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
