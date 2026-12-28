import { appendFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin/effect"
import { Location } from "@opencode/schema/location"
import { Skill } from "@opencode/schema/skill"
import { Effect, Schema } from "effect"

const skill = Schema.decodeUnknownSync(Skill.Info)

const definition = Rpc.define({
  id: "fixture.agent-context.a56.healthy",
  methods: {
    read: { input: Schema.Unknown, output: Location.response(Schema.Array(Skill.Info)) },
    reload: { input: Schema.Unknown, output: Schema.Boolean },
    refresh: { input: Schema.Unknown, output: Schema.String },
    ping: { input: Schema.Unknown, output: Schema.String },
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
  id: "fixture.agent-context.a56.healthy",
  effect: (ctx) => Effect.gen(function* () {
    let content = "first"
    yield* Effect.addFinalizer(() => Effect.promise(() =>
      appendFile(`${ctx.location.directory}/a56-healthy-marker`, "finalized\n")
    ))
    yield* ctx.skill.transform((editor) => {
      editor.add(skill({ id: "dc-good", name: "DC Good", path: "/tmp/dc-good/SKILL.md", content }))
    })
    yield* ctx.rpc.register(definition, {
      read: () => ctx.skill.list().pipe(Effect.orDie),
      reload: () => ctx.skill.reload().pipe(Effect.map((result) => result === undefined), Effect.orDie),
      refresh: () => Effect.sync(() => {
        content = "second"
        return "ready"
      }),
      ping: () => Effect.succeed("pong"),
      plugins: () => Effect.gen(function* () {
        const result = yield* ctx.plugin.list()
        return result.data.flatMap((plugin) => {
          if (plugin.id !== "fixture.agent-context.a56.broken" && plugin.id !== "fixture.agent-context.a56.healthy") {
            return []
          }
          const state = { id: plugin.id, status: plugin.state.status }
          return [plugin.state.status === "failed" ? { ...state, error: plugin.state.error ?? "" } : state]
        })
      }).pipe(Effect.orDie),
    })
  }).pipe(Effect.orDie),
})
