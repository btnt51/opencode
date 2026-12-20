import { appendFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin/effect"
import { Agent } from "@opencode/schema/agent"
import { Location } from "@opencode/schema/location"
import { Effect, Schema } from "effect"

const definition = Rpc.define({
  id: "fixture.agent-context.a12",
  methods: {
    read: {
      input: Schema.Unknown,
      output: Schema.Struct({
        calls: Schema.Number,
        get: Location.response(Agent.Info),
        list: Location.response(Schema.Array(Agent.Info)),
      }),
    },
    reload: {
      input: Schema.Unknown,
      output: Schema.Struct({
        isUndefined: Schema.Boolean,
        calls: Schema.Number,
        get: Location.response(Agent.Info),
        list: Location.response(Schema.Array(Agent.Info)),
      }),
    },
    disposeTransform: {
      input: Schema.Unknown,
      output: Schema.Struct({
        calls: Schema.Number,
        get: Location.response(Agent.Info),
        list: Location.response(Schema.Array(Agent.Info)),
      }),
    },
  },
  events: {},
})

export default Plugin.define({
  id: "fixture.agent-context.a12",
  effect: (ctx) => Effect.gen(function* () {
    yield* ctx.agent.transform((editor) => {
      editor.update("sc-agent", (agent) => {
        agent.description = "SC seeded agent"
      })
    })

    let calls = 0
    const registration = yield* ctx.agent.transform(() => {
      calls += 1
    })
    yield* Effect.addFinalizer(() => Effect.promise(() => appendFile(`${ctx.location.directory}/a12-finalizer-marker`, "finalized\n")))
    yield* ctx.rpc.register(definition, {
      read: () => Effect.gen(function* () {
        return {
          calls,
          get: yield* ctx.agent.get({ agentID: "sc-agent" }),
          list: yield* ctx.agent.list(),
        }
      }),
      reload: () => Effect.gen(function* () {
        const result = yield* ctx.agent.reload()
        return {
          isUndefined: result === undefined,
          calls,
          get: yield* ctx.agent.get({ agentID: "sc-agent" }),
          list: yield* ctx.agent.list(),
        }
      }),
      disposeTransform: () => Effect.gen(function* () {
        yield* registration.dispose
        return {
          calls,
          get: yield* ctx.agent.get({ agentID: "sc-agent" }),
          list: yield* ctx.agent.list(),
        }
      }),
    })
  }),
})
