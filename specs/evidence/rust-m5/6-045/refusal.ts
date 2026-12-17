import { Credential, Integration, Plugin } from "@opencode/plugin/effect"
import { Effect } from "effect"
import { appendFile } from "node:fs/promises"

let refused = false

export default Plugin.define({
  id: "fixture.refusal",
  effect: (ctx) =>
    ctx.integration.transform((editor) => {
      const record = (event: string) =>
        Effect.promise(() => appendFile(ctx.location.directory + "/refresh-events.jsonl", JSON.stringify({ event }) + "\n"))
      const grant = (key: string, expires: number) =>
        Credential.OAuth.make({
          type: "oauth",
          methodID: Integration.MethodID.make("fixture-code"),
          access: "synthetic-access-" + key,
          refresh: "synthetic-refresh-" + key,
          expires,
        })
      editor.update("fixture-login", (integration) => {
        integration.name = "Fixture Login"
      })
      editor.method.update({
        integrationID: "fixture-login",
        method: { id: "fixture-code", type: "oauth", label: "Fixture Code" },
        authorize: () =>
          Effect.gen(function* () {
            yield* record("authorize")
            return {
              mode: "code" as const,
              url: "https://fixture.invalid/authorize",
              instructions: "Enter fixture code",
              callback: (code: string) =>
                Effect.gen(function* () {
                  yield* record("callback")
                  if (code === "expired") return grant("a", 1)
                  return yield* Effect.fail(new Error("Unexpected test code"))
                }),
            }
          }),
        refresh: (credential) =>
          Effect.gen(function* () {
            const expired = grant("a", 1)
            if (
              credential.access !== expired.access ||
              credential.refresh !== expired.refresh ||
              credential.expires !== expired.expires ||
              credential.methodID !== expired.methodID
            ) {
              yield* record("unexpected")
              return yield* Effect.fail(new Error("Unexpected test grant"))
            }
            if (!refused) {
              refused = true
              yield* record("refresh.denied")
              return yield* Effect.fail(new Error("Fixture refresh denied"))
            }
            yield* record("refresh.accepted")
            return grant("b", Date.now() + 3600000)
          }),
      })
    }),
})
