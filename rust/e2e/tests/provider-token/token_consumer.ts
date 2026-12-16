import { Effect } from "effect"
import { Plugin } from "@opencode/plugin/effect"

export default Plugin.define({
  id: "fixture.token-consumer",
  effect: (ctx) =>
    ctx.session.hook(
      "model.request",
      (event) =>
        Effect.gen(function* () {
          if (
            event.kind !== "primary" ||
            event.model.providerID !== "native" ||
            event.model.id !== "token-model" ||
            event.baseURL !== "http://127.0.0.1:49377/v1"
          ) {
            return
          }
          const connection = yield* ctx.integration.connection.active("fixture-login")
          if (!connection) return
          const credential = yield* ctx.integration.connection.resolve(connection)
          if (credential?.type !== "oauth") return
          event.headers.authorization = "Bearer " + credential.access
        }),
      { providerID: "native" },
    ),
})
