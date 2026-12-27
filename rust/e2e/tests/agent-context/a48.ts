import { appendFileSync } from "node:fs"
import { appendFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin/effect"
import { Command } from "@opencode/schema/command"
import { Location } from "@opencode/schema/location"
import { Deferred, Effect, Fiber, Schema } from "effect"

const catalog = Location.response(Schema.Array(Command.Info))
const definition = Rpc.define({
  id: "fixture.agent-context.a48",
  methods: {
    baseline: { input: Schema.Unknown, output: catalog },
    read: { input: Schema.Unknown, output: catalog },
    failScope: {
      input: Schema.Unknown,
      output: Schema.Struct({ visibleInside: Schema.Boolean, message: Schema.String }),
    },
    interruptScope: { input: Schema.Unknown, output: Schema.Boolean },
    reload: {
      input: Schema.Unknown,
      output: Schema.Struct({ isUndefined: Schema.Boolean, temporaryCalls: Schema.Array(Schema.String) }),
    },
  },
  events: {},
})

export default Plugin.define({
  id: "fixture.agent-context.a48",
  effect: (ctx) => Effect.gen(function* () {
    const marker = (name: string) => Effect.addFinalizer(() => Effect.promise(() =>
      appendFile(`${ctx.location.directory}/a48-${name}-marker`, "finalized\n")
    ))
    yield* marker("owner")
    const baseline = yield* ctx.command.list()
    const execute = () => {
      appendFileSync(`${ctx.location.directory}/a48-executed`, "executed\n")
      return Effect.void
    }
    yield* ctx.command.transform((editor) => {
      editor.add({ name: "a48-primary", description: "Primary", execute })
    })

    const temporaryCalls: string[] = []
    const temporary = (scope: string) => Effect.gen(function* () {
      yield* marker(scope)
      const name = `a48-${scope}-temporary`
      yield* ctx.command.transform((editor) => {
        temporaryCalls.push(name)
        editor.add({ name, description: "Temporary", execute })
      })
      const list = yield* ctx.command.list()
      return list.data.some((command) => command.name === name)
    }).pipe(Effect.orDie)

    yield* ctx.rpc.register(definition, {
      baseline: () => Effect.succeed(baseline),
      read: () => ctx.command.list().pipe(Effect.orDie),
      failScope: () => Effect.gen(function* () {
        let visibleInside = false
        const error = yield* Effect.flip(Effect.scoped(Effect.gen(function* () {
          visibleInside = yield* temporary("error")
          return yield* Effect.fail(new Error("A48 scope failure"))
        })))
        return { visibleInside, message: error.message }
      }),
      interruptScope: () => Effect.gen(function* () {
        const ready = yield* Deferred.make<boolean>()
        const fiber = yield* Effect.forkChild(Effect.scoped(Effect.gen(function* () {
          const visible = yield* temporary("interrupt")
          yield* Deferred.succeed(ready, visible)
          yield* Effect.never
        })))
        const visibleInside = yield* Deferred.await(ready)
        yield* Fiber.interrupt(fiber)
        return visibleInside
      }),
      reload: () => Effect.gen(function* () {
        temporaryCalls.length = 0
        const result = yield* ctx.command.reload()
        return { isUndefined: result === undefined, temporaryCalls: [...temporaryCalls] }
      }).pipe(Effect.orDie),
    })
  }).pipe(Effect.orDie),
})
