# M1c public fixture examples v2

Read-only reference for both briefs; test-owned fixtures may extend these public APIs.

Exact JSONL operation examples (send subsequent requests after the relevant reply):

```json
{"id":1,"op":"instance.open","mode":"promise","directory":"/absolute/existing/workspace","plugins":["/absolute/fixture.ts"]}
{"id":2,"op":"rpc.call","instance":"HANDLE","rpcID":"fixture.m1c","method":"roundtrip","input":{"key":"a","value":{"text":"hi"}},"timeoutMs":5000}
{"id":3,"op":"agents.list","instance":"HANDLE"}
{"id":4,"op":"instance.reload","instance":"HANDLE"}
{"id":5,"op":"instance.dispose","instance":"NEW_HANDLE"}
```

Open reply is `{id:1,ok:true,result:{instance:"HANDLE"}}`; reload returns a fresh
instance handle. Effect mode uses `mode:"effect"` and the Effect fixture RPC ID.

Legacy FIFO example (separate fixture with simple echo, no state-service dependency):

```json
{"id":1,"op":"open","mode":"promise","directory":"/absolute/testtemp","plugins":["/absolute/legacyfixture.ts"]}
{"id":2,"op":"rpc.call","rpcID":"fixture.m1c.legacy","method":"echo","input":{"text":"hi"}}
{"id":3,"op":"close"}
```

These can be pipelined. Results are {mode:"promise"}, echoed input, then null,
in that order; cleanup marker precedes exit0. Effect mode can use EOF instead of
close. The legacy fixture uses the same public register API, with an echo handler
returning its input and cleanup/finalizer writing the temp marker. The built-in
state service belongs to explicit instances only.

Promise (mode promise):

```ts
import { Plugin, Rpc } from "@opencode/plugin"

const state = Rpc.define({
  id: "opencode.bridge.state",
  methods: { get: { input: {}, output: {} }, put: { input: {}, output: {} } },
  events: {},
})
const fixture = Rpc.define({
  id: "fixture.m1c",
  methods: { roundtrip: { input: {}, output: {} } },
  events: {},
})
export default Plugin.define({
  id: "fixture.m1c",
  async setup(ctx) {
    await ctx.rpc.register(fixture, {
      roundtrip: async (input) => {
        await ctx.agent.list()
        await ctx.rpc(state).put(input)
        return ctx.rpc(state).get({ key: input.key })
      },
    })
  },
})
```

Effect (mode effect):

```ts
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
```

With a newly opened instance, call fixture.m1c (or fixture.m1c.effect) method
roundtrip with {key:"a",value:{text:"hi"}}: result {revision:1,value:{text:"hi"}}.
Subsequent calls increment revision; another instance starts at revision1.
For error-catching fixtures, add declared method errors INVALID_REQUEST,
LIMIT_EXCEEDED, INVALID_HANDLE and TIMEOUT with {} (Promise) or Schema.Unknown
(Effect) data schemas. The method error data is null; external uncaught rpc.call
reports CALL_FAILED. No real credentials or external network are involved.

## Declared errors and cleanup APIs

Declare errors separately on each get/put method. Promise example:

```ts
get: {
  input: {}, output: {},
  errors: { INVALID_REQUEST: {}, LIMIT_EXCEEDED: {}, INVALID_HANDLE: {}, TIMEOUT: {} },
}
```

Effect uses Schema.Unknown in place of each {} schema. Promise callers can catch
the public method error and read its type:

```ts
probe: async (input) => {
  try {
    return await ctx.rpc(state).put(input)
  } catch (error) {
    return { errorType: error.type }
  }
}
```

This is a handler body in a fixture method with unconstrained input/output.
It tests the declared public method error rather than an SDK-private exception.
Invalid uncaught calls can instead be checked directly as outer CALL_FAILED.

Promise Plugin.setup can return an asynchronous cleanup function. After RPC
registration, for example:

```ts
return async () => {
  await new Promise((resolve) => setTimeout(resolve, 50))
  await ctx.rpc(state).put({ key: "cleanup", value: true })
  await writeFile(`${ctx.location.directory}/cleanup-marker`, "done")
}
```

Import writeFile from node:fs/promises. Use only test-owned temporary directories.
Effect plugins register a finalizer in their Effect.gen body:

```ts
yield* Effect.addFinalizer(() => Effect.gen(function* () {
  yield* Effect.promise(() => new Promise<void>((resolve) => setTimeout(resolve, 50)))
  yield* ctx.rpc(state).put({ key: "cleanup", value: true })
  yield* Effect.promise(() => writeFile(`${ctx.location.directory}/cleanup-marker`, "done"))
}))
```

The built-in state service remains available during cleanup. Markers prove that
cleanup/finalizers were awaited before lifecycle acknowledgments.

## Constructor deadline qualification v4

Keep a healthy instance open. Another explicit Effect instance uses this fixture
with paths in its test-owned directory:

```ts
import { Plugin } from "@opencode/plugin/effect"
import { Effect } from "effect"

export default Plugin.define({
  id: "fixture.m1c.slow-construction",
  effect: (ctx) => Effect.gen(function* () {
    yield* Effect.addFinalizer(() =>
      Effect.promise(() => Bun.write(`${ctx.location.directory}/constructor-cleanup`, "done"))
        .pipe(Effect.asVoid),
    )
    yield* Effect.sleep("70 seconds")
    yield* Effect.promise(() => Bun.write(`${ctx.location.directory}/late-activation`, "unexpected"))
  }),
})
```

Expect INSTANCE_FAILED after the60s construction deadline and awaited cleanup
(separate5s bound), cleanup marker present, healthy-instance RPC usable, no
retained capacity/state for the failed instance. Check absence of late activation
after the original70s delay would have elapsed. Allow~90s case time. No real keys
or private protocol inspection. If teardown cannot settle, host exits nonzero;
construction gets at most one failure and no late success.
