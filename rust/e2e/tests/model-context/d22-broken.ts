import { deepStrictEqual, ok, strictEqual } from "node:assert"
import { appendFileSync, existsSync, writeFileSync } from "node:fs"
import { appendFile } from "node:fs/promises"
import { serialize } from "node:v8"
import { Plugin, Rpc } from "@opencode/plugin"
import { Model } from "@opencode/schema/model"
import { Provider } from "@opencode/schema/provider"
import { Schema } from "effect"

const id = "fixture.model-context.d22.broken"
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
    const prefix = `${location.directory}/d22-broken`
    const initial = await ctx.provider.list()
    deepStrictEqual(initial, { location, data: initial.data })
    ok(Array.isArray(initial.data))
    const baseline = structuredClone(initial)
    writeFileSync(`${location.directory}/d22-baseline`, serialize(baseline.data))
    const prior = info({ id: "d22-broken", name: "D22 broken", activation: "enabled", package: "" })
    const partial = info({ id: "d22-partial", name: "D22 partial", activation: "enabled", package: "" })
    const first = { ...Model.Info.default(prior.id, Model.ID.make("d22-first")), name: "first" }
    const second = { ...Model.Info.default(partial.id, Model.ID.make("d22-second")), name: "second" }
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
        writeFileSync(`${location.directory}/d22-editor`, serialize(original))
      }
      strictEqual(editor.add({ info: { ...prior }, models: [structuredClone(first)] }), undefined)
      const added = editor.get(prior.id)
      ok(added)
      deepStrictEqual(records(editor.list().filter((entry) => entry !== added)), original)
    })
    await ctx.provider.transform((editor) => {
      if (armed) appendFileSync(`${prefix}-journal`, "second\n")
      calls.second += 1
      const before = editor.list()
      const previous = editor.get(prior.id)
      ok(previous)
      strictEqual(previous, before.find((entry) => entry.provider.id === prior.id))
      deepStrictEqual(previous.provider, prior)
      deepStrictEqual([...previous.models], [[first.id, first]])
      strictEqual(previous.sourceConnection, undefined)
      strictEqual(editor.get(partial.id), undefined)
      if (!armed) return
      ok(original)
      editor.add({ info: { ...partial }, models: [structuredClone(second)] })
      const observed = editor.get(partial.id)
      const retained = editor.get(prior.id)
      ok(retained && observed)
      const entries = editor.list()
      strictEqual(retained, entries.find((entry) => entry.provider.id === prior.id))
      strictEqual(observed, entries.find((entry) => entry.provider.id === partial.id))
      deepStrictEqual(retained.provider, prior)
      deepStrictEqual([...retained.models], [[first.id, first]])
      strictEqual(retained.sourceConnection, undefined)
      deepStrictEqual(observed.provider, partial)
      deepStrictEqual([...observed.models], [[second.id, second]])
      strictEqual(observed.sourceConnection, undefined)
      deepStrictEqual(records(entries.filter((entry) => entry !== observed && entry !== retained)), original)
      const trace = {
        ...calls,
        prior: retained.provider,
        partial: observed.provider,
        models: [...retained.models, ...observed.models].map(([key, model]) => [key, model.id, model.providerID]),
      }
      const markers = {
        broken: existsSync(`${prefix}-marker`),
        healthy: existsSync(`${location.directory}/d22-healthy-marker`),
      }
      deepStrictEqual(markers, { broken: false, healthy: false })
      appendFileSync(`${prefix}-trace`, JSON.stringify({ ...trace, markers }) + "\n")
      throw new Error("D22 failure after editor.get")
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
