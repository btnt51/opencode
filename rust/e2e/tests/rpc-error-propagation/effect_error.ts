import { Plugin, Rpc } from "@opencode/plugin/effect"
import { Effect, Schema } from "effect"

const state = Rpc.define({
  id: "opencode.bridge.state",
  methods: {
    put: {
      input: Schema.Unknown,
      output: Schema.Unknown,
      errors: {
        INVALID_REQUEST: Schema.Unknown,
        LIMIT_EXCEEDED: Schema.Unknown,
        INVALID_HANDLE: Schema.Unknown,
        TIMEOUT: Schema.Unknown,
      },
    },
  },
  events: {},
})
const fixture = Rpc.define({
  id: "fixture.rpc.error.effect",
  methods: { probe: { input: Schema.Unknown, output: Schema.Unknown } },
  events: {},
})

export default Plugin.define({
  id: "fixture.rpc.error.effect",
  effect: (ctx) => Effect.gen(function* () {
    yield* ctx.rpc.register(fixture, {
      probe: (input) => ctx.rpc(state).put(input).pipe(
        Effect.catch((error) => Effect.succeed({ errorType: error.type })),
      ),
    })
  }),
})
