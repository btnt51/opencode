import { appendFileSync } from "node:fs"
import { appendFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin/effect"
import { Command } from "@opencode/schema/command"
import { Location } from "@opencode/schema/location"
import { Deferred, Effect, Fiber, Schema } from "effect"

const catalog = Location.response(Schema.Array(Command.Info))
const definition = Rpc.define({
  id: "fixture.agent-context.a52",
  methods: {
    baseline: { input: Schema.Unknown, output: catalog },
    read: { input: Schema.Unknown, output: catalog },
    failScope: {
      input: Schema.Unknown,
      output: Schema.Struct({ inside: catalog, message: Schema.String, after: catalog }),
    },
    interruptScope: {
      input: Schema.Unknown,
      output: Schema.Struct({ inside: catalog, after: catalog }),
    },
    checks: {
      input: Schema.Unknown,
      output: Schema.Struct({
        primary: Schema.Array(Schema.Boolean),
        temporary: Schema.Array(Schema.Boolean),
      }),
    },
    reload: { input: Schema.Unknown, output: Schema.Boolean },
  },
  events: {},
})

export default Plugin.define({
  id: "fixture.agent-context.a52",
  effect: (ctx) => Effect.gen(function* () {
    const marker = (name: string) => Effect.addFinalizer(() => Effect.promise(() =>
      appendFile(`${ctx.location.directory}/a52-${name}-marker`, "finalized\n")
    ))
    yield* marker("owner")
    const baseline = yield* ctx.command.list()
    const primary: boolean[] = []
    const temporary: boolean[] = []
    const contents = (map: unknown, description: string) =>
      map instanceof Map && map.get("a52-x")?.description === description && map.get("a52-y")?.description === "other"
    const execute = () => {
      appendFileSync(`${ctx.location.directory}/a52-executed`, "executed\n")
      return Effect.void
    }
    yield* ctx.command.transform((editor) => {
      const first: unknown = editor.add({ name: "a52-x", description: "first", execute })
      primary.push(first instanceof Map && first.has("a52-x"))
      const other: unknown = editor.add({ name: "a52-y", description: "other", execute })
      primary.push(other instanceof Map && other.has("a52-y") && first === other && contents(other, "first"))
    })
    const replace = (scope: string) => Effect.gen(function* () {
      yield* marker(scope)
      yield* ctx.command.transform((editor) => {
        const second: unknown = editor.add({ name: "a52-x", description: "second", execute })
        temporary.push(second instanceof Map && second.has("a52-x") && contents(second, "second"))
      })
      return yield* ctx.command.list()
    }).pipe(Effect.orDie)

    yield* ctx.rpc.register(definition, {
      baseline: () => Effect.succeed(baseline),
      read: () => ctx.command.list().pipe(Effect.orDie),
      checks: () => Effect.succeed({ primary: [...primary], temporary: [...temporary] }),
      failScope: () => Effect.gen(function* () {
        let inside = baseline
        const error = yield* Effect.flip(Effect.scoped(Effect.gen(function* () {
          inside = yield* replace("error")
          return yield* Effect.fail(new Error("A52 scope failure"))
        })))
        const after = yield* ctx.command.list()
        return { inside, message: error.message, after }
      }).pipe(Effect.orDie),
      interruptScope: () => Effect.gen(function* () {
        const ready = yield* Deferred.make<typeof baseline>()
        const fiber = yield* Effect.forkChild(Effect.scoped(Effect.gen(function* () {
          yield* Deferred.complete(ready, replace("interrupt"))
          yield* Effect.never
        })))
        const inside = yield* Deferred.await(ready)
        yield* Fiber.interrupt(fiber)
        const after = yield* ctx.command.list()
        return { inside, after }
      }).pipe(Effect.orDie),
      reload: () => ctx.command.reload().pipe(Effect.map((result) => result === undefined), Effect.orDie),
    })
  }).pipe(Effect.orDie),
})
