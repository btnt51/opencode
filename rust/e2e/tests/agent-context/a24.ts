import { appendFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin/effect"
import { Agent } from "@opencode/schema/agent"
import { Location } from "@opencode/schema/location"
import { Deferred, Effect, Exit, Fiber, Schema } from "effect"

const catalog = Schema.Struct({
  persistent: Location.response(Agent.Info),
  list: Location.response(Schema.Array(Agent.Info)),
  errorLookup: Schema.NullOr(Schema.String),
  interruptLookup: Schema.NullOr(Schema.String),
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
  id: "fixture.agent-context.a24",
  effect: (ctx) => Effect.gen(function* () {
    const calls: unknown[] = []
    let persistentCalls = 0
    yield* ctx.agent.transform((editor) => {
      persistentCalls += 1
      editor.update("a24-persistent", (agent) => {
        agent.mode = "primary"
        agent.description = "A24 persistent agent"
      })
    })

    const lookupError = (id: string) => ctx.agent.get({ agentID: Agent.ID.make(id) }).pipe(Effect.match({
      onFailure: message,
      onSuccess: () => null,
    }))
    const read = () => Effect.gen(function* () {
      return {
        persistent: yield* ctx.agent.get({ agentID: Agent.ID.make("a24-persistent") }),
        list: yield* ctx.agent.list(),
        errorLookup: yield* lookupError("a24-error"),
        interruptLookup: yield* lookupError("a24-interrupt"),
        calls: [...calls],
      }
    }).pipe(Effect.orDie)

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
      const id = Agent.ID.make(agentID)
      const current = yield* ctx.agent.get({ agentID: id })
      const list = yield* ctx.agent.list()
      const visible = current.location.directory === ctx.location.directory &&
        list.location.directory === ctx.location.directory &&
        current.data.id === id && current.data.description === description &&
        list.data.some((agent) => agent.id === id && agent.description === description)
      if (!visible) return yield* Effect.die(new Error("A24 temporary agent was not visible"))
      return visible
    }).pipe(Effect.orDie)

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
        return { visible, message: message(error), after: yield* read() }
      }).pipe(Effect.orDie),
      interruptScope: () => Effect.gen(function* () {
        const ready = yield* Deferred.make<Exit.Exit<boolean, unknown>>()
        const fiber = yield* Effect.forkChild(
          Effect.scoped(
            Effect.gen(function* () {
              const result = yield* Effect.exit(registerTemporary("a24-interrupt", "A24 interrupt agent"))
              yield* Deferred.succeed(ready, result)
              if (Exit.isFailure(result)) return
              return yield* Effect.never
            }),
          ),
        )
        const result = yield* Deferred.await(ready)
        if (Exit.isFailure(result)) return yield* Effect.failCause(result.cause)
        yield* Fiber.interrupt(fiber)
        yield* Fiber.await(fiber)
        return { visible: result.value, after: yield* read() }
      }).pipe(Effect.orDie),
      reload: () => Effect.gen(function* () {
        const before = persistentCalls
        yield* ctx.agent.reload()
        return { before, after: persistentCalls, current: yield* read() }
      }).pipe(Effect.orDie),
    })
  }).pipe(Effect.orDie),
})
