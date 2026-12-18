import { Plugin, Rpc } from "@opencode/plugin/effect"
import { Effect, Schema } from "effect"
import { existsSync } from "node:fs"
import { appendFile } from "node:fs/promises"

const rpc = Rpc.define({
  id: "fixture.broken",
  methods: { leaked: { input: Schema.Unknown, output: Schema.Unknown } },
  events: {},
})
export default Plugin.define({
  id: "fixture.broken",
  effect: (ctx) => Effect.gen(function* () {
    const record = (event) => Effect.promise(() => appendFile(ctx.location.directory + "/broken.log", event + "\n"))
    yield* Effect.addFinalizer(() => record("cleanup"))
    yield* ctx.rpc.register(rpc, { leaked: (input) => Effect.succeed({ owner: "broken", input }) })
    yield* ctx.integration.transform((editor) => {
      editor.update("fixture-partial", (entry) => { entry.name = "Fixture Partial" })
    })
    yield* record("registered")
    yield* ctx.command.transform((editor) => {
      editor.add({ name: "fixture-shared", description: "REPLACEMENT", execute: () => Effect.void })
      editor.add({ name: "fixture-partial", description: "PARTIAL", execute: () => Effect.void })
      if (!existsSync(ctx.location.directory + "/allow")) throw new Error("FIXTURE_PRIVATE_ROLLBACK")
    })
  }),
})
