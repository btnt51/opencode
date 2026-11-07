import { Plugin } from "@opencode/plugin/effect"
import { Effect } from "effect"

export default Plugin.define({
  id: "fixture.m1c.slow-construction",
  effect: (ctx) => Effect.gen(function* () {
    yield* Effect.addFinalizer(() =>
      Effect.promise(() => Bun.write(`${ctx.location.directory}/constructor-cleanup`, "done")).pipe(Effect.asVoid),
    )
    yield* Effect.sleep("70 seconds")
    yield* Effect.promise(() => Bun.write(`${ctx.location.directory}/late-activation`, "unexpected"))
  }),
})
