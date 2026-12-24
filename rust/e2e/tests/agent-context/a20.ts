import { appendFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin/effect"
import { Agent } from "@opencode/schema/agent"
import { Location } from "@opencode/schema/location"
import { Deferred, Effect, Fiber, Schema } from "effect"

const definition = Rpc.define({
  id: "fixture.agent-context.a20",
  methods: {
    read: {
      input: Schema.Unknown,
      output: Schema.Struct({
        get: Location.response(Agent.Info),
        list: Location.response(Schema.Array(Agent.Info)),
      }),
    },
    failScope: {
      input: Schema.Unknown,
      output: Schema.Struct({
        message: Schema.String,
        secondFirst: Schema.Boolean,
        get: Location.response(Agent.Info),
        list: Location.response(Schema.Array(Agent.Info)),
      }),
    },
    interruptScope: {
      input: Schema.Unknown,
      output: Schema.Struct({
        secondFirst: Schema.Boolean,
        get: Location.response(Agent.Info),
        list: Location.response(Schema.Array(Agent.Info)),
      }),
    },
    reload: {
      input: Schema.Unknown,
      output: Schema.Struct({
        isUndefined: Schema.Boolean,
        get: Location.response(Agent.Info),
        list: Location.response(Schema.Array(Agent.Info)),
      }),
    },
  },
  events: {},
})

export default Plugin.define({
  id: "fixture.agent-context.a20",
  effect: (ctx) => Effect.gen(function* () {
    yield* ctx.agent.transform((editor) => {
      editor.update("a20-first", (agent) => {
        agent.description = "A20 first agent"
        agent.mode = "primary"
        agent.hidden = false
      })
      editor.update("a20-second", (agent) => {
        agent.description = "A20 second agent"
        agent.mode = "primary"
        agent.hidden = false
      })
      editor.default("a20-first")
    })

    const read = () => Effect.gen(function* () {
      return {
        get: yield* ctx.agent.get({ agentID: "a20-first" }),
        list: yield* ctx.agent.list(),
      }
    })

    yield* ctx.rpc.register(definition, {
      read,
      failScope: () => Effect.gen(function* () {
        let secondFirst = false
        const error = yield* Effect.flip(
          Effect.scoped(
            Effect.gen(function* () {
              yield* Effect.addFinalizer(() => Effect.promise(() => appendFile(`${ctx.location.directory}/a20-error-scope-marker`, "finalized\n")))
              yield* ctx.agent.transform((editor) => {
                editor.default("a20-second")
              })
              const list = yield* ctx.agent.list()
              secondFirst = list.data[0]?.id === "a20-second"
              return yield* Effect.fail(new Error("A20 scope failure"))
            }),
          ),
        )
        const after = yield* read()
        return { message: error.message, secondFirst, ...after }
      }),
      interruptScope: () => Effect.gen(function* () {
        const registered = yield* Deferred.make<boolean>()
        const fiber = yield* Effect.forkChild(
          Effect.scoped(
            Effect.gen(function* () {
              yield* Effect.addFinalizer(() => Effect.promise(() => appendFile(`${ctx.location.directory}/a20-interrupt-scope-marker`, "finalized\n")))
              yield* ctx.agent.transform((editor) => {
                editor.default("a20-second")
              })
              const list = yield* ctx.agent.list()
              yield* Deferred.succeed(registered, list.data[0]?.id === "a20-second")
              yield* Effect.never
            }),
          ),
        )
        const secondFirst = yield* Deferred.await(registered)
        yield* Fiber.interrupt(fiber)
        const after = yield* read()
        return { secondFirst, ...after }
      }),
      reload: () => Effect.gen(function* () {
        const result = yield* ctx.agent.reload()
        const after = yield* read()
        return { isUndefined: result === undefined, ...after }
      }),
    })
  }),
})
