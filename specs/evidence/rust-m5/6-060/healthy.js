import { Plugin, Rpc } from "@opencode/plugin/effect"
import { Effect, Schema } from "effect"
import { appendFile } from "node:fs/promises"

const rpc = Rpc.define({
  id: "fixture.healthy",
  methods: { check: { input: Schema.Unknown, output: Schema.Unknown } },
  events: {},
})
export default Plugin.define({
  id: "fixture.healthy",
  effect: (ctx) => Effect.gen(function* () {
    const record = (event) => Effect.promise(() => appendFile(ctx.location.directory + "/healthy.log", event + "\n"))
    yield* Effect.addFinalizer(() => record("cleanup"))
    yield* ctx.rpc.register(rpc, { check: (input) => Effect.succeed({ owner: "healthy", input }) })
    yield* ctx.command.transform((editor) => {
      editor.add({ name: "fixture-shared", description: "HEALTHY", execute: () => Effect.void })
    })
    yield* record("registered")
  }),
})
