# Public supplement v1c — unchanged Console OC01–06

After Effect.result Failure read connected.failure._tag and connected.failure.message
(and same for refreshed.failure). No intermediate .error. Never serialize .cause.

Canonical nesting:
```ts
const inLocation = caseEffect.pipe(Effect.ensuring(markerFinalizer))
const graph = Effect.gen(function* () {
  const locations = yield* LocationServiceMap.Service
  return yield* inLocation.pipe(Effect.provide(locations.get(ref)))
}).pipe(Effect.provide(application), Effect.scoped)
const settled = await Effect.runPromise(Effect.exit(graph))
await appendLifecycle("after-app-disposal")
```
Marker finalizer consumes tryPromise result, records failure and returns void (v1a).
locations.get(ref) is a Layer. Exit Success.value; Failure.cause is never serialized.
Unexpected graph failure becomes existing sanitized outer ErrorRecord, with cleanup
preserved. Driver registration/parent paths: evidence/<case>.spawn.json and
 evidence/<case>.parent.json. No six-case/21request or other oracle changes.
