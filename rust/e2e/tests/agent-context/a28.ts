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
  id: "fixture.agent-context.a28",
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

function snapshot(agents: readonly { id: string; mode?: string; description?: string }[]) {
  return {
    array: Array.isArray(agents),
    entries: agents
      .filter((agent) => agent.id.startsWith("a28-"))
      .map((agent) => ({ id: agent.id, mode: agent.mode, description: agent.description })),
  }
}

export default Plugin.define({
  id: "fixture.agent-context.a28",
  effect: (ctx) => Effect.gen(function* () {
    const calls: unknown[] = []
    yield* ctx.agent.transform((editor) => {
      editor.update("a28-z-persistent", (agent) => {
        agent.mode = "primary"
        agent.description = "A28 persistent agent"
      })
    })

    const missing = (agentID: string) => ctx.agent.get({ agentID }).pipe(Effect.match({
      onFailure: () => true,
      onSuccess: () => false,
    }))
    const read = () => Effect.gen(function* () {
      return {
        persistent: yield* ctx.agent.get({ agentID: "a28-z-persistent" }),
        list: yield* ctx.agent.list(),
        errorMissing: yield* missing("a28-a-error"),
        interruptMissing: yield* missing("a28-b-interrupt"),
        calls: [...calls],
      }
    })

    const registerTemporary = (agentID: string, description: string) => Effect.gen(function* () {
      yield* Effect.addFinalizer(() => Effect.promise(() => appendFile(`${ctx.location.directory}/${agentID}-marker`, "finalized\n")))
      yield* ctx.agent.transform((editor) => {
        const before = snapshot(editor.list())
        editor.update(agentID, (agent) => {
          agent.mode = "primary"
          agent.description = description
        })
        calls.push({ before, after: snapshot(editor.list()) })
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
              visible = yield* registerTemporary("a28-a-error", "A28 error agent")
              return yield* Effect.fail(new Error("A28 scope failure"))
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
              const visible = yield* registerTemporary("a28-b-interrupt", "A28 interrupt agent")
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
