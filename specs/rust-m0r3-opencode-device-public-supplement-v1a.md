# Public supplement v1a — OC01–OC06

Same sixcases/wire/store oracles. connection.resolve returns Effect<Credential.Value|
undefined,Integration.Authorization>, not storedInfo. Serialize undefined null. Register
cancel immediately aftersuccessconnect; guaranteedfinalizationonce forany lateroutcome,
includingterminalstatus. Cancelrecords definedin DTO; no credentialremoval implied.

Markerfinalizerhasnevertypedfailure:
```ts
Effect.ensuring(Effect.gen(function* () {
  const marker = yield* Effect.tryPromise({
    try: () => appendLifecycle("before-app-disposal"),
    catch: error => ownedError(error, "scope-start-marker"),
  }).pipe(Effect.result)
  if (marker._tag === "Failure") retainCleanupError(marker.failure)
}))
```
Functionsareownedfixtureops. Recorderror withoutthrow; finalvalidationfails. Endmarker
onlyafteractualscopedsettlement. Nevermanufacturemissingstart.
