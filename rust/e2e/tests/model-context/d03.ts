import { appendFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin/effect"
import { Location } from "@opencode/schema/location"
import { Provider } from "@opencode/schema/provider"
import { Effect, Schema } from "effect"

const id = "fixture.model-context.d03"
const info = Schema.decodeUnknownSync(Provider.Info)
const catalog = Location.response(Schema.Array(Provider.Info))
const definition = Rpc.define({
  id,
  methods: {
    baseline: { input: Schema.Unknown, output: catalog },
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
    const marker = `${ctx.location.directory}/d03-marker`
    yield* Effect.addFinalizer(() => Effect.promise(() => appendFile(marker, "finalized\n")))
    const baseline = structuredClone(yield* ctx.provider.list())
    const enabled = Provider.ID.make("d03-enabled")
    const disabled = Provider.ID.make("d03-disabled")
    let calls = 0
    yield* ctx.provider.transform((editor) => {
      calls += 1
      editor.add({
        info: info({ id: enabled, name: "D03 enabled", activation: "enabled", package: "" }),
        models: [],
      })
      editor.add({
        info: info({ id: disabled, name: "D03 disabled", activation: "disabled", package: "" }),
        models: [],
      })
    })
    yield* ctx.rpc.register(definition, {
      baseline: () => Effect.succeed(baseline),
      read: () => Effect.gen(function* () {
        return {
          before: calls,
          enabled: yield* ctx.provider.get({ providerID: enabled }),
          afterEnabled: calls,
          disabled: yield* ctx.provider.get({ providerID: disabled }),
          afterDisabled: calls,
          list: yield* ctx.provider.list(),
          afterList: calls,
        }
      }).pipe(Effect.orDie),
    })
  }).pipe(Effect.orDie),
})
