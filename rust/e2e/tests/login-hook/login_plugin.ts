import { Credential, Integration, Plugin } from "@opencode/plugin/effect"
import { Effect } from "effect"
import { appendFile } from "node:fs/promises"

export default Plugin.define({
  id: "fixture.login",
  effect: (ctx) =>
    ctx.integration.transform((editor) => {
      const record = (event: string, code?: string) =>
        Effect.promise(() => appendFile(ctx.location.directory + "/login-events.jsonl", JSON.stringify({ event, code }) + "\n"))
      editor.update("fixture-login", (integration) => {
        integration.name = "Fixture Login"
      })
      editor.method.update({
        integrationID: "fixture-login",
        method: { id: "fixture-code", type: "oauth", label: "Fixture Code" },
        authorize: () =>
          Effect.gen(function* () {
            yield* record("authorize")
            yield* Effect.addFinalizer(() => record("attempt.closed"))
            return {
              mode: "code" as const,
              url: "https://fixture.invalid/authorize",
              instructions: "Enter fixture-code",
              callback: (code: string) =>
                Effect.gen(function* () {
                  yield* record("callback", code)
                  return Credential.OAuth.make({
                    type: "oauth",
                    methodID: Integration.MethodID.make("fixture-code"),
                    access: "fixture-access-secret",
                    refresh: "fixture-refresh-secret",
                    expires: 4102444800000,
                  })
                }),
            }
          }),
      })
    }),
})
