import { deepStrictEqual, ok } from "node:assert"
import { appendFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin/effect"
import { Location } from "@opencode/schema/location"
import { Provider } from "@opencode/schema/provider"
import { Effect, Schema } from "effect"

const id = "fixture.model-context.d07"
const info = Schema.decodeUnknownSync(Provider.Info)
const catalog = Location.response(Schema.Array(Provider.Info))
const definition = Rpc.define({
  id,
  methods: {
    baseline: { input: Schema.Unknown, output: catalog },
    list: {
      input: Schema.Unknown,
      output: Schema.Struct({ before: Schema.Number, catalog, after: Schema.Number }),
    },
    get: {
      input: Schema.Unknown,
      output: Schema.Struct({
        before: Schema.Number,
        enabled: Location.response(Provider.Info),
        afterEnabled: Schema.Number,
        disabled: Location.response(Provider.Info),
        afterDisabled: Schema.Number,
      }),
    },
  },
  events: {},
})

export default Plugin.define({
  id,
  effect: (ctx) => Effect.gen(function* () {
    const marker = `${ctx.location.directory}/d07-marker`
    yield* Effect.addFinalizer(() => Effect.promise(() => appendFile(marker, "finalized\n")))
    const initial = yield* ctx.provider.list()
    deepStrictEqual(initial, { location: ctx.location, data: initial.data })
    ok(Array.isArray(initial.data))
    const baseline = structuredClone(initial)
    const active = { id: Provider.ID.make("d07-enabled"), name: "D07 enabled", activation: "enabled", package: "" }
    const inactive = { id: Provider.ID.make("d07-disabled"), name: "D07 disabled", activation: "disabled", package: "" }
    const byID = (a: { id: string }, b: { id: string }) => a.id.localeCompare(b.id)
    const expected = [...baseline.data, active].sort(byID)
    let calls = 0
    yield* ctx.provider.transform((editor) => {
      calls += 1
      editor.add({ info: info({ ...active }), models: [] })
      editor.add({ info: info({ ...inactive }), models: [] })
    })
    yield* ctx.rpc.register(definition, {
      baseline: () => Effect.succeed(baseline),
      list: () => Effect.gen(function* () {
        const before = calls
        const list = yield* ctx.provider.list()
        deepStrictEqual(list, { location: ctx.location, data: list.data })
        ok(Array.isArray(list.data))
        deepStrictEqual([...list.data].sort(byID), expected)
        return { before, catalog: list, after: calls }
      }).pipe(Effect.orDie),
      get: () => Effect.gen(function* () {
        const before = calls
        const enabled = yield* ctx.provider.get({ providerID: active.id })
        deepStrictEqual(enabled, { location: ctx.location, data: active })
        const afterEnabled = calls
        const disabled = yield* ctx.provider.get({ providerID: inactive.id })
        deepStrictEqual(disabled, { location: ctx.location, data: inactive })
        return { before, enabled, afterEnabled, disabled, afterDisabled: calls }
      }).pipe(Effect.orDie),
    })
  }).pipe(Effect.orDie),
})
