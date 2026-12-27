import { appendFileSync } from "node:fs"
import { appendFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin/effect"
import { Command } from "@opencode/schema/command"
import { Location } from "@opencode/schema/location"
import { Effect, Schema } from "effect"

const catalog = Location.response(Schema.Array(Command.Info))
const definition = Rpc.define({
  id: "fixture.agent-context.a51",
  methods: {
    baseline: { input: Schema.Unknown, output: catalog },
    before: { input: Schema.Unknown, output: catalog },
    inside: { input: Schema.Unknown, output: catalog },
    read: { input: Schema.Unknown, output: catalog },
    checks: {
      input: Schema.Unknown,
      output: Schema.Struct({
        x: Schema.Array(Schema.Boolean),
        y: Schema.Array(Schema.Boolean),
        replacement: Schema.Array(Schema.Boolean),
      }),
    },
    reload: { input: Schema.Unknown, output: Schema.Boolean },
  },
  events: {},
})

export default Plugin.define({
  id: "fixture.agent-context.a51",
  effect: (ctx) => Effect.gen(function* () {
    yield* Effect.addFinalizer(() => Effect.promise(() =>
      appendFile(`${ctx.location.directory}/a51-marker`, "finalized\n")
    ))
    const baseline = yield* ctx.command.list()
    const x: boolean[] = []
    const y: boolean[] = []
    const replacement: boolean[] = []
    const execute = () => {
      appendFileSync(`${ctx.location.directory}/a51-executed`, "executed\n")
      return Effect.void
    }
    yield* ctx.command.transform((editor) => {
      const first: unknown = editor.add({ name: "a51-x", description: "first", execute })
      x.push(first instanceof Map && first.has("a51-x"))
      const other: unknown = editor.add({ name: "a51-y", description: "other", execute })
      y.push(other instanceof Map && other.has("a51-y"))
    })
    const before = yield* ctx.command.list()
    const inside = yield* Effect.scoped(Effect.gen(function* () {
      yield* ctx.command.transform((editor) => {
        const second: unknown = editor.add({ name: "a51-x", description: "second", execute })
        replacement.push(second instanceof Map && second.has("a51-x"))
      })
      return yield* ctx.command.list()
    }))

    yield* ctx.rpc.register(definition, {
      baseline: () => Effect.succeed(baseline),
      before: () => Effect.succeed(before),
      inside: () => Effect.succeed(inside),
      read: () => ctx.command.list().pipe(Effect.orDie),
      checks: () => Effect.succeed({ x: [...x], y: [...y], replacement: [...replacement] }),
      reload: () => ctx.command.reload().pipe(Effect.map((result) => result === undefined), Effect.orDie),
    })
  }).pipe(Effect.orDie),
})
