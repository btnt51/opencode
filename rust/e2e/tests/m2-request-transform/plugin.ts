import { appendFile, readFile, stat } from "node:fs/promises"
import { fileURLToPath } from "node:url"
import { Plugin } from "@opencode/plugin/effect"
import { Effect } from "effect"

const callback = (event) =>
        Effect.sync(() => {
          event.headers["x-pr-boundary"] = "PR_MODEL_HEADER"
        })
const directory = fileURLToPath(new URL(".", import.meta.url))

export default Plugin.define({
  id: "fixture.request-transform",
  effect: (ctx) => Effect.gen(function* () {
    const controlPath = `${directory}/control.json`
    const controlInfo = yield* Effect.promise(() => stat(controlPath))
    if (controlInfo.size > 4096) return yield* Effect.fail(new Error("test control exceeds limit"))
    const control = yield* Effect.promise(() => readFile(controlPath, "utf8").then(JSON.parse))
    let failed = false
    yield* ctx.session.hook("model.request", (event) => Effect.gen(function* () {
      if (!failed && control.mode === "throw") {
        failed = true
        return yield* Effect.fail(new Error("PRIVATE_TRANSFORM_FAILURE"))
      }
      if (!failed && control.mode === "invalid-url") {
        failed = true
        event.baseURL = "file:///private"
      }
      if (control.mode === "override-url") event.baseURL = control.overrideURL
      yield* callback(event)
    }), { providerID: "native" })
    yield* Effect.addFinalizer(() => Effect.promise(() => appendFile(`${directory}/observations.jsonl`, JSON.stringify({ event: "cleanup" }) + "\n")))
  }),
})
