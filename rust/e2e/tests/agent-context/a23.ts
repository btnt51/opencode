import { appendFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin/effect"
import { Agent } from "@opencode/schema/agent"
import { Location } from "@opencode/schema/location"
import { Effect, Schema } from "effect"

const catalog = Schema.Struct({
  persistent: Location.response(Agent.Info),
  temporary: Schema.NullOr(Location.response(Agent.Info)),
  list: Location.response(Schema.Array(Agent.Info)),
  checks: Schema.Array(Schema.Unknown),
  scopedCalls: Schema.Array(Schema.Unknown),
})

const definition = Rpc.define({
  id: "fixture.agent-context.a23",
  methods: {
    read: { input: Schema.Unknown, output: catalog },
    scoped: { input: Schema.Unknown, output: Schema.Struct({ inside: catalog, after: catalog }) },
    reload: { input: Schema.Unknown, output: catalog },
  },
  events: {},
})

function snapshot(agent: { id: string; mode?: string; description?: string } | undefined) {
  return { id: agent?.id, mode: agent?.mode, description: agent?.description }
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
      const temporary = yield* ctx.agent.get({ agentID: "a23-temporary" }).pipe(Effect.match({
        onFailure: () => null,
        onSuccess: (response) => response,
      }))
      return {
        persistent: yield* ctx.agent.get({ agentID: "a23-persistent" }),
        temporary,
        list: yield* ctx.agent.list(),
        checks: [...checks],
        scopedCalls: [...scopedCalls],
      }
    })

    yield* Effect.addFinalizer(() => Effect.promise(() => appendFile(`${ctx.location.directory}/a23-marker`, "finalized\n")))
    yield* ctx.rpc.register(definition, {
      read,
      scoped: () => Effect.gen(function* () {
        const inside = yield* Effect.scoped(
          Effect.gen(function* () {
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
      }),
      reload: () => Effect.gen(function* () {
        yield* ctx.agent.reload()
        return yield* read()
      }),
    })
  }),
})
