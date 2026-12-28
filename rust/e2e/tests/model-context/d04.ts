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
    const baseline = structuredClone(yield* ctx.provider.list())
    const enabled = Provider.ID.make("d04-enabled")
    const disabled = Provider.ID.make("d04-disabled")
    const missing = Provider.ID.make("d04-missing")
    let calls = 0
    yield* ctx.provider.transform((editor) => {
      calls += 1
      editor.add({
        info: info({ id: enabled, name: "D04 enabled", activation: "enabled", package: "" }),
        models: [],
      })
      editor.add({
        info: info({ id: disabled, name: "D04 disabled", activation: "disabled", package: "" }),
        models: [],
      })
    })
    yield* ctx.rpc.register(definition, {
      baseline: () => Effect.succeed(baseline),
      missing: () => Effect.gen(function* () {
        const before = calls
        const message = yield* ctx.provider.get({ providerID: missing }).pipe(Effect.match({
          onFailure: (error) => error instanceof Error ? error.message : String(error),
          onSuccess: () => "",
        }))
        return { before, message, after: calls }
      }),
      read: () => Effect.gen(function* () {
        return {
          before: calls,
          list: yield* ctx.provider.list(),
          afterList: calls,
          enabled: yield* ctx.provider.get({ providerID: enabled }),
          afterEnabled: calls,
          disabled: yield* ctx.provider.get({ providerID: disabled }),
          afterDisabled: calls,
        }
      }).pipe(Effect.orDie),
    })
  }).pipe(Effect.orDie),
})
