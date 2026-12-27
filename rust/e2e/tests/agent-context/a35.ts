import { appendFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin/effect"
import { Agent } from "@opencode/schema/agent"
import { Location } from "@opencode/schema/location"
import { Effect, Schema } from "effect"

const primary = ["a35-z", "a35-m", "a35-a", "build"] as const
const ids = [...primary, "a35-missing"] as const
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
const definition = Rpc.define({
  id: "fixture.agent-context.a35",
  methods: {
    read: { input: Schema.Unknown, output: catalog },
    reload: { input: Schema.Unknown, output: catalog },
    scoped: {
      input: Schema.Unknown,
      output: Schema.Struct({ inside: catalog, replay: catalog, after: catalog }),
    },
  },
  events: {},
})

export default Plugin.define({
  id: "fixture.agent-context.a35",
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
      observe(editor, "before")
      const cleared = editor.remove("build")
      observe(editor, "cleared", cleared === undefined)
      for (const id of primary) {
        const updated = editor.update(id, (agent) => {
          agent.mode = "primary"
          agent.hidden = false
          agent.description = `A35 ${id}`
        })
        observe(editor, `created ${id}`, updated === undefined)
      }
      editor.default("a35-m")
      observe(editor, "default")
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
      appendFile(`${ctx.location.directory}/a35-${name}-marker`, "finalized\n")
    )
    yield* Effect.addFinalizer(() => marker("owner"))

    yield* ctx.rpc.register(definition, {
      read,
      reload,
      scoped: () => Effect.gen(function* () {
        const result = yield* Effect.scoped(Effect.gen(function* () {
          yield* Effect.addFinalizer(() => marker("scope"))
          yield* ctx.agent.transform((editor) => {
            observe(editor, "temporary")
            for (const id of ["a35-m", "a35-m", "a35-missing"]) {
              const removed = editor.remove(id)
              observe(editor, `removed ${id}`, removed === undefined)
            }
          })
          return { inside: yield* read(), replay: yield* reload() }
        }))
        return { ...result, after: yield* read() }
      }).pipe(Effect.orDie),
    })
  }).pipe(Effect.orDie),
})
