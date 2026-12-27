import { appendFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin/effect"
import { Agent } from "@opencode/schema/agent"
import { Location } from "@opencode/schema/location"
import { Cause, Deferred, Effect, Exit, Fiber, Schema } from "effect"

const ids = ["a32-z", "a32-m", "a32-a", "a32-false"] as const
const lookup = Schema.Struct({
  response: Schema.NullOr(Location.response(Agent.Info)),
  error: Schema.NullOr(Schema.String),
})
const catalog = Schema.Struct({
  gets: Schema.Array(lookup),
  list: Location.response(Schema.Array(Agent.Info)),
  records: Schema.Array(Schema.String),
  events: Schema.Array(Schema.Unknown),
})
const observations = {
  readyError: Schema.NullOr(Schema.String),
  inside: Schema.Array(catalog),
  after: catalog,
}
const definition = Rpc.define({
  id: "fixture.agent-context.a32",
  methods: {
    read: { input: Schema.Unknown, output: catalog },
    reload: { input: Schema.Unknown, output: catalog },
    failScope: {
      input: Schema.Unknown,
      output: Schema.Struct({ ...observations, message: Schema.NullOr(Schema.String) }),
    },
    interruptScope: {
      input: Schema.Unknown,
      output: Schema.Struct({ ...observations, interrupted: Schema.Boolean }),
    },
  },
  events: {},
})

export default Plugin.define({
  id: "fixture.agent-context.a32",
  effect: (ctx) => Effect.gen(function* () {
    const records: string[] = []
    const events: unknown[] = []
    // Keep complete immutable snapshots without duplicating unrelated agents at every step.
    const record = (value: unknown) => {
      if (value === undefined) return null
      const json = JSON.stringify(value)
      const index = records.indexOf(json)
      return index < 0 ? records.push(json) - 1 : index
    }
    const observe = (
      editor: { get(id: string): unknown; list(): readonly unknown[] },
      stage: string,
      value?: unknown,
    ) => {
      const entries = ids.map((id) => editor.get(id))
      const list = editor.list()
      events.push({
        stage,
        value: record(value),
        entries: entries.map(record),
        missing: entries.map((entry) => entry === undefined),
        array: Array.isArray(list),
        list: list.map(record),
      })
    }

    yield* ctx.agent.transform((editor) => {
      observe(editor, "persistent")
      const result = editor.update(ids[0], (agent) => {
        observe(editor, "new", agent)
        agent.description = "persistent z"
      })
      observe(editor, "created", result === undefined)
      editor.default(ids[0])
      observe(editor, "default-z")
    })

    const get = (id: string) => ctx.agent.get({ agentID: Agent.ID.make(id) }).pipe(Effect.match({
      onFailure: (error) => ({ response: null, error: error instanceof Error ? error.message : String(error) }),
      onSuccess: (response) => ({ response, error: null }),
    }))
    const read = () => Effect.gen(function* () {
      return {
        events: events.splice(0),
        records: [...records],
        gets: yield* Effect.all(ids.map(get)),
        list: yield* ctx.agent.list(),
      }
    }).pipe(Effect.orDie)
    const reload = () => Effect.gen(function* () {
      yield* ctx.agent.reload()
      return yield* read()
    }).pipe(Effect.orDie)

    const marker = (name: string) => Effect.promise(() =>
      appendFile(`${ctx.location.directory}/a32-${name}-marker`, "finalized\n")
    )
    yield* Effect.addFinalizer(() => marker("owner"))

    const prepare = (phase: "failScope" | "interruptScope", inside: (typeof catalog.Type)[]) => Effect.gen(function* () {
      yield* Effect.addFinalizer(() => marker(phase))
      yield* ctx.agent.transform((editor) => {
        observe(editor, "temporary")
        for (const id of [ids[1], ids[2]]) {
          const added = editor.update(id, (agent) => {
            observe(editor, "new", agent)
            agent.description = `${phase} ${id}`
          })
          observe(editor, "created", added === undefined)
        }
        const updated = editor.update(ids[0], (agent) => {
          observe(editor, "existing", agent)
          agent.description = `${phase} ${ids[0]}`
          const first = agent.permissions[0]
          if (!first) throw new Error("Missing initial permission")
          first.effect = "deny"
          observe(editor, "changed", agent)
          agent.id = Agent.ID.make(ids[3])
        })
        observe(editor, "updated", updated === undefined)
        editor.default(ids[1])
        observe(editor, "default-m")
      })
      const current = yield* read()
      inside.push(current)
      if (current.list.location.directory !== ctx.location.directory) {
        return `agent.list returned directory ${current.list.location.directory}, expected ${ctx.location.directory}`
      }
      if (current.list.data[0]?.id !== Agent.ID.make(ids[1])) {
        return `agent.list first id was ${current.list.data[0]?.id}, expected ${ids[1]}`
      }
      for (const [index, id] of ids.slice(0, 3).entries()) {
        const lookup = current.gets[index]
        const response = lookup?.response
        if (!response) return `agent.get(${id}) failed with ${lookup?.error}`
        if (response.location.directory !== ctx.location.directory) {
          return `agent.get(${id}) returned directory ${response.location.directory}, expected ${ctx.location.directory}`
        }
        if (response.data.id !== Agent.ID.make(id) || response.data.description !== `${phase} ${id}`) {
          return `agent.get(${id}) returned id ${response.data.id} and description ${response.data.description}`
        }
        const entry = current.list.data.find((agent) => agent.id === response.data.id)
        if (!entry || entry.description !== response.data.description) {
          return `agent.list description for ${id} was ${entry?.description}, expected ${response.data.description}`
        }
      }
      return null
    }).pipe(Effect.orDie)

    yield* ctx.rpc.register(definition, {
      read,
      reload,
      failScope: () => Effect.gen(function* () {
        const inside: (typeof catalog.Type)[] = []
        const result = yield* Effect.scoped(Effect.gen(function* () {
          const reason = yield* prepare("failScope", inside)
          if (reason !== null) return reason
          return yield* Effect.fail(new Error("A32 scope failure"))
        })).pipe(Effect.match({
          onFailure: (error) => ({ message: error.message, readyError: null }),
          onSuccess: (readyError) => ({ message: null, readyError }),
        }))
        return { ...result, inside, after: yield* read() }
      }).pipe(Effect.orDie),
      interruptScope: () => Effect.gen(function* () {
        const inside: (typeof catalog.Type)[] = []
        const ready = yield* Deferred.make<Exit.Exit<string | null, unknown>>()
        const fiber = yield* Effect.forkChild(Effect.scoped(Effect.gen(function* () {
          const result = yield* Effect.exit(prepare("interruptScope", inside))
          yield* Deferred.succeed(ready, result)
          if (Exit.isFailure(result) || result.value !== null) return
          return yield* Effect.never
        })))
        const result = yield* Deferred.await(ready)
        if (Exit.isFailure(result)) {
          yield* Fiber.await(fiber)
          return yield* Effect.failCause(result.cause)
        }
        if (result.value !== null) {
          yield* Fiber.await(fiber)
          return { interrupted: false, readyError: result.value, inside, after: yield* read() }
        }
        yield* Fiber.interrupt(fiber)
        const exit = yield* Fiber.await(fiber)
        const interrupted = Exit.isFailure(exit) && Cause.hasInterruptsOnly(exit.cause)
        return { interrupted, readyError: null, inside, after: yield* read() }
      }).pipe(Effect.orDie),
    })
  }).pipe(Effect.orDie),
})
