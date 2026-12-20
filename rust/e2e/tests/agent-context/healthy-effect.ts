import { appendFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin/effect"
import { Agent } from "@opencode/schema/agent"
import { Location } from "@opencode/schema/location"
import { Effect, Schema } from "effect"

const definition = Rpc.define({
  id: "fixture.agent-context.a08.healthy",
  methods: {
    read: {
      input: Schema.Unknown,
      output: Schema.Struct({
        broken: Location.response(Agent.Info),
        healthy: Location.response(Agent.Info),
        list: Location.response(Schema.Array(Agent.Info)),
      }),
    },
    healthyRead: {
      input: Schema.Unknown,
      output: Schema.Struct({
        healthy: Location.response(Agent.Info),
        list: Location.response(Schema.Array(Agent.Info)),
      }),
    },
    reload: { input: Schema.Unknown, output: Schema.Struct({ voidResult: Schema.Boolean }) },
    plugins: {
      input: Schema.Unknown,
      output: Schema.Array(Schema.Struct({ id: Schema.String, status: Schema.String, error: Schema.String })),
    },
  },
  events: {},
})

export default Plugin.define({
  id: "fixture.agent-context.a08.healthy",
  effect: (ctx) => Effect.gen(function* () {
    yield* ctx.agent.transform((editor) => {
      editor.update("a08-healthy-agent", (agent) => {
        agent.description = "A08 healthy agent"
      })
    })
    yield* Effect.addFinalizer(() => Effect.promise(() => appendFile(`${ctx.location.directory}/a08-healthy-marker`, "finalized\n")))
    yield* ctx.rpc.register(definition, {
      read: () => Effect.gen(function* () {
        return {
          broken: yield* ctx.agent.get({ agentID: "a08-broken-agent" }),
          healthy: yield* ctx.agent.get({ agentID: "a08-healthy-agent" }),
          list: yield* ctx.agent.list(),
        }
      }),
      healthyRead: () => Effect.gen(function* () {
        return {
          healthy: yield* ctx.agent.get({ agentID: "a08-healthy-agent" }),
          list: yield* ctx.agent.list(),
        }
      }),
      reload: () => Effect.gen(function* () {
        const value = yield* ctx.agent.reload()
        return { voidResult: value === undefined }
      }),
      plugins: () => Effect.gen(function* () {
        const result = yield* ctx.plugin.list()
        return result.data.filter((plugin) => plugin.id === "fixture.agent-context.a08.broken" || plugin.id === "fixture.agent-context.a08.healthy").map((plugin) => ({
          id: plugin.id,
          status: plugin.state.status,
          error: plugin.state.status === "failed" ? plugin.state.error ?? "" : "",
        }))
      }),
    })
  }),
})
