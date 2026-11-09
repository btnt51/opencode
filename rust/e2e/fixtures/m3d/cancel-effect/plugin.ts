import { appendFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin/effect"
import { Effect, Schema } from "effect"

const directory = "__CANCEL_FIXTURE_DIRECTORY__"
const rpc = Rpc.define({
  id: "fixture.m3d.cancel.effect",
  methods: { hold: { input: Schema.Unknown, output: Schema.Unknown } },
  events: {},
})

export default Plugin.define({
  id: "fixture.m3d.cancel.effect",
  effect: (ctx) => Effect.gen(function* () {
    yield* ctx.session.hook("retry", (event) => Effect.gen(function* () {
      yield* Effect.promise(() => appendFile(`${directory}/markers.jsonl`, JSON.stringify({ kind: "work-entered", sessionID: event.sessionID }) + "\n"))
      while (!(yield* Effect.promise(() => Bun.file(`${directory}/work-release`).exists()))) {
        yield* Effect.sleep("10 millis")
      }
      event.decision = { retry: false }
    }).pipe(Effect.ensuring(Effect.gen(function* () {
      yield* Effect.promise(() => appendFile(`${directory}/markers.jsonl`, JSON.stringify({ kind: "finalizer-entered" }) + "\n"))
      while (!(yield* Effect.promise(() => Bun.file(`${directory}/cleanup-release`).exists()))) {
        yield* Effect.sleep("10 millis")
      }
      yield* Effect.promise(() => appendFile(`${directory}/markers.jsonl`, JSON.stringify({ kind: "cleanup-complete" }) + "\n"))
    }))), { providerID: "native" })
    yield* ctx.rpc.register(rpc, {
      hold: () => Effect.gen(function* () {
        yield* Effect.promise(() => appendFile(`${directory}/markers.jsonl`, JSON.stringify({ kind: "ordinary-entered" }) + "\n"))
        while (!(yield* Effect.promise(() => Bun.file(`${directory}/ordinary-release`).exists()))) {
          yield* Effect.sleep("10 millis")
        }
        yield* Effect.promise(() => appendFile(`${directory}/markers.jsonl`, JSON.stringify({ kind: "ordinary-complete" }) + "\n"))
        return { done: true }
      }),
    })
  }),
})
