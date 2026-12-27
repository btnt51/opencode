import { appendFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin/effect"
import { Command } from "@opencode/schema/command"
import { Location } from "@opencode/schema/location"
import { Effect, Schema } from "effect"

const definition = Rpc.define({
  id: "fixture.agent-context.a40.healthy",
  methods: {
    read: { input: Schema.Unknown, output: Location.response(Schema.Array(Command.Info)) },
    reload: { input: Schema.Unknown, output: Schema.Boolean },
    plugins: {
      input: Schema.Unknown,
      output: Schema.Array(Schema.Struct({ id: Schema.String, status: Schema.String, error: Schema.String })),
    },
  },
  events: {},
})

export default Plugin.define({
  id: "fixture.agent-context.a40.healthy",
  effect: (ctx) => Effect.gen(function* () {
    yield* Effect.addFinalizer(() => Effect.promise(() =>
      appendFile(`${ctx.location.directory}/a40-healthy-marker`, "finalized\n")
    ))
    yield* ctx.command.transform((editor) => {
      editor.add({ name: "dc-command", description: "fixture command", execute: () => Effect.void })
    })
    yield* ctx.rpc.register(definition, {
      read: () => ctx.command.list().pipe(Effect.orDie),
      reload: () => ctx.command.reload().pipe(Effect.map((result) => result === undefined), Effect.orDie),
      plugins: () => Effect.gen(function* () {
        const result = yield* ctx.plugin.list()
        return result.data.flatMap((plugin) => {
          if (plugin.id !== "fixture.agent-context.a40.broken") return []
          return [{
            id: plugin.id,
            status: plugin.state.status,
            error: plugin.state.status === "failed" ? plugin.state.error ?? "" : "",
          }]
        })
      }).pipe(Effect.orDie),
    })
  }).pipe(Effect.orDie),
})
