import { appendFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin/effect"
import { Agent } from "@opencode/schema/agent"
import { Location } from "@opencode/schema/location"
import { Deferred, Effect, Fiber, Schema } from "effect"

const catalog = Schema.Struct({
  persistent: Location.response(Agent.Info),
  list: Location.response(Schema.Array(Agent.Info)),
  errorMissing: Schema.Boolean,
  interruptMissing: Schema.Boolean,
  calls: Schema.Array(Schema.Unknown),
})

const definition = Rpc.define({
  id: "fixture.agent-context.a24",
  methods: {
    read: { input: Schema.Unknown, output: catalog },
    failScope: {
      input: Schema.Unknown,
      output: Schema.Struct({ visible: Schema.Boolean, message: Schema.String, after: catalog }),
    },
    interruptScope: {
      input: Schema.Unknown,
      output: Schema.Struct({ visible: Schema.Boolean, after: catalog }),
    },
    reload: { input: Schema.Unknown, output: catalog },
  },
  events: {},
})

function snapshot(agent: { id: string; mode?: string; description?: string } | undefined) {
  return { id: agent?.id, mode: agent?.mode, description: agent?.description }
}

export default Plugin.define({
  id: "fixture.agent-context.a24",
  effect: (ctx) => Effect.gen(function* () {
    const calls: unknown[] = []
    yield* ctx.agent.transform((editor) => {
      editor.update("a24-persistent", (agent) => {
        agent.mode = "primary"
        agent.description = "A24 persistent agent"
      })
    })

    const missing = (agentID: string) => ctx.agent.get({ agentID }).pipe(Effect.match({
      onFailure: () => true,
      onSuccess: () => false,
    }))
    const read = () => Effect.gen(function* () {
      return {
        persistent: yield* ctx.agent.get({ agentID: "a24-persistent" }),
        list: yield* ctx.agent.list(),
        errorMissing: yield* missing("a24-error"),
        interruptMissing: yield* missing("a24-interrupt"),
        calls: [...calls],
      }
    })

    const registerTemporary = (agentID: string, description: string) => Effect.gen(function* () {
      yield* Effect.addFinalizer(() => Effect.promise(() => appendFile(`${ctx.location.directory}/${agentID}-marker`, "finalized\n")))
      yield* ctx.agent.transform((editor) => {
        const persistent = snapshot(editor.get("a24-persistent"))
        editor.update(agentID, (agent) => {
          agent.mode = "primary"
          agent.description = description
        })
        calls.push({ persistent, temporary: snapshot(editor.get(agentID)) })
      })
      const current = yield* ctx.agent.get({ agentID })
      const list = yield* ctx.agent.list()
      return current.data.id === agentID && current.data.description === description &&
        list.data.some((agent) => agent.id === agentID && agent.description === description)
    })

    yield* ctx.rpc.register(definition, {
      read,
      failScope: () => Effect.gen(function* () {
        let visible = false
        const error = yield* Effect.flip(
          Effect.scoped(
            Effect.gen(function* () {
              visible = yield* registerTemporary("a24-error", "A24 error agent")
              return yield* Effect.fail(new Error("A24 scope failure"))
            }),
          ),
        )
        return { visible, message: error.message, after: yield* read() }
      }),
      interruptScope: () => Effect.gen(function* () {
        const ready = yield* Deferred.make<boolean>()
        const fiber = yield* Effect.forkChild(
          Effect.scoped(
            Effect.gen(function* () {
              const visible = yield* registerTemporary("a24-interrupt", "A24 interrupt agent")
              yield* Deferred.succeed(ready, visible)
              return yield* Effect.never
            }),
          ),
        )
        const visible = yield* Deferred.await(ready)
        yield* Fiber.interrupt(fiber)
        return { visible, after: yield* read() }
      }),
      reload: () => Effect.gen(function* () {
        yield* ctx.agent.reload()
        return yield* read()
      }),
    })
  }),
})
