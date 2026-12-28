import { strictEqual } from "node:assert"
import { appendFileSync } from "node:fs"
import { appendFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin/effect"
import { Effect, Schema } from "effect"

const id = "fixture.model-context.d56.broken"
const definition = Rpc.define({
  id,
  methods: {
    ping: { input: Schema.Unknown, output: Schema.Number },
    arm: { input: Schema.Unknown, output: Schema.Boolean },
  },
  events: {},
})

export default Plugin.define({
  id,
  effect: (ctx) => Effect.gen(function* () {
    const prefix = `${ctx.location.directory}/d56-broken`
    yield* Effect.addFinalizer(() => Effect.promise(() => appendFile(`${prefix}-marker`, "finalized\n")))
    let armed = false
    let calls = 0
    yield* ctx.model.transform((editor) => {
      if (!editor.get("fixture-d56", "z")) return
      calls += 1
      editor.update("fixture-d56", "z", (item) => {
        item.name += armed ? "-partial" : "-prior"
      })
      if (!armed) return
      const observed = editor.get("fixture-d56", "z")?.name
      strictEqual(observed, "z-partial")
      appendFileSync(`${prefix}-trace`, observed + "\n")
      throw new Error("D56 model transform failure")
    })
    yield* ctx.rpc.register(definition, {
      ping: () => Effect.sync(() => calls),
      arm: () => Effect.sync(() => {
        armed = true
        return armed
      }),
    })
  }).pipe(Effect.orDie),
})
