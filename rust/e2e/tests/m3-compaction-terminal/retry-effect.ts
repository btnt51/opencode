import { appendFile, readFile } from "node:fs/promises"
import { Plugin } from "@opencode/plugin/effect"
import { Effect } from "effect"

const directory = "__M3_TERMINAL_DIRECTORY__"

export default Plugin.define({
  id: "fixture.terminal-retry",
  effect: (ctx) => Effect.gen(function* () {
    yield* ctx.session.hook("retry", (event) => Effect.gen(function* () {
      const policy = yield* Effect.promise(() => readFile(`${ctx.location.directory}/retry-mode.txt`, "utf8").catch(() => "retry"))
      const proposed = { ...event.decision }
      yield* Effect.promise(() => appendFile(`${directory}/retry-events.jsonl`, JSON.stringify({
        sessionID: event.sessionID,
        agent: event.agent,
        model: event.model,
        attempt: event.attempt,
        error: event.error,
        decision: proposed,
      }) + "\n"))
      if (event.attempt >= 2 && event.error.type === "provider.rate-limit" && policy === "deny") {
        event.decision = { retry: false }
      } else if (event.attempt >= 2 && event.error.type === "provider.rate-limit" && proposed.retry) {
        event.decision = { retry: true, delay: policy === "wait" ? 2000 : 0 }
      }
      if (JSON.stringify(event.decision) !== JSON.stringify(proposed)) {
        yield* Effect.promise(() => appendFile(`${directory}/retry-events.jsonl`, JSON.stringify({
          sessionID: event.sessionID,
          agent: event.agent,
          model: event.model,
          attempt: event.attempt,
          decision: event.decision,
          kind: "mutated",
        }) + "\n"))
      }
    }), { providerID: "native" })
  }),
})
