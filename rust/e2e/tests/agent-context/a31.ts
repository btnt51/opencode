import { appendFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin/effect"
import { Agent } from "@opencode/schema/agent"
import { Location } from "@opencode/schema/location"
import { Effect, Schema } from "effect"

const ids = ["a31-z", "a31-m", "a31-a", "a31-false"] as const
const lookup = Schema.Struct({
  response: Schema.NullOr(Location.response(Agent.Info)),
  error: Schema.NullOr(Schema.String),
})
const catalog = Schema.Struct({
  gets: Schema.Array(lookup),
  list: Location.response(Schema.Array(Agent.Info)),
  records: Schema.Array(Schema.String),
  events: Schema.Array(Schema.Unknown),
  unchanged: Schema.Array(Schema.Boolean),
})
const scoped = {
  input: Schema.Unknown,
  output: Schema.Struct({
    inside: catalog,
    replay: catalog,
    third: Schema.NullOr(Schema.Struct({ inside: catalog, replay: catalog, after: catalog, restored: catalog })),
    after: catalog,
  }),
}
const definition = Rpc.define({
  id: "fixture.agent-context.a31",
  methods: {
    read: { input: Schema.Unknown, output: catalog },
    reload: { input: Schema.Unknown, output: catalog },
    edit: scoped,
    append: scoped,
    replace: scoped,
    copyRules: scoped,
    singleRule: scoped,
    editFirst: scoped,
    insertSecond: scoped,
    prependDeny: scoped,
    copiedInsert: scoped,
    duplicateAsk: scoped,
  },
  events: {},
})

export default Plugin.define({
  id: "fixture.agent-context.a31",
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
    // Keep references to earlier public responses so a later rebuild cannot silently change them.
    const retained: { value: unknown; saved: string }[] = []
    const read = () => Effect.gen(function* () {
      const current = { events: events.splice(0), records: [...records] }
      const value = {
        gets: yield* Effect.all(ids.map(get)),
        list: yield* ctx.agent.list(),
      }
      const unchanged = retained.map((previous) => JSON.stringify(previous.value) === previous.saved)
      retained.push({ value, saved: JSON.stringify(value) })
      return { ...current, ...value, unchanged }
    }).pipe(Effect.orDie)
    const reload = () => Effect.gen(function* () {
      yield* ctx.agent.reload()
      return yield* read()
    }).pipe(Effect.orDie)

    const marker = (name: string) => Effect.promise(() =>
      appendFile(`${ctx.location.directory}/a31-${name}-marker`, "finalized\n")
    )
    yield* Effect.addFinalizer(() => marker("owner"))

    const runThird = (operation: "append" | "duplicateAsk" | "singleRule") => Effect.gen(function* () {
      const result = yield* Effect.scoped(Effect.gen(function* () {
        yield* Effect.addFinalizer(() => marker(`${operation}-third`))
        yield* ctx.agent.transform((editor) => {
          observe(editor, "third")
          if (operation !== "singleRule") return
          const removed = editor.remove(ids[0])
          observe(editor, "removed", removed === undefined)
          const added = editor.update(ids[0], (agent) => {
            observe(editor, "new", agent)
            agent.description = "recreated z"
          })
          observe(editor, "created", added === undefined)
        })
        return { inside: yield* read(), replay: yield* reload() }
      }))
      return { ...result, after: yield* read(), restored: yield* reload() }
    }).pipe(Effect.orDie)

    const run = (
      operation: "edit" | "append" | "replace" | "copyRules" | "singleRule" | "editFirst" | "insertSecond"
        | "prependDeny" | "copiedInsert" | "duplicateAsk",
    ) =>
      Effect.gen(function* () {
        const result = yield* Effect.scoped(Effect.gen(function* () {
          yield* Effect.addFinalizer(() => marker(operation))
          yield* ctx.agent.transform((editor) => {
            observe(editor, "temporary")
            for (const id of [ids[1], ids[2]]) {
              const added = editor.update(id, (agent) => {
                observe(editor, "new", agent)
                agent.description = `temporary ${id}`
              })
              observe(editor, "created", added === undefined)
            }
            const updated = editor.update(ids[0], (agent) => {
              observe(editor, "existing", agent)
              if (operation === "edit") {
                agent.description = "edited z"
                agent.id = Agent.ID.make(ids[3])
                return
              }
              const ask = { action: "external_directory", resource: "*", effect: "ask" } as const
              const deny = { action: "external_directory", resource: "fixture/*", effect: "deny" } as const
              if (operation === "append") agent.permissions.push(ask, deny)
              if (operation === "replace") agent.permissions = [deny, ask, { ...deny }]
              if (operation === "copyRules") agent.permissions = structuredClone(agent.permissions)
              if (operation === "singleRule") agent.permissions = [{ action: "*", resource: "*", effect: "allow" }]
              if (operation === "editFirst") {
                const first = agent.permissions[0]
                if (!first) throw new Error("Missing initial permission")
                first.effect = "deny"
              }
              if (operation === "insertSecond") agent.permissions.splice(1, 0, { ...deny, resource: "*" })
              if (operation === "prependDeny") agent.permissions.unshift({ action: "*", resource: "*", effect: "deny" })
              if (operation === "copiedInsert") {
                const copy = structuredClone(agent.permissions)
                copy.splice(1, 0, { ...deny, resource: "*" })
                agent.permissions = copy
              }
              if (operation === "duplicateAsk") agent.permissions.push(ask, { ...ask })
              observe(editor, "changed", agent)
            })
            observe(editor, "updated", updated === undefined)
            editor.default(ids[1])
            observe(editor, "default-m")
          })
          const inside = yield* read()
          const replay = yield* reload()
          const third = operation === "append" || operation === "duplicateAsk" || operation === "singleRule"
            ? yield* runThird(operation)
            : null
          return { inside, replay, third }
        }))
        return { ...result, after: yield* read() }
      }).pipe(Effect.orDie)

    yield* ctx.rpc.register(definition, {
      read,
      reload,
      edit: () => run("edit"),
      append: () => run("append"),
      replace: () => run("replace"),
      copyRules: () => run("copyRules"),
      singleRule: () => run("singleRule"),
      editFirst: () => run("editFirst"),
      insertSecond: () => run("insertSecond"),
      prependDeny: () => run("prependDeny"),
      copiedInsert: () => run("copiedInsert"),
      duplicateAsk: () => run("duplicateAsk"),
    })
  }).pipe(Effect.orDie),
})
