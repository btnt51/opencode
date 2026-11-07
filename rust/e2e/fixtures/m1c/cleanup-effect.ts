import { writeFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin/effect"
import { Effect, Schema } from "effect"

const state = Rpc.define({
  id: "opencode.bridge.state",
  methods: {
    get: { input: Schema.Unknown, output: Schema.Unknown },
    put: { input: Schema.Unknown, output: Schema.Unknown },
  },
  events: {},
})
export default Plugin.define({
  id: "fixture.m1c.cleanup.effect",
  effect: (ctx) => Effect.gen(function* () {
    yield* ctx.rpc(state).get({ key: "cleanup" })
    yield* Effect.addFinalizer(() => Effect.gen(function* () {
      yield* Effect.promise(() => new Promise<void>((resolve) => setTimeout(resolve, 50)))
      yield* ctx.rpc(state).put({ key: "cleanup", value: true })
      yield* Effect.promise(() => writeFile(`${ctx.location.directory}/cleanup-marker`, "done"))
    }))
  }),
})
