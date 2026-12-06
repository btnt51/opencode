import { Plugin } from "@opencode/plugin/effect"
import { Effect } from "effect"
import { appendFile, readFile } from "node:fs/promises"
import { join } from "node:path"

export default Plugin.define({
  id: "fixture.overflow-durability",
  effect: (ctx) =>
    Effect.gen(function* () {
      const config = JSON.parse(yield* Effect.promise(() => readFile(join(ctx.location.directory, ".durability-config.json"), "utf8")))
      yield* ctx.session.hook("context", (event) =>
        Effect.gen(function* () {
          const session = yield* ctx.session.get({ sessionID: event.sessionID })
          yield* Effect.promise(() => appendFile(config.observations, JSON.stringify({ sessionID: event.sessionID, tokens: session.tokens, cost: session.cost }) + "\n"))
        }),
      )
    }),
})
