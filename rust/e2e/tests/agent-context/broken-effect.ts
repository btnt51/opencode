import { appendFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin/effect"
import { Agent } from "@opencode/schema/agent"
import { Location } from "@opencode/schema/location"
import { Effect, Schema } from "effect"

const definition = Rpc.define({
  id: "fixture.agent-context.a08.broken",
  methods: {
    read: {
      input: Schema.Unknown,
      output: Schema.Struct({ agent: Location.response(Agent.Info) }),
    },
    ping: { input: Schema.Unknown, output: Schema.String },
    fail: { input: Schema.Unknown, output: Schema.String },
  },
  events: {},
})

export default Plugin.define({
  id: "fixture.agent-context.a08.broken",
  effect: (ctx) => Effect.gen(function* () {
    let fail = false
    yield* ctx.agent.transform((editor) => {
      editor.update("a08-broken-agent", (agent) => {
        agent.description = "A08 broken agent"
      })
    })
    yield* Effect.addFinalizer(() => Effect.promise(() => appendFile(`${ctx.location.directory}/a08-broken-marker`, "finalized\n")))
    yield* ctx.rpc.register(definition, {
      read: () => Effect.gen(function* () {
        return { agent: yield* ctx.agent.get({ agentID: "a08-broken-agent" }) }
      }),
      ping: () => Effect.succeed("pong"),
      fail: () => {
        fail = true
        return Effect.succeed("failure enabled")
      },
    })
    yield* ctx.agent.transform((editor) => {
      if (!fail) return
      editor.update("a08-partial-agent", (agent) => {
        agent.description = "A08 partial agent"
      })
      throw new Error("A08 requested agent transform failure")
    })
  }),
})
