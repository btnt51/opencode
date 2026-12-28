import { deepStrictEqual } from "node:assert"
import { appendFileSync } from "node:fs"
import { appendFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin/effect"
import { Location } from "@opencode/schema/location"
import { Provider } from "@opencode/schema/provider"
import { Effect, Schema } from "effect"

const id = "fixture.model-context.d12.broken"
const info = Schema.decodeUnknownSync(Provider.Info)
const definition = Rpc.define({
  id,
  methods: {
    baseline: { input: Schema.Unknown, output: Location.response(Schema.Array(Provider.Info)) },
    ping: { input: Schema.Unknown, output: Schema.Number },
    arm: { input: Schema.Unknown, output: Schema.Boolean },
  },
  events: {},
})

export default Plugin.define({
  id,
  effect: (ctx) => Effect.gen(function* () {
    const prefix = `${ctx.location.directory}/d12-broken`
    yield* Effect.addFinalizer(() => Effect.promise(() => appendFile(`${prefix}-marker`, "finalized\n")))
    const baseline = structuredClone(yield* ctx.provider.list())
    const prior = info({ id: "d12-broken", name: "D12 broken", activation: "enabled", package: "" })
    const partial = info({ id: "d12-partial", name: "D12 partial", activation: "enabled", package: "" })
    let armed = false
    let calls = 0
    yield* ctx.provider.transform((editor) => {
      calls += 1
      editor.add({ info: prior, models: [] })
      if (!armed) return
      editor.add({ info: partial, models: [] })
      const observed = editor.get(partial.id)?.provider
      deepStrictEqual(observed, partial)
      appendFileSync(`${prefix}-trace`, JSON.stringify(observed) + "\n")
      throw new Error("D12 transform failure")
    })
    yield* ctx.rpc.register(definition, {
      baseline: () => Effect.succeed(baseline),
      ping: () => Effect.sync(() => calls),
      arm: () => Effect.sync(() => {
        armed = true
        return armed
      }),
    })
  }).pipe(Effect.orDie),
})
