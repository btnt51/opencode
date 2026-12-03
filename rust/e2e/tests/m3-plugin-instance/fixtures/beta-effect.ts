import { Plugin } from "@opencode/plugin/effect"
import { Effect } from "effect"

export default Plugin.define({
  id: "fixture.instance.beta.effect",
  effect: (ctx) =>
    Effect.gen(function* () {
      const activation = crypto.randomUUID()
      let counter = 0
      yield* ctx.session.hook("model.request", (event) =>
        Effect.sync(() => {
          event.headers["x-fixture-location"] = ctx.location.directory
          event.headers["x-fixture-key"] = "beta"
          event.headers["x-fixture-instance"] = activation
          event.headers["x-fixture-count"] = String(++counter)
        }),
      )
    }),
})
