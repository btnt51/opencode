import { deepStrictEqual, notStrictEqual, ok, strictEqual } from "node:assert"
import { existsSync, readFileSync } from "node:fs"
import { appendFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin/effect"
import { Location } from "@opencode/schema/location"
import { Model } from "@opencode/schema/model"
import { Provider } from "@opencode/schema/provider"
import { Effect, Schema, Scope } from "effect"

const id = "fixture.model-context.d27"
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
  list: () => readonly T[],
  get: (id: string) => T | undefined,
) {
  const entries = list()
  const second = list()
  const third = list()
  ok(Array.isArray(entries) && Array.isArray(second) && Array.isArray(third))
  notStrictEqual(entries, second)
  notStrictEqual(entries, third)
  notStrictEqual(second, third)
  strictEqual(entries.length, second.length)
  strictEqual(entries.length, third.length)
  strictEqual(second.length, third.length)
  for (const [index, entry] of entries.entries()) {
    strictEqual(entry, second[index])
    strictEqual(entry, third[index])
    strictEqual(second[index], third[index])
    const current = get(entry.provider.id)
    strictEqual(entry, current)
    strictEqual(second[index], current)
    strictEqual(third[index], current)
  }
  return entries
}

export default Plugin.define({
  id,
  effect: (ctx) => Effect.gen(function* () {
    const marker = `${ctx.location.directory}/d27-marker`
    const scoped = `${ctx.location.directory}/d27-scope-marker`
    yield* Effect.addFinalizer(() => Effect.promise(() => appendFile(marker, "finalized\n")))
    const initial = yield* ctx.provider.list()
    deepStrictEqual(initial, { location: ctx.location, data: initial.data })
    ok(Array.isArray(initial.data))
    const baseline = structuredClone(initial)
    const calls: string[] = []
    const x = Provider.ID.make("zz-x")
    const y = Provider.ID.make("aa-y")
    const env = { type: "env", name: "TEST_UNUSED" } as const
    const first = info({
      id: x, name: "X", activation: "enabled", package: "", headers: { "x-fixture": "before" },
    })
    const other = info({ id: y, name: "Y", activation: "enabled", package: "" })
    const model = (provider: typeof x, name: string) => ({ ...Model.Info.default(provider, Model.ID.make(name)), name })
    const models = [model(x, "z"), model(x, "a")]
    const hidden = [model(y, "hidden")]
    const record = (provider: Provider.Info, items: Model.Info[], sourceConnection?: typeof env) => ({
      provider, models: items.map((item) => [item.id, item]), sourceConnection,
    })
    const visibleRecord = record(first, models)
    const hiddenRecord = record(other, hidden, env)
    type Entry = {
      provider: Provider.Info
      models: ReadonlyMap<string, Model.Info>
      sourceConnection?: unknown
    }
    const records = (entries: readonly Entry[]) => entries.map((entry) => ({
      provider: entry.provider, models: [...entry.models], sourceConnection: entry.sourceConnection,
    }))
    let original: ReturnType<typeof records> | undefined
    function checkRecords(entries: readonly Entry[], expected: (typeof visibleRecord)[], references?: readonly Entry[]) {
      ok(original)
      strictEqual(entries.length, original.length + expected.length)
      if (references) {
        strictEqual(references.length, original.length)
        references.forEach((entry, index) => strictEqual(entries[index], entry))
      }
      deepStrictEqual(records(entries.slice(original.length)), expected)
    }
    function checkOriginal(entries: readonly Entry[]) {
      ok(original)
      strictEqual(Bun.deepEquals(records(entries.slice(0, original.length)), original, true), true)
    }
    const a = yield* ctx.provider.transform((editor) => {
      calls.push("A")
      const list = () => checkLists(() => editor.list(), (id) => editor.get(id))
      const before = [...list()]
      original ??= structuredClone(records(before))
      checkRecords(before, [])
      strictEqual(editor.get(x), undefined)
      strictEqual(editor.get(y), undefined)
      editor.add({ info: structuredClone(first), models: structuredClone(models) })
      const added = list()
      checkRecords(added, [visibleRecord], before)
      strictEqual(editor.get(y), undefined)
      editor.add({ info: structuredClone(other), models: structuredClone(hidden), sourceConnection: { ...env } })
      const entries = list()
      checkRecords(entries, [visibleRecord, hiddenRecord], before)
      checkOriginal(entries)
    })
    const outer = yield* Effect.scope
    let observer: typeof a | undefined
    const byID = (a: { id: string }, b: { id: string }) => a.id.localeCompare(b.id)
    const read = (name: "A" | "AB") => Effect.gen(function* () {
      const before = [...calls]
      const list = yield* ctx.provider.list()
      deepStrictEqual(list, { location: ctx.location, data: list.data })
      ok(Array.isArray(list.data))
      const available = name === "AB" ? [...baseline.data] : [...baseline.data, first]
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
          deepStrictEqual(result, { location: ctx.location, data: first })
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
    yield* read("A")
    yield* ctx.rpc.register(definition, {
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
        deepStrictEqual(calls, afterA)
        return { before, afterC, afterA, list }
      }).pipe(Effect.orDie),
      scope: () => Effect.gen(function* () {
        const before = [...calls]
        const snapshots = yield* Effect.scoped(Effect.gen(function* () {
          yield* Effect.addFinalizer(() => Effect.promise(() => appendFile(scoped, "finalized\n")))
          yield* ctx.provider.transform((editor) => {
            calls.push("B")
            ok(original)
            const list = () => checkLists(() => editor.list(), (id) => editor.get(id))
            const early = list()
            const references = [...early]
            checkRecords(early, [visibleRecord, hiddenRecord])
            editor.remove(x)
            const current = list()
            strictEqual(editor.get(x), undefined)
            checkRecords(current, [hiddenRecord], references.slice(0, original.length))
            checkOriginal(current)
            strictEqual(current.at(-1), references.at(-1))
            strictEqual(early.length, references.length)
            references.forEach((entry, index) => strictEqual(early[index], entry))
            checkRecords(early, [visibleRecord, hiddenRecord])
          })

          const beforeC = [...calls]
          let removed = true
          const c = yield* ctx.provider.transform((editor) => {
            calls.push("C")
            ok(original)
            const entries = checkLists(() => editor.list(), (id) => editor.get(id))
            const expected = removed ? [hiddenRecord] : [visibleRecord, hiddenRecord]
            checkRecords(entries, expected)
            checkOriginal(entries)
            if (removed) strictEqual(editor.get(x), undefined)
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
