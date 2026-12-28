import { appendFile } from "node:fs/promises"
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
      output: Schema.Struct({
        before: Schema.Number,
        isUndefined: Schema.Boolean,
        after: Schema.Number,
        list: catalog,
        afterList: Schema.Number,
      }),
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
    const enabled = Provider.ID.make("d12-enabled")
    const disabled = Provider.ID.make("d12-disabled")
    let calls = 0
    yield* ctx.provider.transform((editor) => {
      calls += 1
      editor.add({
        info: info({ id: enabled, name: "D12 enabled", activation: "enabled", package: "" }),
        models: [],
      })
      editor.add({
        info: info({ id: disabled, name: "D12 disabled", activation: "disabled", package: "" }),
        models: [],
      })
    })
    yield* ctx.rpc.register(definition, {
      ping: () => Effect.sync(() => calls),
      reload: () => Effect.gen(function* () {
        const before = calls
        const result = yield* ctx.provider.reload()
        return { before, isUndefined: result === undefined, after: calls, list: yield* ctx.provider.list(), afterList: calls }
      }).pipe(Effect.orDie),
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
