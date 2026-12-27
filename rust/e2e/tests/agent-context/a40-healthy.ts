import { appendFileSync } from "node:fs"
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
    refresh: { input: Schema.Unknown, output: Schema.String },
    calls: { input: Schema.Unknown, output: Schema.Number },
    plugins: {
      input: Schema.Unknown,
      output: Schema.Array(Schema.Struct({
        id: Schema.String,
        status: Schema.String,
        error: Schema.optional(Schema.String),
      })),
    },
  },
  events: {},
})

export default Plugin.define({
  id: "fixture.agent-context.a40.healthy",
  effect: (ctx) => Effect.gen(function* () {
    let calls = 0
    let description = "fixture command"
    const execute = () => {
      appendFileSync(`${ctx.location.directory}/a40-executed`, "healthy\n")
      return Effect.void
    }
    yield* Effect.addFinalizer(() => Effect.promise(() =>
      appendFile(`${ctx.location.directory}/a40-healthy-marker`, "finalized\n")
    ))
    yield* ctx.command.transform((editor) => {
      calls += 1
      editor.add({ name: "dc-command", description, execute })
    })
    yield* ctx.rpc.register(definition, {
      read: () => ctx.command.list().pipe(Effect.orDie),
      reload: () => ctx.command.reload().pipe(Effect.map((result) => result === undefined), Effect.orDie),
      refresh: () => Effect.sync(() => {
        description = "refreshed command"
        calls = 0
        return "ready"
      }),
      calls: () => Effect.succeed(calls),
      plugins: () => Effect.gen(function* () {
        const result = yield* ctx.plugin.list()
        return result.data.flatMap((plugin) => {
          if (plugin.id !== "fixture.agent-context.a40.broken" && plugin.id !== "fixture.agent-context.a40.healthy") {
            return []
          }
          const state = { id: plugin.id, status: plugin.state.status }
          return [plugin.state.status === "failed" ? { ...state, error: plugin.state.error ?? "" } : state]
        })
      }).pipe(Effect.orDie),
    })
  }).pipe(Effect.orDie),
})
