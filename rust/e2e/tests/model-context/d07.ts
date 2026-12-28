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
    const baseline = structuredClone(yield* ctx.provider.list())
    const enabled = Provider.ID.make("d07-enabled")
    const disabled = Provider.ID.make("d07-disabled")
    let calls = 0
    yield* ctx.provider.transform((editor) => {
      calls += 1
      editor.add({
        info: info({ id: enabled, name: "D07 enabled", activation: "enabled", package: "" }),
        models: [],
      })
      editor.add({
        info: info({ id: disabled, name: "D07 disabled", activation: "disabled", package: "" }),
        models: [],
      })
    })
    yield* ctx.rpc.register(definition, {
      baseline: () => Effect.succeed(baseline),
      list: () => Effect.gen(function* () {
        return { before: calls, catalog: yield* ctx.provider.list(), after: calls }
      }).pipe(Effect.orDie),
      get: () => Effect.gen(function* () {
        return {
          before: calls,
          enabled: yield* ctx.provider.get({ providerID: enabled }),
          afterEnabled: calls,
          disabled: yield* ctx.provider.get({ providerID: disabled }),
          afterDisabled: calls,
        }
      }).pipe(Effect.orDie),
    })
  }).pipe(Effect.orDie),
})
