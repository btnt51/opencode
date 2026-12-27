import { appendFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin/effect"
import { Agent } from "@opencode/schema/agent"
import { Location } from "@opencode/schema/location"
import { Deferred, Effect, Exit, Fiber, Schema } from "effect"

const persistentID = "a28-z-persistent"
const lexicalID = "a28-0-lexical"
const catalog = Schema.Struct({
  persistent: Location.response(Agent.Info),
  list: Location.response(Schema.Array(Agent.Info)),
  errorLookup: Schema.NullOr(Schema.String),
  interruptLookup: Schema.NullOr(Schema.String),
  lexicalLookup: Schema.NullOr(Schema.String),
  calls: Schema.Array(Schema.Unknown),
  observations: Schema.Array(Schema.Unknown),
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
      .filter((agent) => String(agent.id).startsWith("a28-"))
      .map((agent) => ({ id: agent.id, mode: agent.mode, description: agent.description, hidden: agent.hidden })),
  }
}

function message(error: unknown) {
  return error instanceof Error ? error.message : String(error)
}

export default Plugin.define({
  id: "fixture.agent-context.a28",
  effect: (ctx) => Effect.gen(function* () {
    const calls: unknown[] = []
    const observations: unknown[] = []
    let persistentCalls = 0
    yield* ctx.agent.transform((editor) => {
      persistentCalls += 1
      editor.update(persistentID, (agent) => {
        agent.mode = "primary"
        agent.hidden = false
        agent.description = "A28 persistent agent"
      })
      editor.default(persistentID)
    })

    const get = (id: string) => ctx.agent.get({ agentID: Agent.ID.make(id) })
    const lookupError = (id: string) => get(id).pipe(Effect.match({
      onFailure: message,
      onSuccess: () => null,
    }))
    const read = () => Effect.gen(function* () {
      return {
        persistent: yield* get(persistentID),
        list: yield* ctx.agent.list(),
        errorLookup: yield* lookupError("a28-a-error"),
        interruptLookup: yield* lookupError("a28-b-interrupt"),
        lexicalLookup: yield* lookupError(lexicalID),
        calls: [...calls],
        observations: [...observations],
      }
    }).pipe(Effect.orDie)

    const registerTemporary = (agentID: string, description: string) => Effect.gen(function* () {
      yield* Effect.addFinalizer(() => Effect.promise(() => appendFile(`${ctx.location.directory}/${agentID}-marker`, "finalized\n")))
      yield* ctx.agent.transform((editor) => {
        const before = snapshot(editor.list())
        editor.update(agentID, (agent) => {
          agent.mode = "primary"
          agent.hidden = false
          agent.description = description
        })
        editor.update(lexicalID, (agent) => {
          agent.mode = "primary"
          agent.hidden = false
          agent.description = "A28 lexical first agent"
        })
        const inserted = snapshot(editor.list())
        editor.default(agentID)
        calls.push({ before, inserted, after: snapshot(editor.list()) })
      })
      const agents = [yield* get(persistentID), yield* get(agentID), yield* get(lexicalID)]
      const list = yield* ctx.agent.list()
      const visible = list.location.directory === ctx.location.directory &&
        list.data[0]?.id === Agent.ID.make(agentID) &&
        agents.every((response) =>
          response.location.directory === ctx.location.directory &&
          list.data.some((agent) => agent.id === response.data.id && agent.description === response.data.description)
        )
      if (!visible) return yield* Effect.die(new Error("A28 temporary default was not visible"))
      observations.push({
        first: list.data[0]?.id,
        list: snapshot(list.data),
        reads: snapshot(agents.map((response) => response.data)),
      })
      return visible
    }).pipe(Effect.orDie)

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
        return { visible, message: message(error), after: yield* read() }
      }).pipe(Effect.orDie),
      interruptScope: () => Effect.gen(function* () {
        const ready = yield* Deferred.make<Exit.Exit<boolean, unknown>>()
        const fiber = yield* Effect.forkChild(
          Effect.scoped(
            Effect.gen(function* () {
              const result = yield* Effect.exit(registerTemporary("a28-b-interrupt", "A28 interrupt agent"))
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
