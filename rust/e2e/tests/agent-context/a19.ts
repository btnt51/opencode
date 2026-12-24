import { appendFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin/effect"
import { Agent } from "@opencode/schema/agent"
import { Location } from "@opencode/schema/location"
import { Effect, Schema } from "effect"

const definition = Rpc.define({
  id: "fixture.agent-context.a19",
  methods: {
    read: {
      input: Schema.Unknown,
      output: Schema.Struct({
        persistentDefaultUndefined: Schema.Boolean,
        scopedDefaultUndefined: Schema.Boolean,
        scopedSelectedSecond: Schema.Boolean,
        get: Location.response(Agent.Info),
        list: Location.response(Schema.Array(Agent.Info)),
      }),
    },
  },
  events: {},
})

export default Plugin.define({
  id: "fixture.agent-context.a19",
  effect: (ctx) => Effect.gen(function* () {
    let persistentDefaultUndefined = false
    let scopedDefaultUndefined = false
    let scopedSelectedSecond = false

    yield* ctx.agent.transform((editor) => {
      editor.update("a19-first", (agent) => {
        agent.description = "A19 first agent"
        agent.mode = "primary"
        agent.hidden = false
      })
      editor.update("a19-second", (agent) => {
        agent.description = "A19 second agent"
        agent.mode = "primary"
        agent.hidden = false
      })
      persistentDefaultUndefined = editor.default("a19-first") === undefined
    })

    yield* Effect.scoped(
      Effect.gen(function* () {
        yield* ctx.agent.transform((editor) => {
          scopedDefaultUndefined = editor.default("a19-second") === undefined
        })
        const list = yield* ctx.agent.list()
        scopedSelectedSecond = list.data[0]?.id === "a19-second"
      }),
    )

    yield* Effect.addFinalizer(() => Effect.promise(() => appendFile(`${ctx.location.directory}/a19-finalizer-marker`, "finalized\n")))
    yield* ctx.rpc.register(definition, {
      read: () => Effect.gen(function* () {
        return {
          persistentDefaultUndefined,
          scopedDefaultUndefined,
          scopedSelectedSecond,
          get: yield* ctx.agent.get({ agentID: "a19-first" }),
          list: yield* ctx.agent.list(),
        }
      }),
    })
  }),
})
