import { appendFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin/effect"
import { Location } from "@opencode/schema/location"
import { Provider } from "@opencode/schema/provider"
import { Effect, Schema } from "effect"

const id = "fixture.model-context.d11"
const catalog = Location.response(Schema.Array(Provider.Info))
const journal = Schema.Array(Schema.String)
const snapshots = { before: journal, after: journal }
const dispose = { input: Schema.Unknown, output: Schema.Struct(snapshots) }
const definition = Rpc.define({
  id,
  methods: {
    baseline: { input: Schema.Unknown, output: catalog },
    read: { input: Schema.Unknown, output: Schema.Struct({ ...snapshots, list: catalog }) },
    reload: { input: Schema.Unknown, output: Schema.Struct({ ...snapshots, isUndefined: Schema.Boolean }) },
    disposeA: dispose,
    disposeB: dispose,
  },
  events: {},
})

export default Plugin.define({
  id,
  effect: (ctx) => Effect.gen(function* () {
    const marker = `${ctx.location.directory}/d11-marker`
    yield* Effect.addFinalizer(() => Effect.promise(() => appendFile(marker, "finalized\n")))
    const baseline = structuredClone(yield* ctx.provider.list())
    const calls: string[] = []
    const a = yield* ctx.provider.transform(() => {
      calls.push("A")
    })
    const b = yield* ctx.provider.transform(() => {
      calls.push("B")
    })
    yield* ctx.rpc.register(definition, {
      baseline: () => Effect.succeed(baseline),
      read: () => Effect.gen(function* () {
        return { before: [...calls], list: yield* ctx.provider.list(), after: [...calls] }
      }).pipe(Effect.orDie),
      reload: () => Effect.gen(function* () {
        const before = [...calls]
        const result = yield* ctx.provider.reload()
        return { before, isUndefined: result === undefined, after: [...calls] }
      }).pipe(Effect.orDie),
      disposeA: () => Effect.gen(function* () {
        const before = [...calls]
        yield* a.dispose
        return { before, after: [...calls] }
      }).pipe(Effect.orDie),
      disposeB: () => Effect.gen(function* () {
        const before = [...calls]
        yield* b.dispose
        return { before, after: [...calls] }
      }).pipe(Effect.orDie),
    })
  }).pipe(Effect.orDie),
})
