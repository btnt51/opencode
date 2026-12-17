import { Effect } from "effect"
import { Plugin } from "@opencode/plugin/effect"

const sessionID = "@@SESSION_ID@@"
const enteredPath = "@@ENTERED_PATH@@"
const releasePath = "@@RELEASE_PATH@@"

export default Plugin.define({
  id: "fixture.vcs-callback-held-model",
  effect: (ctx) =>
    ctx.session.hook(
      "model.request",
      (event) => {
        if (event.sessionID !== sessionID || event.kind !== "primary") return Effect.void
        return Effect.gen(function* () {
          yield* Effect.promise(() => Bun.write(enteredPath, "entered"))
          while (!(yield* Effect.promise(() => Bun.file(releasePath).exists()))) {
            yield* Effect.promise(() => new Promise((resolve) => setTimeout(resolve, 25)))
          }
        })
      },
      { providerID: "native" },
    ),
})
