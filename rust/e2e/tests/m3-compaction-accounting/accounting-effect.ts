import { Plugin } from "@opencode/plugin/effect"
import { Effect } from "effect"
import { appendFile, readFile } from "node:fs/promises"
import { join } from "node:path"

export default Plugin.define({
  id: "fixture.compaction-accounting",
  effect: (ctx) =>
    Effect.gen(function* () {
      const config = JSON.parse(yield* Effect.promise(() => readFile(join(ctx.location.directory, ".accounting-config.json"), "utf8")))
      const observe = (value: unknown) => Effect.promise(() => appendFile(config.observations, JSON.stringify(value) + "\n"))
      yield* ctx.session.hook("context", (event) =>
        Effect.gen(function* () {
          const session = yield* ctx.session.get({ sessionID: event.sessionID })
          const repeated = yield* ctx.session.get({ sessionID: event.sessionID })
          yield* observe({ hook: "context", sessionID: event.sessionID, tokens: session.tokens, cost: session.cost, repeatedTokens: repeated.tokens, repeatedCost: repeated.cost })
        }),
      )
      yield* ctx.session.hook("compaction", (event) =>
        Effect.gen(function* () {
          const session = yield* ctx.session.get({ sessionID: event.sessionID })
          yield* observe({ hook: "compaction", sessionID: event.sessionID, tokens: session.tokens, cost: session.cost })
          if (config.supply) event.result = config.result
        }),
      )
      yield* ctx.session.hook("http.request", (event) =>
        Effect.gen(function* () {
          if (event.kind !== "compaction") return
          yield* observe({ hook: "http.request", sessionID: event.sessionID, kind: event.kind })
        }),
      )
    }),
})
