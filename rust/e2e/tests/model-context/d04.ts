import { deepStrictEqual, ok, strictEqual } from "node:assert"
import { appendFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin/effect"
import { Location } from "@opencode/schema/location"
import { Provider } from "@opencode/schema/provider"
import { Effect, Schema } from "effect"

const id = "fixture.model-context.d04"
const info = Schema.decodeUnknownSync(Provider.Info)
const catalog = Location.response(Schema.Array(Provider.Info))
const definition = Rpc.define({
  id,
  methods: {
    baseline: { input: Schema.Unknown, output: catalog },
    missing: {
      input: Schema.Unknown,
      output: Schema.Struct({ before: Schema.Number, message: Schema.String, after: Schema.Number }),
    },
    read: {
      input: Schema.Unknown,
      output: Schema.Struct({
        before: Schema.Number,
        enabled: Location.response(Provider.Info),
        afterEnabled: Schema.Number,
        disabled: Location.response(Provider.Info),
        afterDisabled: Schema.Number,
        list: catalog,
        afterList: Schema.Number,
      }),
    },
  },
  events: {},
})

export default Plugin.define({
  id,
  effect: (ctx) => Effect.gen(function* () {
    const marker = `${ctx.location.directory}/d04-marker`
    yield* Effect.addFinalizer(() => Effect.promise(() => appendFile(marker, "finalized\n")))
    const initial = yield* ctx.provider.list()
    deepStrictEqual(initial, { location: ctx.location, data: initial.data })
    ok(Array.isArray(initial.data))
    const baseline = structuredClone(initial)
    const active = { id: Provider.ID.make("d04-enabled"), name: "D04 enabled", activation: "enabled", package: "" }
    const inactive = { id: Provider.ID.make("d04-disabled"), name: "D04 disabled", activation: "disabled", package: "" }
    const byID = (a: { id: string }, b: { id: string }) => a.id.localeCompare(b.id)
    const expected = [...baseline.data, active].sort(byID)
    const missing = Provider.ID.make("d04-missing")
    let calls = 0
    yield* ctx.provider.transform((editor) => {
      calls += 1
      editor.add({ info: info({ ...active }), models: [] })
      editor.add({ info: info({ ...inactive }), models: [] })
    })
    yield* ctx.rpc.register(definition, {
      baseline: () => Effect.succeed(baseline),
      missing: () => Effect.gen(function* () {
        const before = calls
        const message = yield* ctx.provider.get({ providerID: missing }).pipe(Effect.match({
          onFailure: (error) => {
            ok(error instanceof Error)
            strictEqual(error.message, "Provider not found: d04-missing")
            return error.message
          },
          onSuccess: () => "",
        }))
        return { before, message, after: calls }
      }),
      read: () => Effect.gen(function* () {
        const before = calls
        const list = yield* ctx.provider.list()
        deepStrictEqual(list, { location: ctx.location, data: list.data })
        ok(Array.isArray(list.data))
        deepStrictEqual([...list.data].sort(byID), expected)
        const afterList = calls
        const enabled = yield* ctx.provider.get({ providerID: active.id })
        deepStrictEqual(enabled, { location: ctx.location, data: active })
        const afterEnabled = calls
        const disabled = yield* ctx.provider.get({ providerID: inactive.id })
        deepStrictEqual(disabled, { location: ctx.location, data: inactive })
        return { before, list, afterList, enabled, afterEnabled, disabled, afterDisabled: calls }
      }).pipe(Effect.orDie),
    })
  }).pipe(Effect.orDie),
})
