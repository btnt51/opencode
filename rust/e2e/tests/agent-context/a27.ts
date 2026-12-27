import { appendFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin/effect"
import { Agent } from "@opencode/schema/agent"
import { Location } from "@opencode/schema/location"
import { Effect, Schema } from "effect"

const persistentID = "a27-z-persistent"
const temporaryID = "a27-a-temporary"
const catalog = Schema.Struct({
  persistent: Location.response(Agent.Info),
  temporary: Schema.NullOr(Location.response(Agent.Info)),
  list: Location.response(Schema.Array(Agent.Info)),
  calls: Schema.Array(Schema.Unknown),
})

const definition = Rpc.define({
  id: "fixture.agent-context.a27",
  methods: {
    read: { input: Schema.Unknown, output: catalog },
    scoped: { input: Schema.Unknown, output: Schema.Struct({ inside: catalog, after: catalog }) },
    reload: { input: Schema.Unknown, output: catalog },
  },
  events: {},
})

function snapshot(agents: readonly { id: string; description?: string }[]) {
  return {
    array: Array.isArray(agents),
    entries: agents
      .filter((agent) => agent.id === persistentID || agent.id === temporaryID)
      .map((agent) => ({ id: agent.id, description: agent.description })),
  }
}

export default Plugin.define({
  id: "fixture.agent-context.a27",
  effect: (ctx) => Effect.gen(function* () {
    const calls: unknown[] = []
    yield* ctx.agent.transform((editor) => {
      editor.update(persistentID, (agent) => {
        agent.mode = "primary"
        agent.description = "A27 persistent agent"
      })
    })

    const read = () => Effect.gen(function* () {
      const temporary = yield* ctx.agent.get({ agentID: temporaryID }).pipe(Effect.match({
        onFailure: () => null,
        onSuccess: (response) => response,
      }))
      return {
        persistent: yield* ctx.agent.get({ agentID: persistentID }),
        temporary,
        list: yield* ctx.agent.list(),
        calls: [...calls],
      }
    })

    yield* Effect.addFinalizer(() => Effect.promise(() => appendFile(`${ctx.location.directory}/a27-marker`, "finalized\n")))
    yield* ctx.rpc.register(definition, {
      read,
      scoped: () => Effect.gen(function* () {
        const inside = yield* Effect.scoped(
          Effect.gen(function* () {
            yield* ctx.agent.transform((editor) => {
              const before = snapshot(editor.list())
              editor.update(temporaryID, (agent) => {
                agent.mode = "primary"
                agent.description = "A27 temporary agent"
              })
              calls.push({ before, after: snapshot(editor.list()) })
            })
            return yield* read()
          }),
        )
        return { inside, after: yield* read() }
      }),
      reload: () => Effect.gen(function* () {
        yield* ctx.agent.reload()
        return yield* read()
      }),
    })
  }),
})
