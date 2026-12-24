import { appendFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin/effect"
import { Agent } from "@opencode/schema/agent"
import { Location } from "@opencode/schema/location"
import { Effect, Schema } from "effect"

const definition = Rpc.define({
  id: "fixture.agent-context.a15",
  methods: {
    read: {
      input: Schema.Unknown,
      output: Schema.Struct({
        calls: Schema.Number,
        temporaryInside: Schema.Boolean,
        get: Location.response(Agent.Info),
        list: Location.response(Schema.Array(Agent.Info)),
      }),
    },
    getRegistered: {
      input: Schema.Unknown,
      output: Location.response(Agent.Info),
    },
    dispose: {
      input: Schema.Unknown,
      output: Schema.Boolean,
    },
    disposeAgain: {
      input: Schema.Unknown,
      output: Schema.Boolean,
    },
  },
  events: {},
})

export default Plugin.define({
  id: "fixture.agent-context.a15",
  effect: (ctx) => Effect.gen(function* () {
    yield* ctx.agent.transform((editor) => {
      editor.update("a15-primary-agent", (agent) => {
        agent.description = "A15 primary agent"
      })
    })

    let calls = 0
    const registration = yield* ctx.agent.transform((editor) => {
      calls += 1
      editor.update("a15-registered-agent", (agent) => {
        agent.description = "A15 registered agent"
      })
    })

    const temporaryInside = yield* Effect.scoped(
      Effect.gen(function* () {
        yield* ctx.agent.transform((editor) => {
          editor.update("a15-temporary-agent", (agent) => {
            agent.description = "A15 temporary agent"
          })
        })
        const list = yield* ctx.agent.list()
        return list.data.some((agent) => agent.id === "a15-temporary-agent")
      }),
    )

    yield* Effect.addFinalizer(() => Effect.promise(() => appendFile(`${ctx.location.directory}/a15-finalizer-marker`, "finalized\n")))
    yield* ctx.rpc.register(definition, {
      read: () => Effect.gen(function* () {
        return {
          calls,
          temporaryInside,
          get: yield* ctx.agent.get({ agentID: "a15-primary-agent" }),
          list: yield* ctx.agent.list(),
        }
      }),
      getRegistered: () => ctx.agent.get({ agentID: "a15-registered-agent" }),
      dispose: () => Effect.gen(function* () {
        yield* registration.dispose
        const list = yield* ctx.agent.list()
        return !list.data.some((agent) => agent.id === "a15-registered-agent")
      }),
      disposeAgain: () => Effect.gen(function* () {
        yield* registration.dispose
        const list = yield* ctx.agent.list()
        return !list.data.some((agent) => agent.id === "a15-registered-agent")
      }),
    })
  }),
})
