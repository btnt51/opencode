import { appendFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin/effect"
import { Agent } from "@opencode/schema/agent"
import { Location } from "@opencode/schema/location"
import { Effect, Schema } from "effect"

const definition = Rpc.define({
  id: "fixture.agent-context.a04",
  methods: {
    read: {
      input: Schema.Unknown,
      output: Schema.Struct({
        missing: Schema.String,
        get: Location.response(Agent.Info),
        list: Location.response(Schema.Array(Agent.Info)),
      }),
    },
  },
  events: {},
})

export default Plugin.define({
  id: "fixture.agent-context.a04",
  effect: (ctx) => Effect.gen(function* () {
    yield* ctx.agent.transform((editor) => {
      editor.update("sc-agent", (agent) => {
        agent.description = "SC seeded agent"
      })
    })
    yield* Effect.addFinalizer(() => Effect.promise(() => appendFile(`${ctx.location.directory}/a04-finalizer-marker`, "finalized\n")))
    yield* ctx.rpc.register(definition, {
      read: () => Effect.gen(function* () {
        const missing = yield* ctx.agent.get({ agentID: "sc-missing-agent" }).pipe(Effect.match({
          onFailure: (error) => error instanceof Error ? error.message : String(error),
          onSuccess: () => "",
        }))
        return {
          missing,
          get: yield* ctx.agent.get({ agentID: "sc-agent" }),
          list: yield* ctx.agent.list(),
        }
      }),
    })
  }),
})
