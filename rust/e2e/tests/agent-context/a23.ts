import { appendFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin/effect"
import { Agent } from "@opencode/schema/agent"
import { Location } from "@opencode/schema/location"
import { Effect, Schema } from "effect"

const catalog = Schema.Struct({
  persistent: Location.response(Agent.Info),
  temporary: Schema.NullOr(Location.response(Agent.Info)),
  temporaryError: Schema.NullOr(Schema.String),
  removedError: Schema.NullOr(Schema.String),
  list: Location.response(Schema.Array(Agent.Info)),
  checks: Schema.Array(Schema.Unknown),
  scopedCalls: Schema.Array(Schema.Unknown),
})

const definition = Rpc.define({
  id: "fixture.agent-context.a23",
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

function snapshot(agent: { id: unknown; mode?: string; description?: string } | undefined) {
  return { id: agent?.id, mode: agent?.mode, description: agent?.description }
}

function message(error: unknown) {
  return error instanceof Error ? error.message : String(error)
}

export default Plugin.define({
  id: "fixture.agent-context.a23",
  effect: (ctx) => Effect.gen(function* () {
    const checks: unknown[] = []
    const scopedCalls: unknown[] = []
    yield* ctx.agent.transform((editor) => {
      const missing = editor.get("a23-removed") === undefined
      editor.update("a23-removed", (agent) => {
        agent.mode = "primary"
        agent.description = "A23 removed agent"
      })
      const created = snapshot(editor.get("a23-removed"))
      editor.remove("a23-removed")
      checks.push({ missing, created, removed: editor.get("a23-removed") === undefined })
      editor.update("a23-persistent", (agent) => {
        agent.mode = "primary"
        agent.description = "A23 persistent agent"
      })
    })

    const read = () => Effect.gen(function* () {
      const lookup = yield* ctx.agent.get({ agentID: Agent.ID.make("a23-temporary") }).pipe(Effect.match({
        onFailure: (error) => ({ temporary: null, temporaryError: message(error) }),
        onSuccess: (temporary) => ({ temporary, temporaryError: null }),
      }))
      const removedError = yield* ctx.agent.get({ agentID: Agent.ID.make("a23-removed") }).pipe(Effect.match({
        onFailure: message,
        onSuccess: () => null,
      }))
      return {
        persistent: yield* ctx.agent.get({ agentID: Agent.ID.make("a23-persistent") }),
        ...lookup,
        removedError,
        list: yield* ctx.agent.list(),
        checks: [...checks],
        scopedCalls: [...scopedCalls],
      }
    }).pipe(Effect.orDie)

    yield* Effect.addFinalizer(() => Effect.promise(() => appendFile(`${ctx.location.directory}/a23-marker`, "finalized\n")))
    yield* ctx.rpc.register(definition, {
      read,
      scoped: () => Effect.gen(function* () {
        const inside = yield* Effect.scoped(
          Effect.gen(function* () {
            yield* Effect.addFinalizer(() => Effect.promise(() => appendFile(`${ctx.location.directory}/a23-scope-marker`, "finalized\n")))
            yield* ctx.agent.transform((editor) => {
              const persistent = snapshot(editor.get("a23-persistent"))
              editor.update("a23-temporary", (agent) => {
                agent.mode = "primary"
                agent.description = "A23 temporary agent"
              })
              scopedCalls.push({ persistent, temporary: snapshot(editor.get("a23-temporary")) })
            })
            return yield* read()
          }),
        )
        return { inside, after: yield* read() }
      }).pipe(Effect.orDie),
      reload: () => Effect.gen(function* () {
        const before = checks.length
        yield* ctx.agent.reload()
        return { before, after: checks.length, current: yield* read() }
      }).pipe(Effect.orDie),
    })
  }).pipe(Effect.orDie),
})
