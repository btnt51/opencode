import { Plugin, Rpc } from "@opencode/plugin/effect"
import { Effect, Schema } from "effect"
import { writeFile } from "node:fs/promises"

const definition = Rpc.define({
  id: "fixture.effect",
  methods: { echo: { input: Schema.Unknown, output: Schema.Unknown } },
  events: {},
})

export default Plugin.define({
  id: "fixture.effect",
  effect: (ctx) => Effect.gen(function* () {
    console.log("fixture.effect.setup")
    yield* ctx.rpc.register(definition, { echo: (input) => Effect.sync(() => {
      console.log("fixture.effect.rpc")
      return input
    }) })
    yield* Effect.promise(() => writeFile(`${ctx.location.directory}/resource-acquired`, "effect-resource"))
    yield* Effect.addFinalizer(() => Effect.promise(() => {
      console.log("fixture.effect.cleanup")
      return writeFile(`${ctx.location.directory}/cleanup-marker`, "effect-finalizer")
    }))
  }),
})
