import { appendFile } from "node:fs/promises"
import { Plugin } from "@opencode/plugin/effect"
import { Effect } from "effect"

const directory = "__M3D_TEMP_DIRECTORY__"

export default Plugin.define({
  id: "fixture.retry.effect",
  effect: (ctx) => Effect.gen(function* () {
    yield* ctx.session.hook("retry", (event) => Effect.gen(function* () {
      yield* Effect.promise(() => appendFile(`${directory}/events.jsonl`, JSON.stringify({
        kind: "entered", location: ctx.location.directory, event,
      }) + "\n"))
      while ((yield* Effect.promise(() => Bun.file(`${directory}/hold`).exists()))
        && !(yield* Effect.promise(() => Bun.file(`${directory}/release`).exists()))) {
        yield* Effect.sleep("10 millis")
      }
      event.decision = { retry: true, delay: Number.NaN }
      yield* Effect.promise(() => appendFile(`${directory}/events.jsonl`, JSON.stringify({
        kind: "mutated", sessionID: event.sessionID, attempt: event.attempt,
      }) + "\n"))
    }).pipe(Effect.ensuring(Effect.promise(() => appendFile(`${directory}/events.jsonl`, JSON.stringify({
      kind: "hook-exit", sessionID: event.sessionID, attempt: event.attempt,
    }) + "\n")))), { providerID: "native" })
    yield* Effect.addFinalizer(() => Effect.promise(() => appendFile(`${directory}/events.jsonl`, JSON.stringify({ kind: "cleanup" }) + "\n")))
  }),
})
