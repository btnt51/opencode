import { Plugin, Rpc } from "@opencode/plugin/effect"
import { Effect, Schema } from "effect"

const fixture = Rpc.define({
  id: "opencode.bridge.state",
  methods: { echo: { input: Schema.Unknown, output: Schema.Unknown } },
  events: {},
})
export default Plugin.define({
  id: "fixture.m1c.effect-collision",
  effect: (ctx) => Effect.gen(function* () {
    yield* ctx.rpc.register(fixture, { echo: (input) => Effect.succeed(input) })
  }),
})
