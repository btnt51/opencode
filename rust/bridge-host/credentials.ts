// Credential values travel only on the owner's private channel, never through plugin RPC.
type Reverse = (method: string, instance?: string, input?: unknown) => Promise<unknown>
export async function nativeCredentials(reverse: Reverse, instance: string, scope: string) {
  const { Effect, Layer, Schema } = await import("effect")
  const { Credential } = await import("../../packages/core/src/credential")
  const { Integration } = await import("@opencode/schema/integration")
  const { Bus } = await import("../../packages/core/src/bus")
  const { makeGlobalNode } = await import("../../packages/util/src/effect/app-node")
  const decodeAll = Schema.decodeUnknownSync(Schema.Array(Credential.Info))
  const all = (value: unknown) => Array.from(decodeAll(value))
  const one = Schema.decodeUnknownSync(Schema.NullOr(Credential.Info))
  const changed = Schema.decodeUnknownSync(Schema.NullOr(Schema.Struct({
    integrationID: Schema.String,
    switched: Schema.optionalKey(Schema.Boolean),
    labelChanged: Schema.optionalKey(Schema.Boolean),
    credentialID: Schema.optionalKey(Schema.NullOr(Schema.String)),
  })))
  const call = (method: string, input: Record<string, unknown> = {}) =>
    Effect.promise(() => reverse(method, instance, { ...input, scope }))
  const layer = Layer.effect(Credential.Service, Effect.gen(function* () {
    const bus = yield* Bus.Service
    return Credential.Service.of({
      all: () => call("credential.all").pipe(Effect.map(all)),
      list: (integrationID) => call("credential.list", { integrationID }).pipe(Effect.map(all)),
      get: (id) => call("credential.get", { id }).pipe(Effect.map((value) => one(value) ?? undefined)),
      create: (input) => Effect.gen(function* () {
        const credential = one(yield* call("credential.create", { ...input, id: Credential.ID.create(), label: input.label ?? "default" }))
        if (!credential) return yield* Effect.die(new Error("Credential storage failed"))
        yield* bus.publish(Credential.Event.Updated, {}, { global: true })
        yield* bus.publish(Credential.Event.Switched, { integrationID: credential.integrationID, credentialID: credential.id }, { global: true })
        return credential
      }),
      update: (id, updates) => Effect.gen(function* () {
        const result = changed(yield* call("credential.update", { id, updates }))
        if (result?.labelChanged) yield* bus.publish(Credential.Event.Updated, {}, { global: true })
      }),
      activate: (id) => Effect.gen(function* () {
        const result = changed(yield* call("credential.activate", { id }))
        if (!result?.switched) return
        yield* bus.publish(Credential.Event.Updated, {}, { global: true })
        yield* bus.publish(Credential.Event.Switched, { integrationID: Integration.ID.make(result.integrationID), credentialID: id }, { global: true })
      }),
      remove: (id) => Effect.gen(function* () {
        const result = changed(yield* call("credential.remove", { id }))
        if (!result) return
        yield* bus.publish(Credential.Event.Updated, {}, { global: true })
        if (result.switched) yield* bus.publish(Credential.Event.Switched, {
          integrationID: Integration.ID.make(result.integrationID),
          credentialID: result.credentialID ? Credential.ID.make(result.credentialID) : null,
        }, { global: true })
      }),
    })
  }))
  return Credential.node.replace(makeGlobalNode({ service: Credential.Service, layer, deps: [Bus.node] }))
}
