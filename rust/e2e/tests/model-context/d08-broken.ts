import { deepStrictEqual, ok } from "node:assert"
import { appendFileSync, writeFileSync } from "node:fs"
import { appendFile } from "node:fs/promises"
import { deserialize, serialize } from "node:v8"
import { Plugin, Rpc } from "@opencode/plugin/effect"
import { Location } from "@opencode/schema/location"
import { Provider } from "@opencode/schema/provider"
import { Effect, Schema } from "effect"

const id = "fixture.model-context.d08.broken"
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
    const prefix = `${ctx.location.directory}/d08-broken`
    yield* Effect.addFinalizer(() => Effect.promise(() => appendFile(`${prefix}-marker`, "finalized\n")))
    const initial = yield* ctx.provider.list()
    deepStrictEqual(initial, { location: ctx.location, data: initial.data })
    ok(Array.isArray(initial.data))
    const baseline = structuredClone(initial)
    const snapshot = serialize(baseline.data)
    deepStrictEqual(deserialize(snapshot), initial.data)
    writeFileSync(`${ctx.location.directory}/d08-baseline`, snapshot)
    const prior = info({ id: "d08-broken", name: "D08 broken", activation: "enabled", package: "" })
    const partial = info({ id: "d08-partial", name: "D08 partial", activation: "enabled", package: "" })
    let armed = false
    let calls = 0
    yield* ctx.provider.transform((editor) => {
      calls += 1
      editor.add({ info: prior, models: [] })
      if (!armed) return
      editor.add({ info: { ...partial }, models: [] })
      const observed = editor.get(partial.id)?.provider
      deepStrictEqual(observed, partial)
      appendFileSync(`${prefix}-trace`, JSON.stringify(observed) + "\n")
      throw new Error("D08 transform failure")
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
