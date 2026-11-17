# Public clarification v1b — actual disposal placement

Twelve cases/v1a unchanged. Putstartfinalizer INSIDE both layerproviders:

```ts
const inLocation = Effect.gen(function* () {
  yield* Plugin.awaitActivation
  // Contracted public case.
}).pipe(Effect.ensuring(Effect.promise(async () => {
  await append("before-app-disposal")
})))
const operation = Effect.gen(function* () {
  const locations = yield* LocationServiceMap.Service
  return yield* inLocation.pipe(Effect.provide(locations.get(ref)))
}).pipe(Effect.provide(application), Effect.scoped)
const settled = await Effect.runPromise(operation.pipe(Effect.exit))
await append("after-app-disposal")
```

StartbeforeLocationproviderrelease andouterapplicationdisposal; neveroutsideeither
Effect.provide. Effect.exit wrapsthe FULLY scopedoperation;settledrepresentsactual
success/failure,includingdisposal failure. OuterExitSuccess uses settled.value;
innercaseEffect.result uses outcome.success/outcome.failure. Do not confuse them.
Publishendaftersettlementbothpaths;retainoperationfailure andmarkerwritefailure
separately,no privatecauses/stacks. Existingevent/at/pid UTCISOJSONL format. Unexpected
acquisitionfailure beforelocationbody isfailedcase/incompletemarkers;nevermanufacture
laterstarttimestamp. Nooracle/type/prodchange isintroducedby thisclarification.
