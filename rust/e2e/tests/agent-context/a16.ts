import { appendFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin/effect"
import { Agent } from "@opencode/schema/agent"
import { Location } from "@opencode/schema/location"
import { Deferred, Effect, Fiber, Schema } from "effect"

const definition = Rpc.define({
  id: "fixture.agent-context.a16",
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
        visibleInside: Schema.Boolean,
        calls: Schema.Number,
        presentAfter: Schema.Boolean,
      }),
    },
    interruptScope: {
      input: Schema.Unknown,
      output: Schema.Struct({
        visibleInside: Schema.Boolean,
        calls: Schema.Number,
        presentAfter: Schema.Boolean,
      }),
    },
    reload: {
      input: Schema.Unknown,
      output: Schema.Struct({
        isUndefined: Schema.Boolean,
        failCalls: Schema.Number,
        interruptCalls: Schema.Number,
      }),
    },
  },
  events: {},
})

export default Plugin.define({
  id: "fixture.agent-context.a16",
  effect: (ctx) => Effect.gen(function* () {
    yield* ctx.agent.transform((editor) => {
      editor.update("a16-primary-agent", (agent) => {
        agent.description = "A16 primary agent"
      })
    })

    let failCalls = 0
    let interruptCalls = 0
    yield* Effect.addFinalizer(() => Effect.promise(() => appendFile(`${ctx.location.directory}/a16-owner-marker`, "finalized\n")))
    yield* ctx.rpc.register(definition, {
      read: () => Effect.gen(function* () {
        return {
          get: yield* ctx.agent.get({ agentID: "a16-primary-agent" }),
          list: yield* ctx.agent.list(),
        }
      }),
      failScope: () => Effect.gen(function* () {
        let visibleInside = false
        const error = yield* Effect.flip(
          Effect.scoped(
            Effect.gen(function* () {
              yield* Effect.addFinalizer(() => Effect.promise(() => appendFile(`${ctx.location.directory}/a16-error-scope-marker`, "finalized\n")))
              yield* ctx.agent.transform((editor) => {
                failCalls += 1
                editor.update("a16-error-temporary", (agent) => {
                  agent.description = "A16 error temporary"
                })
              })
              const list = yield* ctx.agent.list()
              visibleInside = list.data.some((agent) => agent.id === "a16-error-temporary")
              return yield* Effect.fail(new Error("A16 scope failure"))
            }),
          ),
        )
        const list = yield* ctx.agent.list()
        return {
          message: error.message,
          visibleInside,
          calls: failCalls,
          presentAfter: list.data.some((agent) => agent.id === "a16-error-temporary"),
        }
      }),
      interruptScope: () => Effect.gen(function* () {
        const registered = yield* Deferred.make<boolean>()
        const fiber = yield* Effect.forkChild(
          Effect.scoped(
            Effect.gen(function* () {
              yield* Effect.addFinalizer(() => Effect.promise(() => appendFile(`${ctx.location.directory}/a16-interrupt-scope-marker`, "finalized\n")))
              yield* ctx.agent.transform((editor) => {
                interruptCalls += 1
                editor.update("a16-interrupt-temporary", (agent) => {
                  agent.description = "A16 interrupt temporary"
                })
              })
              const list = yield* ctx.agent.list()
              yield* Deferred.succeed(registered, list.data.some((agent) => agent.id === "a16-interrupt-temporary"))
              yield* Effect.never
            }),
          ),
        )
        const visibleInside = yield* Deferred.await(registered)
        yield* Fiber.interrupt(fiber)
        const list = yield* ctx.agent.list()
        return {
          visibleInside,
          calls: interruptCalls,
          presentAfter: list.data.some((agent) => agent.id === "a16-interrupt-temporary"),
        }
      }),
      reload: () => Effect.gen(function* () {
        const result = yield* ctx.agent.reload()
        return {
          isUndefined: result === undefined,
          failCalls,
          interruptCalls,
        }
      }),
    })
  }),
})
