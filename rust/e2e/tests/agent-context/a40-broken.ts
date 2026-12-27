import { appendFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin/effect"
import { Effect, Schema } from "effect"

const definition = Rpc.define({
  id: "fixture.agent-context.a40.broken",
  methods: {
    ping: { input: Schema.Unknown, output: Schema.String },
    fail: { input: Schema.Unknown, output: Schema.String },
  },
  events: {},
})

export default Plugin.define({
  id: "fixture.agent-context.a40.broken",
  effect: (ctx) => Effect.gen(function* () {
    let armed = false
    yield* Effect.addFinalizer(() => Effect.promise(() =>
      appendFile(`${ctx.location.directory}/a40-broken-marker`, "finalized\n")
    ))
    yield* ctx.command.transform((editor) => {
      editor.add({ name: "dc-broken", description: "broken command", execute: () => Effect.void })
    })
    yield* ctx.command.transform((editor) => {
      if (!armed) return
      editor.add({ name: "dc-partial", description: "partial command", execute: () => Effect.void })
      throw new Error("A40 private callback failure")
    })
    yield* ctx.rpc.register(definition, {
      ping: () => Effect.succeed("pong"),
      fail: () => Effect.sync(() => {
        armed = true
        return "armed"
      }),
    })
  }).pipe(Effect.orDie),
})
