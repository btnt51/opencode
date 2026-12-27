import { appendFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin/effect"
import { Agent } from "@opencode/schema/agent"
import { Location } from "@opencode/schema/location"
import { Effect, Schema } from "effect"

const persistentID = "a27-z-persistent"
const temporaryID = "a27-m-temporary"
const lexicalID = "a27-a-lexical"
const lookup = Schema.Struct({
  response: Schema.NullOr(Location.response(Agent.Info)),
  error: Schema.NullOr(Schema.String),
})
const catalog = Schema.Struct({
  persistent: lookup,
  temporary: lookup,
  lexical: lookup,
  list: Location.response(Schema.Array(Agent.Info)),
  calls: Schema.Array(Schema.Unknown),
})

const definition = Rpc.define({
  id: "fixture.agent-context.a27",
  methods: {
    read: { input: Schema.Unknown, output: catalog },
    scoped: { input: Schema.Unknown, output: Schema.Struct({ inside: catalog, after: catalog }) },
    reload: {
      input: Schema.Unknown,
      output: Schema.Struct({ before: Schema.Number, after: Schema.Number, current: catalog }),
    },
  },
  events: {},
})

function snapshot(agents: readonly { id: unknown; mode?: string; description?: string; hidden?: boolean }[]) {
  return {
    array: Array.isArray(agents),
    entries: agents
      .filter((agent) => agent.id === persistentID || agent.id === temporaryID || agent.id === lexicalID)
      .map((agent) => ({ id: agent.id, mode: agent.mode, description: agent.description, hidden: agent.hidden })),
  }
}

export default Plugin.define({
  id: "fixture.agent-context.a27",
  effect: (ctx) => Effect.gen(function* () {
    const calls: unknown[] = []
    let persistentCalls = 0
    yield* ctx.agent.transform((editor) => {
      persistentCalls += 1
      editor.update(persistentID, (agent) => {
        agent.mode = "primary"
        agent.hidden = false
        agent.description = "A27 persistent agent"
      })
      editor.default(persistentID)
    })

    const get = (id: string) => ctx.agent.get({ agentID: Agent.ID.make(id) }).pipe(Effect.match({
      onFailure: (error) => ({ response: null, error: error instanceof Error ? error.message : String(error) }),
      onSuccess: (response) => ({ response, error: null }),
    }))
    const read = () => Effect.gen(function* () {
      return {
        persistent: yield* get(persistentID),
        temporary: yield* get(temporaryID),
        lexical: yield* get(lexicalID),
        list: yield* ctx.agent.list(),
        calls: [...calls],
      }
    }).pipe(Effect.orDie)

    yield* Effect.addFinalizer(() => Effect.promise(() => appendFile(`${ctx.location.directory}/a27-marker`, "finalized\n")))
    yield* ctx.rpc.register(definition, {
      read,
      scoped: () => Effect.gen(function* () {
        const inside = yield* Effect.scoped(
          Effect.gen(function* () {
            yield* Effect.addFinalizer(() => Effect.promise(() => appendFile(`${ctx.location.directory}/a27-scope-marker`, "finalized\n")))
            yield* ctx.agent.transform((editor) => {
              const before = snapshot(editor.list())
              editor.update(temporaryID, (agent) => {
                agent.mode = "primary"
                agent.hidden = false
                agent.description = "A27 temporary agent"
              })
              editor.update(lexicalID, (agent) => {
                agent.mode = "primary"
                agent.hidden = false
                agent.description = "A27 lexical first agent"
              })
              const inserted = snapshot(editor.list())
              editor.default(temporaryID)
              calls.push({ before, inserted, after: snapshot(editor.list()) })
            })
            return yield* read()
          }),
        )
        return { inside, after: yield* read() }
      }).pipe(Effect.orDie),
      reload: () => Effect.gen(function* () {
        const before = persistentCalls
        yield* ctx.agent.reload()
        return { before, after: persistentCalls, current: yield* read() }
      }).pipe(Effect.orDie),
    })
  }).pipe(Effect.orDie),
})
