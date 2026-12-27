import { appendFileSync } from "node:fs"
import { appendFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin/effect"
import { Command } from "@opencode/schema/command"
import { Location } from "@opencode/schema/location"
import { Effect, Schema } from "effect"

const catalog = Location.response(Schema.Array(Command.Info))
const definition = Rpc.define({
  id: "fixture.agent-context.a43",
  methods: {
    baseline: { input: Schema.Unknown, output: catalog },
    read: { input: Schema.Unknown, output: catalog },
    calls: { input: Schema.Unknown, output: Schema.Array(Schema.String) },
    reload: {
      input: Schema.Unknown,
      output: Schema.Struct({ calls: Schema.Array(Schema.String), isUndefined: Schema.Boolean }),
    },
    disposeB: { input: Schema.Unknown, output: catalog },
    disposeA: { input: Schema.Unknown, output: catalog },
  },
  events: {},
})

export default Plugin.define({
  id: "fixture.agent-context.a43",
  effect: (ctx) => Effect.gen(function* () {
    yield* Effect.addFinalizer(() => Effect.promise(() =>
      appendFile(`${ctx.location.directory}/a43-marker`, "finalized\n")
    ))
    const baseline = yield* ctx.command.list()
    const calls: string[] = []
    let revision = 0
    const description = (text: string) => revision === 0 ? text : `${text} v${revision}`
    const execute = () => {
      appendFileSync(`${ctx.location.directory}/a43-executed`, "executed\n")
      return Effect.void
    }
    const a = yield* ctx.command.transform((editor) => {
      calls.push("A")
      editor.add({ name: "dc-command", description: description("fixture command"), execute })
    })
    const b = yield* ctx.command.transform((editor) => {
      calls.push("B")
      editor.add({ name: "dc-b", description: description("second command"), execute })
    })

    yield* ctx.rpc.register(definition, {
      baseline: () => Effect.succeed(baseline),
      read: () => ctx.command.list().pipe(Effect.orDie),
      calls: () => Effect.succeed([...calls]),
      reload: () => Effect.gen(function* () {
        revision += 1
        calls.length = 0
        const result = yield* ctx.command.reload()
        return { calls: [...calls], isUndefined: result === undefined }
      }).pipe(Effect.orDie),
      disposeB: () => Effect.gen(function* () {
        yield* b.dispose
        return yield* ctx.command.list()
      }).pipe(Effect.orDie),
      disposeA: () => Effect.gen(function* () {
        yield* a.dispose
        return yield* ctx.command.list()
      }).pipe(Effect.orDie),
    })
  }).pipe(Effect.orDie),
})
