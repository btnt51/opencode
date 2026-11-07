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
const fixture = Rpc.define({
  id: "fixture.m1c.effect",
  methods: {
    roundtrip: {
      input: Schema.Struct({ key: Schema.String, value: Schema.Unknown }),
      output: Schema.Unknown,
    },
  },
  events: {},
})
export default Plugin.define({
  id: "fixture.m1c.effect",
  effect: (ctx) => Effect.gen(function* () {
    yield* ctx.rpc.register(fixture, {
      roundtrip: (input) => Effect.gen(function* () {
        yield* ctx.agent.list()
        yield* ctx.rpc(state).put(input)
        return yield* ctx.rpc(state).get({ key: input.key })
      }),
    })
  }),
})
