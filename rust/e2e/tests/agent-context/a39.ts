import { appendFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin/effect"
import { Command } from "@opencode/schema/command"
import { Location } from "@opencode/schema/location"
import { Effect, Schema } from "effect"

const catalog = Schema.Struct({
  list: Location.response(Schema.Array(Command.Info)),
  executed: Schema.Boolean,
})
const definition = Rpc.define({
  id: "fixture.agent-context.a39",
  methods: {
    baseline: { input: Schema.Unknown, output: catalog },
    read: { input: Schema.Unknown, output: catalog },
    disposeTransform: { input: Schema.Unknown, output: catalog },
  },
  events: {},
})

export default Plugin.define({
  id: "fixture.agent-context.a39",
  effect: (ctx) => Effect.gen(function* () {
    yield* Effect.addFinalizer(() => Effect.promise(() =>
      appendFile(`${ctx.location.directory}/a39-marker`, "finalized\n")
    ))
    let executed = false
    const execute = () => {
      executed = true
      return Effect.void
    }
    yield* ctx.command.transform((editor) => {
      editor.add({ name: "a39-z", description: "first persistent command", execute })
      editor.add({ name: "a39-a", description: "second persistent command", execute })
    })
    const read = () => ctx.command.list().pipe(
      Effect.map((list) => ({ list, executed })),
      Effect.orDie,
    )
    const baseline = yield* read()
    const registration = yield* ctx.command.transform((editor) => {
      editor.add({ name: "dc-command", description: "fixture command", execute })
    })
    yield* ctx.rpc.register(definition, {
      baseline: () => Effect.succeed(baseline),
      read,
      disposeTransform: () => Effect.gen(function* () {
        yield* registration.dispose
        return yield* read()
      }).pipe(Effect.orDie),
    })
  }).pipe(Effect.orDie),
})
