import { appendFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin/effect"
import { Location } from "@opencode/schema/location"
import { Skill } from "@opencode/schema/skill"
import { Effect, Schema } from "effect"

const id = "fixture.agent-context.a63"
const catalog = Location.response(Schema.Array(Skill.Info))
const journal = Schema.Array(Schema.String)
const skill = Schema.decodeUnknownSync(Skill.Info)
const definition = Rpc.define({
  id,
  methods: {
    baseline: { input: Schema.Unknown, output: catalog },
    read: { input: Schema.Unknown, output: catalog },
    scoped: { input: Schema.Unknown, output: catalog },
    calls: { input: Schema.Unknown, output: journal },
    reload: {
      input: Schema.Unknown,
      output: Schema.Struct({ calls: journal, isUndefined: Schema.Boolean }),
    },
    disposeB: { input: Schema.Unknown, output: journal },
    disposeA: { input: Schema.Unknown, output: journal },
    status: { input: Schema.Unknown, output: Schema.String },
  },
  events: {},
})

export default Plugin.define({
  id,
  effect: (ctx) => Effect.gen(function* () {
    yield* Effect.addFinalizer(() => Effect.promise(() =>
      appendFile(`${ctx.location.directory}/a63-marker`, "finalized\n")
    ))
    const baseline = yield* ctx.skill.list()
    const calls: string[] = []
    const a = yield* ctx.skill.transform((editor) => {
      calls.push("A")
      editor.add(skill({ id: "zz-first", name: "ZZ First", path: "/tmp/zz-first/SKILL.md", content: "first" }))
    })
    const b = yield* ctx.skill.transform((editor) => {
      calls.push("B")
      editor.add(skill({ id: "aa-second", name: "AA Second", path: "/tmp/aa-second/SKILL.md", content: "second" }))
    })
    yield* ctx.rpc.register(definition, {
      baseline: () => Effect.succeed(baseline),
      read: () => ctx.skill.list().pipe(Effect.orDie),
      scoped: () => Effect.scoped(Effect.gen(function* () {
        yield* ctx.skill.transform((editor) => {
          calls.push("temporary")
          editor.add(skill({
            id: "temporary",
            name: "Temporary",
            path: "/tmp/temporary/SKILL.md",
            content: "scoped",
          }))
        })
        return yield* ctx.skill.list()
      })).pipe(Effect.orDie),
      calls: () => Effect.succeed([...calls]),
      reload: () => Effect.gen(function* () {
        calls.length = 0
        const result = yield* ctx.skill.reload()
        return { calls: [...calls], isUndefined: result === undefined }
      }).pipe(Effect.orDie),
      disposeB: () => Effect.gen(function* () {
        yield* b.dispose
        return [...calls]
      }).pipe(Effect.orDie),
      disposeA: () => Effect.gen(function* () {
        yield* a.dispose
        return [...calls]
      }).pipe(Effect.orDie),
      status: () => Effect.gen(function* () {
        const result = yield* ctx.plugin.list()
        return result.data.find((plugin) => plugin.id === id)?.state.status ?? "missing"
      }).pipe(Effect.orDie),
    })
  }).pipe(Effect.orDie),
})
