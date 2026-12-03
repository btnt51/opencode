import { Plugin } from "@opencode/plugin/effect"
import { Effect } from "effect"
import { appendFile } from "node:fs/promises"

export default Plugin.define({
  id: "fixture.instance.alpha.effect",
  effect: (ctx) =>
    Effect.gen(function* () {
      const activation = crypto.randomUUID()
      const lifecycle = `${ctx.location.directory}/instance-lifecycle.jsonl`
      yield* Effect.promise(() => appendFile(lifecycle, JSON.stringify({
        kind: "setup",
        activation,
        profile: "effect",
        key: "alpha",
        location: ctx.location.directory,
      }) + "\n"))
      let counter = 0
      yield* ctx.session.hook("model.request", (event) =>
        Effect.sync(() => {
          event.headers["x-fixture-location"] = ctx.location.directory
          event.headers["x-fixture-key"] = "alpha"
          event.headers["x-fixture-instance"] = activation
          event.headers["x-fixture-count"] = String(++counter)
        }),
      )
      yield* Effect.addFinalizer(() => Effect.promise(() => appendFile(lifecycle, JSON.stringify({
        kind: "release",
        activation,
        profile: "effect",
        key: "alpha",
        location: ctx.location.directory,
      }) + "\n")))
    }),
})
