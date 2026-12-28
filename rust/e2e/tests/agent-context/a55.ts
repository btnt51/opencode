import { appendFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin/effect"
import { Location } from "@opencode/schema/location"
import { Skill } from "@opencode/schema/skill"
import { Effect, Schema } from "effect"

const id = "fixture.agent-context.a55"
const catalog = Location.response(Schema.Array(Skill.Info))
const counter = Schema.Struct({ calls: Schema.Number })
const skill = Schema.decodeUnknownSync(Skill.Info)
const definition = Rpc.define({
  id,
  methods: {
    baseline: { input: Schema.Unknown, output: catalog },
    read: { input: Schema.Unknown, output: catalog },
    calls: { input: Schema.Unknown, output: counter },
    reload: {
      input: Schema.Unknown,
      output: Schema.Struct({ calls: Schema.Number, isUndefined: Schema.Boolean }),
    },
    disposeTransform: { input: Schema.Unknown, output: counter },
    status: { input: Schema.Unknown, output: Schema.String },
  },
  events: {},
})

export default Plugin.define({
  id,
  effect: (ctx) => Effect.gen(function* () {
    yield* Effect.addFinalizer(() => Effect.promise(() =>
      appendFile(`${ctx.location.directory}/a55-marker`, "finalized\n")
    ))
    yield* ctx.skill.transform((editor) => {
      editor.add(skill({
        id: "zz-control",
        name: "ZZ Control",
        path: "/tmp/zz-control/SKILL.md",
        content: "control content",
      }))
    })
    const baseline = yield* ctx.skill.list()
    let calls = 0
    const registration = yield* ctx.skill.transform((editor) => {
      calls += 1
      editor.add(skill({
        id: "dc-skill",
        name: "DC Skill",
        path: "/tmp/dc-skill/SKILL.md",
        content: "fixture content",
      }))
    })

    yield* ctx.rpc.register(definition, {
      baseline: () => Effect.succeed(baseline),
      read: () => ctx.skill.list().pipe(Effect.orDie),
      calls: () => Effect.succeed({ calls }),
      reload: () => Effect.gen(function* () {
        const result = yield* ctx.skill.reload()
        return { calls, isUndefined: result === undefined }
      }).pipe(Effect.orDie),
      disposeTransform: () => Effect.gen(function* () {
        yield* registration.dispose
        return { calls }
      }).pipe(Effect.orDie),
      status: () => Effect.gen(function* () {
        const result = yield* ctx.plugin.list()
        return result.data.find((plugin) => plugin.id === id)?.state.status ?? "missing"
      }).pipe(Effect.orDie),
    })
  }).pipe(Effect.orDie),
})
