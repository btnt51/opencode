import { Plugin, Rpc } from "@opencode/plugin/effect"
import { Agent } from "@opencode/schema/agent"
import { Location } from "@opencode/schema/location"
import { Effect, Schema } from "effect"

const definition = Rpc.define({
  id: "fixture.agent-context.a03",
  methods: {
    ready: { input: Schema.Unknown, output: Schema.Struct({ ready: Schema.Boolean }) },
    get: { input: Schema.Unknown, output: Schema.Struct({ completed: Schema.Boolean }) },
    list: { input: Schema.Unknown, output: Schema.Struct({ completed: Schema.Boolean }) },
    read: {
      input: Schema.Unknown,
      output: Schema.Struct({
        get: Location.response(Agent.Info),
        list: Location.response(Schema.Array(Agent.Info)),
      }),
    },
  },
  events: {},
})

export default Plugin.define({
  id: "fixture.agent-context.a03",
  effect: (ctx) => Effect.gen(function* () {
    yield* ctx.agent.transform((editor) => {
      editor.update("sc-agent", (agent) => {
        agent.description = "SC seeded agent"
      })
    })
    yield* ctx.rpc.register(definition, {
      ready: () => Effect.succeed({ ready: true }),
      get: () => Effect.gen(function* () {
        yield* ctx.agent.get({ agentID: "sc-agent" })
        return { completed: true }
      }),
      list: () => Effect.gen(function* () {
        yield* ctx.agent.list()
        return { completed: true }
      }),
      read: () => Effect.gen(function* () {
        return {
          get: yield* ctx.agent.get({ agentID: "sc-agent" }),
          list: yield* ctx.agent.list(),
        }
      }),
    })
  }),
})
