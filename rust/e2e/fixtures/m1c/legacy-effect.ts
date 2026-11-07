import { writeFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin/effect"
import { Effect, Schema } from "effect"

const fixture = Rpc.define({
  id: "fixture.m1c.legacy",
  methods: {
    echo: { input: Schema.Unknown, output: Schema.Unknown },
  },
  events: {},
})
export default Plugin.define({
  id: "fixture.m1c.legacy",
  effect: (ctx) => Effect.gen(function* () {
    yield* ctx.rpc.register(fixture, {
      echo: (input) => Effect.succeed(input),
    })
    yield* Effect.addFinalizer(() => Effect.gen(function* () {
      yield* Effect.promise(() => new Promise<void>((resolve) => setTimeout(resolve, 50)))
      yield* Effect.promise(() => writeFile(`${ctx.location.directory}/cleanup-marker`, "done"))
    }))
  }),
})
