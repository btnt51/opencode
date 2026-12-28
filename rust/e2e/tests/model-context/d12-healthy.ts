import { deepStrictEqual, fail, ok, strictEqual } from "node:assert"
import { readFileSync } from "node:fs"
import { appendFile } from "node:fs/promises"
import { deserialize } from "node:v8"
import { Plugin, Rpc } from "@opencode/plugin/effect"
import { Location } from "@opencode/schema/location"
import { Provider } from "@opencode/schema/provider"
import { Effect, Schema } from "effect"

const id = "fixture.model-context.d12.healthy"
const info = Schema.decodeUnknownSync(Provider.Info)
const catalog = Location.response(Schema.Array(Provider.Info))
const definition = Rpc.define({
  id,
  methods: {
    ping: { input: Schema.Unknown, output: Schema.Number },
    reload: {
      input: Schema.Unknown,
      output: Schema.Struct({ before: Schema.Number, isUndefined: Schema.Boolean, after: Schema.Number, list: catalog, afterList: Schema.Number }),
    },
    read: {
      input: Schema.Unknown,
      output: Schema.Struct({
        before: Schema.Number,
        list: catalog,
        afterList: Schema.Number,
        enabled: Location.response(Provider.Info),
        afterEnabled: Schema.Number,
        disabled: Location.response(Provider.Info),
        afterDisabled: Schema.Number,
      }),
    },
    status: {
      input: Schema.Unknown,
      output: Schema.Struct({ status: Schema.String, error: Schema.String }),
    },
  },
  events: {},
})

export default Plugin.define({
  id,
  effect: (ctx) => Effect.gen(function* () {
    const marker = `${ctx.location.directory}/d12-healthy-marker`
    yield* Effect.addFinalizer(() => Effect.promise(() => appendFile(marker, "finalized\n")))
    const active = { id: Provider.ID.make("d12-enabled"), name: "D12 enabled", activation: "enabled", package: "" }
    const inactive = { id: Provider.ID.make("d12-disabled"), name: "D12 disabled", activation: "disabled", package: "" }
    const prior = { id: Provider.ID.make("d12-broken"), name: "D12 broken", activation: "enabled", package: "" }
    const partial = Provider.ID.make("d12-partial")
    const initial = yield* ctx.provider.list()
    deepStrictEqual(initial, { location: ctx.location, data: initial.data })
    ok(Array.isArray(initial.data))
    const originals: typeof initial.data = deserialize(readFileSync(`${ctx.location.directory}/d12-baseline`))
    const byID = (a: { id: string }, b: { id: string }) => a.id.localeCompare(b.id)
    deepStrictEqual([...initial.data].sort(byID), [...originals, prior].sort(byID))
    const readList = Effect.gen(function* () {
      const list = yield* ctx.provider.list()
      deepStrictEqual(list, { location: ctx.location, data: list.data })
      ok(Array.isArray(list.data))
      return list
    })
    let reloaded = false
    let calls = 0
    yield* ctx.provider.transform((editor) => {
      calls += 1
      editor.add({ info: info({ ...active }), models: [] })
      editor.add({ info: info({ ...inactive }), models: [] })
    })
    yield* ctx.rpc.register(definition, {
      ping: () => Effect.sync(() => calls),
      reload: () => Effect.gen(function* () {
        const before = calls
        const result = yield* ctx.provider.reload()
        strictEqual(result, undefined)
        const after = calls
        const list = yield* readList
        const afterList = calls
        deepStrictEqual([...list.data].sort(byID), [...originals, active].sort(byID))
        for (const providerID of [prior.id, partial]) {
          yield* ctx.provider.get({ providerID }).pipe(Effect.match({
            onFailure: (error) => {
              ok(error instanceof Error)
              strictEqual(error.message, `Provider not found: ${providerID}`)
            },
            onSuccess: () => fail("Failed provider still available"),
          }))
        }
        reloaded = true
        return { before, isUndefined: result === undefined, after, list, afterList }
      }).pipe(Effect.orDie),
      read: () => Effect.gen(function* () {
        const before = calls
        const list = yield* readList
        const expected = reloaded ? [...originals, active] : [...originals, active, prior]
        deepStrictEqual([...list.data].sort(byID), expected.sort(byID))
        const afterList = calls
        const enabled = yield* ctx.provider.get({ providerID: active.id })
        deepStrictEqual(enabled, { location: ctx.location, data: active })
        const afterEnabled = calls
        const disabled = yield* ctx.provider.get({ providerID: inactive.id })
        deepStrictEqual(disabled, { location: ctx.location, data: inactive })
        return { before, list, afterList, enabled, afterEnabled, disabled, afterDisabled: calls }
      }).pipe(Effect.orDie),
      status: () => Effect.gen(function* () {
        const plugins = yield* ctx.plugin.list()
        const state = plugins.data.find((plugin) => plugin.id === "fixture.model-context.d12.broken")?.state
        return {
          status: state?.status ?? "",
          error: state?.status === "failed" ? state.error ?? "" : "",
        }
      }).pipe(Effect.orDie),
    })
  }).pipe(Effect.orDie),
})
