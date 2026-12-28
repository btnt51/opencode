import { existsSync } from "node:fs"
import { appendFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin/effect"
import { Location } from "@opencode/schema/location"
import { Skill } from "@opencode/schema/skill"
import { Deferred, Effect, Fiber, Schema } from "effect"

const skill = Schema.decodeUnknownSync(Skill.Info)
const catalog = Location.response(Schema.Array(Skill.Info))
const counts = Schema.Struct({ primary: Schema.Number, error: Schema.Number, interrupt: Schema.Number })
const definition = Rpc.define({
  id: "fixture.agent-context.a64",
  methods: {
    baseline: { input: Schema.Unknown, output: catalog },
    read: { input: Schema.Unknown, output: catalog },
    status: { input: Schema.Unknown, output: Schema.String },
    failScope: {
      input: Schema.Unknown,
      output: Schema.Struct({ inside: catalog, message: Schema.String }),
    },
    interruptScope: { input: Schema.Unknown, output: catalog },
    reload: {
      input: Schema.Unknown,
      output: Schema.Struct({ isUndefined: Schema.Boolean, before: counts, after: counts }),
    },
  },
  events: {},
})

export default Plugin.define({
  id: "fixture.agent-context.a64",
  effect: (ctx) => Effect.gen(function* () {
    const marker = (name: string) => Effect.addFinalizer(() => Effect.promise(() =>
      appendFile(`${ctx.location.directory}/a64-${name}-marker`, "finalized\n")
    ))
    yield* marker("owner")
    const baseline = yield* ctx.skill.list()
    const calls = { primary: 0, error: 0, interrupt: 0 }
    yield* ctx.skill.transform((editor) => {
      calls.primary += 1
      editor.add(skill({
        id: "a64-primary",
        name: "Primary",
        path: "/tmp/a64-primary/SKILL.md",
        content: "persistent",
      }))
    })

    const temporary = (scope: "error" | "interrupt") => Effect.gen(function* () {
      yield* marker(scope)
      const name = `a64-${scope}-temporary`
      yield* ctx.skill.transform((editor) => {
        calls[scope] += 1
        editor.add(skill({ id: name, name: "Temporary", path: `/tmp/${name}/SKILL.md`, content: scope }))
      })
      const inside = yield* ctx.skill.list()
      if (existsSync(`${ctx.location.directory}/a64-${scope}-marker`)) {
        return yield* Effect.die(new Error(`Premature finalization of ${scope} scope`))
      }
      return inside
    }).pipe(Effect.orDie)

    yield* ctx.rpc.register(definition, {
      baseline: () => Effect.succeed(baseline),
      read: () => ctx.skill.list().pipe(Effect.orDie),
      status: () => Effect.gen(function* () {
        const result = yield* ctx.plugin.list()
        return result.data.find((plugin) => plugin.id === "fixture.agent-context.a64")?.state.status ?? "missing"
      }).pipe(Effect.orDie),
      failScope: () => Effect.gen(function* () {
        let inside = baseline
        const error = yield* Effect.flip(Effect.scoped(Effect.gen(function* () {
          inside = yield* temporary("error")
          return yield* Effect.fail(new Error("A64 scope failure"))
        })))
        return { inside, message: error.message }
      }),
      interruptScope: () => Effect.gen(function* () {
        const ready = yield* Deferred.make<typeof baseline>()
        const fiber = yield* Effect.forkChild(Effect.scoped(Effect.gen(function* () {
          yield* Deferred.complete(ready, temporary("interrupt"))
          yield* Effect.never
        })))
        const inside = yield* Deferred.await(ready)
        if (!inside.data.some((entry) => entry.id === "a64-interrupt-temporary")) {
          return yield* Effect.die(new Error("Temporary skill missing before interruption"))
        }
        yield* Fiber.interrupt(fiber)
        return inside
      }),
      reload: () => Effect.gen(function* () {
        const before = { ...calls }
        const result = yield* ctx.skill.reload()
        return { isUndefined: result === undefined, before, after: { ...calls } }
      }).pipe(Effect.orDie),
    })
  }).pipe(Effect.orDie),
})
