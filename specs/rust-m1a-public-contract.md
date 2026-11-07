# M1a public contract v6

This public addendum applies to both v6 briefs; M1A-01 through M1A-06 remain stable. Fixture/lifecycle clarification rust-m1a-clarifications.md v6 replaces the earlier assumption about a built-in build agent.

A valid envelope is a non-null, non-array JSON object, id string or safe integer (Number.isSafeInteger), op nonempty string. Invalid JSON/envelope returns INVALID_REQUEST with null ID. After a valid envelope, echo its ID in every response, including invalid operation fields and UNKNOWN_OP. Ignore extra fields. Blank/whitespace lines yield no response.

Unknown operation produces UNKNOWN_OP before field validation. Recognized operations validate required fields before lifecycle state. Invalid fields yield INVALID_REQUEST. Open requires mode promise/effect, absolute existing directory and array of absolute module paths (may be empty). An absolute module path failing import yields OPEN_FAILED. rpc.call requires nonempty rpcID/method strings and explicitly present input (any JSON including null).

Successful asynchronous cleanup is awaited. Only errors reported by SDK close imply CLOSE_FAILED/exit 1. Errors swallowed by SDK are not guaranteed detectable; throwing cleanup/finalizer qualification remains pending.

Promise fixture:

```ts
import { Plugin, Rpc } from "@opencode/plugin"

const definition = Rpc.define({
  id: "fixture.promise",
  methods: { echo: { input: {}, output: {} } },
  events: {},
})

export default Plugin.define({
  id: "fixture.promise",
  async setup(ctx) {
    await ctx.rpc.register(definition, { echo: async (input) => input })
  },
})
```

Empty portable JSON schemas accept any JSON value. After Promise open:

```json
{"id":2,"op":"rpc.call","rpcID":"fixture.promise","method":"echo","input":{"text":"hi"}}
```

Expected:

```json
{"id":2,"ok":true,"result":{"text":"hi"}}
```

Effect fixture:

```ts
import { Plugin, Rpc } from "@opencode/plugin/effect"
import { Effect, Schema } from "effect"

const definition = Rpc.define({
  id: "fixture.effect",
  methods: { echo: { input: Schema.Unknown, output: Schema.Unknown } },
  events: {},
})

export default Plugin.define({
  id: "fixture.effect",
  effect: (ctx) => Effect.gen(function* () {
    yield* ctx.rpc.register(definition, { echo: (input) => Effect.succeed(input) })
  }),
})
```

After Effect open, use rpcID fixture.effect for the same echoed JSON result. Lifecycle fixtures may add public methods/handlers for reload and registration disposal. Fixture plugins stay unchanged during each process run.
