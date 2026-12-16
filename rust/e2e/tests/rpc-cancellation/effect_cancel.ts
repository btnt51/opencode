import { writeFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin/effect"
import { Effect, Schema } from "effect"

const fixture = Rpc.define({
  id: "fixture.rpc.cancel.effect",
  methods: { hold: { input: Schema.Unknown, output: Schema.Unknown } },
  events: {},
})

export default Plugin.define({
  id: "fixture.rpc.cancel.effect",
  effect: (ctx) => Effect.gen(function* () {
    yield* ctx.rpc.register(fixture, {
      hold: (input) => Effect.gen(function* () {
        yield* Effect.promise(() => writeFile(
          `${ctx.location.directory}/cancel-effect-started.json`, JSON.stringify(input),
        ))
        return yield* Effect.never
      }).pipe(Effect.onInterrupt(() => Effect.promise(() => writeFile(
        `${ctx.location.directory}/cancel-effect-terminal.json`,
        JSON.stringify({ outcome: "interrupted", input }),
      )))),
    })
  }),
})
