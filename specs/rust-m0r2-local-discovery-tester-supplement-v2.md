# Public tester supplement v2 — LOCAL01–06

Four scenarios/17 first-cycle requests unchanged. Public composition:

```ts
const operation = Effect.gen(function* () {
  const server = yield* ServerProcess.start<never, never>(options)
  if (server.address._tag !== "TcpAddress") {
    return yield* Effect.die(new Error("Expected TCP address"))
  }
  const appPort = server.address.port
  const observations = yield* Effect.promise(async () => {
    // Await contracted HTTP work here,using appPort.
    return collectedObservations
  })
  return { appPort, observations }
}).pipe(
  Effect.ensuring(Effect.promise(async () => {
    // Await persistent scope-start marker publication here.
  })),
  Effect.scoped,
)
const result = await Effect.runPromise(operation)
```

Plain function* has no await; do not change it to async generator. Publish scope-end
on BOTH success/failure after actual runPromise settlement,before receiver cleanup.
Parent independently enforces persistent10s interval. Preserve primary error if
marker/cleanup also fails. server.shutdown waits; do not call/use it for disposal.
Scope completion closes server. Use result.appPort for post-close TCP refusal.
Validate/save Bun receiver port with typeof port === "number" before stop. Missing
or nonnumeric ports fail; no unsafe assertions/casts/any. Next reserved attempt2.
