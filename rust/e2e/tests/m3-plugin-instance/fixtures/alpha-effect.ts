import { Plugin } from "@opencode/plugin/effect"
import { Effect } from "effect"

export default Plugin.define({
  id: "fixture.instance.alpha.effect",
  effect: (ctx) =>
    Effect.gen(function* () {
      const activation = crypto.randomUUID()
      let counter = 0
      yield* ctx.session.hook("model.request", (event) =>
        Effect.sync(() => {
          event.headers["x-fixture-location"] = ctx.location.directory
          event.headers["x-fixture-key"] = "alpha"
          event.headers["x-fixture-instance"] = activation
          event.headers["x-fixture-count"] = String(++counter)
        }),
      )
    }),
})
