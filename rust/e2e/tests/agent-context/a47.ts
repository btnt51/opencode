import { appendFileSync, existsSync, readFileSync } from "node:fs"
import { appendFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin/effect"
import { Command } from "@opencode/schema/command"
import { Location } from "@opencode/schema/location"
import { Effect, Schema } from "effect"

const catalog = Location.response(Schema.Array(Command.Info))
const definition = Rpc.define({
  id: "fixture.agent-context.a47",
  methods: {
    baseline: { input: Schema.Unknown, output: catalog },
    inside: { input: Schema.Unknown, output: catalog },
    scopeMarker: {
      input: Schema.Unknown,
      output: Schema.Struct({ absentInside: Schema.Boolean, finalizedAfter: Schema.Boolean }),
    },
    read: { input: Schema.Unknown, output: catalog },
    dispose: { input: Schema.Unknown, output: catalog },
    reload: { input: Schema.Unknown, output: Schema.Boolean },
  },
  events: {},
})

export default Plugin.define({
  id: "fixture.agent-context.a47",
  effect: (ctx) => Effect.gen(function* () {
    yield* Effect.addFinalizer(() => Effect.promise(() =>
      appendFile(`${ctx.location.directory}/a47-marker`, "finalized\n")
    ))
    const baseline = yield* ctx.command.list()
    const execute = () => {
      appendFileSync(`${ctx.location.directory}/a47-executed`, "executed\n")
      return Effect.void
    }
    yield* ctx.command.transform((editor) => {
      editor.add({ name: "a47-primary", description: "Primary", execute })
    })
    const registration = yield* ctx.command.transform((editor) => {
      editor.add({ name: "a47-registered", description: "Registered", execute })
    })
    const marker = `${ctx.location.directory}/a47-scope-marker`
    const inside = yield* Effect.scoped(Effect.gen(function* () {
      yield* Effect.addFinalizer(() => Effect.promise(() => appendFile(marker, "finalized\n")))
      yield* ctx.command.transform((editor) => {
        editor.add({ name: "a47-temporary", description: "Temporary", execute })
      })
      const list = yield* ctx.command.list()
      return { list, absentInside: !existsSync(marker) }
    }))
    const finalizedAfter = existsSync(marker) && readFileSync(marker, "utf8") === "finalized\n"

    yield* ctx.rpc.register(definition, {
      baseline: () => Effect.succeed(baseline),
      inside: () => Effect.succeed(inside.list),
      scopeMarker: () => Effect.succeed({ absentInside: inside.absentInside, finalizedAfter }),
      read: () => ctx.command.list().pipe(Effect.orDie),
      dispose: () => Effect.gen(function* () {
        yield* registration.dispose
        return yield* ctx.command.list()
      }).pipe(Effect.orDie),
      reload: () => ctx.command.reload().pipe(Effect.map((result) => result === undefined), Effect.orDie),
    })
  }).pipe(Effect.orDie),
})
