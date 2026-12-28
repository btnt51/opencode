import { deepStrictEqual, notStrictEqual, ok, strictEqual } from "node:assert"
import { existsSync, readFileSync } from "node:fs"
import { appendFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin/effect"
import { Location } from "@opencode/schema/location"
import { Model } from "@opencode/schema/model"
import { Provider } from "@opencode/schema/provider"
import { Effect, Schema, Scope } from "effect"

const id = "fixture.model-context.d23"
const info = Schema.decodeUnknownSync(Provider.Info)
const catalog = Location.response(Schema.Array(Provider.Info))
const journal = Schema.Array(Schema.String)
const reading = Schema.Struct({
  before: journal,
  list: catalog,
  x: Schema.NullOr(Location.response(Provider.Info)),
  y: Location.response(Provider.Info),
  after: journal,
})
const replay = Schema.Struct({ before: journal, isUndefined: Schema.Boolean, after: journal })
const definition = Rpc.define({
  id,
  methods: {
    steps: { input: Schema.Unknown, output: Schema.Array(journal) },
    baseline: { input: Schema.Unknown, output: catalog },
    read: { input: Schema.Unknown, output: reading },
    scope: {
      input: Schema.Unknown,
      output: Schema.Struct({
        before: journal,
        beforeC: journal,
        first: reading,
        second: reading,
        reload: replay,
        inside: reading,
        after: journal,
        restored: reading,
      }),
    },
    reload: { input: Schema.Unknown, output: replay },
    cleanup: {
      input: Schema.Unknown,
      output: Schema.Struct({ before: journal, afterC: journal, afterA: journal, list: catalog }),
    },
  },
  events: {},
})

function checkLists<T extends { provider: { id: string } }>(
  entries: readonly T[],
  again: readonly T[],
  get: (id: string) => T | undefined,
) {
  notStrictEqual(again, entries)
  strictEqual(again.length, entries.length)
  entries.forEach((entry, index) => {
    strictEqual(again[index], entry)
    strictEqual(get(entry.provider.id), entry)
  })
  return entries
}

export default Plugin.define({
  id,
  effect: (ctx) => Effect.gen(function* () {
    const marker = `${ctx.location.directory}/d23-marker`
    const scoped = `${ctx.location.directory}/d23-scope-marker`
    yield* Effect.addFinalizer(() => Effect.promise(() => appendFile(marker, "finalized\n")))
    const initial = yield* ctx.provider.list()
    deepStrictEqual(initial, { location: ctx.location, data: initial.data })
    ok(Array.isArray(initial.data))
    const baseline = structuredClone(initial)
    const calls: string[] = []
    const x = Provider.ID.make("d23-zz-x")
    const y = Provider.ID.make("d23-aa-y")
    const env = { type: "env", name: "TEST_UNUSED" } as const
    const first = info({
      id: x, name: "X", activation: "enabled", package: "", headers: { "x-fixture": "before" },
    })
    const updated = { ...first, name: "updated" }
    const other = info({ id: y, name: "Y", activation: "enabled", package: "" })
    const models = ["a", "b", "c"].map((key) => ({ ...Model.Info.default(x, Model.ID.make(key)), name: key }))
    const [one, two, three] = models
    const changed = { ...one, name: "updated" }
    const final = [changed, three]
    let original: unknown[] | undefined
    function check<T extends {
      provider: Provider.Info
      models: ReadonlyMap<string, Model.Info>
      sourceConnection?: unknown
    }>(
      get: (id: string) => T | undefined,
      list: () => readonly T[],
      expected?: Provider.Info,
      expectedModels: Model.Info[] = [],
      state: "missing" | "added" | "present" = "present",
    ) {
      const addedY = state === "added"
      const hasY = state !== "missing"
      const target = get(addedY ? y : x)
      const current = addedY ? get(x) : target
      if (expected) {
        ok(current)
        deepStrictEqual(current.provider, expected)
        deepStrictEqual([...current.models], expectedModels.map((model) => [model.id, model]))
        strictEqual(current.sourceConnection, undefined)
        for (const model of models) {
          deepStrictEqual(current.models.get(model.id), expectedModels.find((item) => item.id === model.id))
        }
      } else {
        strictEqual(current, undefined)
        strictEqual(get(x), undefined)
      }
      const second = addedY ? target : get(y)
      if (hasY) {
        ok(second)
        deepStrictEqual(second.provider, other)
        deepStrictEqual([...second.models], [])
        deepStrictEqual(second.sourceConnection, env)
      } else {
        strictEqual(second, undefined)
      }
      const entries = checkLists(list(), list(), get)
      const records = entries.map((entry) => ({
        provider: entry.provider, models: [...entry.models], sourceConnection: entry.sourceConnection,
      }))
      original ??= structuredClone(records)
      if (expected) strictEqual(current, entries[original.length])
      if (hasY) strictEqual(second, entries.at(-1))
      strictEqual(Bun.deepEquals(records, [
        ...original,
        ...(expected ? [{
          provider: expected, models: expectedModels.map((model) => [model.id, model]), sourceConnection: undefined,
        }] : []),
        ...(hasY ? [{ provider: other, models: [], sourceConnection: env }] : []),
      ], true), true)
    }
    const byID = (a: { id: string }, b: { id: string }) => a.id.localeCompare(b.id)
    const read = (name: "A" | "AB") => Effect.gen(function* () {
      const before = [...calls]
      const list = yield* ctx.provider.list()
      deepStrictEqual(list, { location: ctx.location, data: list.data })
      ok(Array.isArray(list.data))
      const available = name === "AB" ? [...baseline.data] : [...baseline.data, updated]
      deepStrictEqual([...list.data].sort(byID), available.sort(byID))
      const current = yield* ctx.provider.get({ providerID: x }).pipe(Effect.match({
        onFailure: (error) => {
          strictEqual(name, "AB")
          ok(error instanceof Error)
          strictEqual(error.message, `Provider not found: ${x}`)
          return null
        },
        onSuccess: (result) => {
          strictEqual(name, "A")
          deepStrictEqual(result, { location: ctx.location, data: updated })
          return result
        },
      }))
      const bound = yield* ctx.provider.get({ providerID: y })
      deepStrictEqual(bound, { location: ctx.location, data: other })
      return { before, list, x: current, y: bound, after: [...calls] }
    }).pipe(Effect.orDie)
    const reload = () => Effect.gen(function* () {
      const before = [...calls]
      const result = yield* ctx.provider.reload()
      return { before, isUndefined: result === undefined, after: [...calls] }
    }).pipe(Effect.orDie)
    const restored = () => Effect.gen(function* () {
      const list = yield* ctx.provider.list()
      deepStrictEqual(list, { location: ctx.location, data: baseline.data })
      for (const providerID of [x, y]) {
        yield* ctx.provider.get({ providerID }).pipe(Effect.match({
          onFailure: (error) => {
            ok(error instanceof Error)
            strictEqual(error.message, `Provider not found: ${providerID}`)
          },
          onSuccess: () => { throw new Error("Disposed provider still available") },
        }))
      }
      return list
    }).pipe(Effect.orDie)
    const steps: string[][] = []
    const completed = yield* Effect.scoped(Effect.gen(function* () {
      yield* ctx.provider.transform((editor) => {
        const log: string[] = []
        steps.push(log)
        const get = (id: string) => editor.get(id)
        const inspect = (provider?: Provider.Info, expected?: Model.Info[], hasY = false) =>
          check(get, () => editor.list(), provider, expected, hasY ? "added" : "missing")
        inspect()
        strictEqual(editor.list().length, original?.length)
        log.push("missing")
        editor.add({ info: structuredClone(first), models: [structuredClone(one)] })
        inspect(first, [one])
        log.push("add X")
        editor.models.set(x, structuredClone(models))
        inspect(first, models)
        log.push("models.set")
        editor.models.update(x, one.id, (model) => {
          model.name = "updated"
        })
        inspect(first, [changed, two, three])
        log.push("models.update")
        editor.models.remove(x, two.id)
        inspect(first, final)
        log.push("models.remove")
        editor.update(x, (provider) => {
          provider.name = "updated"
        })
        inspect(updated, final)
        log.push("update X")
        editor.add({ info: { ...other }, models: [], sourceConnection: { ...env } })
        inspect(updated, final, true)
        log.push("add Y")
      })
      yield* read("A")
      ok(steps.length)
      return structuredClone(steps)
    }))
    yield* restored()
    deepStrictEqual(steps, completed)
    const a = yield* ctx.provider.transform((editor) => {
      calls.push("A")
      const get = (id: string) => editor.get(id)
      editor.add({ info: structuredClone(updated), models: structuredClone(final) })
      check(get, () => editor.list(), updated, final, "missing")
      editor.add({ info: { ...other }, models: [], sourceConnection: { ...env } })
      check(get, () => editor.list(), updated, final, "added")
    })
    const outer = yield* Effect.scope
    let observer: typeof a | undefined
    yield* read("A")
    yield* ctx.rpc.register(definition, {
      steps: () => Effect.sync(() => {
        deepStrictEqual(steps, completed)
        return steps
      }),
      baseline: () => Effect.succeed(baseline),
      read: () => read("A"),
      reload,
      cleanup: () => Effect.gen(function* () {
        const before = [...calls]
        ok(observer)
        yield* observer.dispose
        const afterC = [...calls]
        yield* read("A")
        deepStrictEqual(calls, afterC)
        yield* a.dispose
        const afterA = [...calls]
        const list = yield* restored()
        deepStrictEqual(calls, afterA)
        return { before, afterC, afterA, list }
      }).pipe(Effect.orDie),
      scope: () => Effect.gen(function* () {
        const before = [...calls]
        const snapshots = yield* Effect.scoped(Effect.gen(function* () {
          yield* Effect.addFinalizer(() => Effect.promise(() => appendFile(scoped, "finalized\n")))
          yield* ctx.provider.transform((editor) => {
            calls.push("B")
            const get = (id: string) => editor.get(id)
            check(get, () => editor.list(), updated, final)
            editor.remove(x)
            check(get, () => editor.list())
          })

          const beforeC = [...calls]
          let removed = true
          const c = yield* ctx.provider.transform((editor) => {
            calls.push("C")
            const get = (id: string) => editor.get(id)
            check(get, () => editor.list(), removed ? undefined : updated, final)
          }).pipe(Effect.provideService(Scope.Scope, outer))
          observer = c
          const first = yield* read("AB")
          const second = yield* read("AB")
          const replay = yield* reload()
          const inside = yield* read("AB")
          strictEqual(existsSync(marker), false)
          strictEqual(existsSync(scoped), false)
          removed = false
          return { beforeC, first, second, reload: replay, inside }
        }))
        const after = [...calls]
        strictEqual(readFileSync(scoped, "utf8"), "finalized\n")
        return { before, ...snapshots, after, restored: yield* read("A") }
      }).pipe(Effect.orDie),
    })
  }).pipe(Effect.orDie),
})
