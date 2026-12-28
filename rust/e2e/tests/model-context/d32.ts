import { deepStrictEqual, ok, strictEqual } from "node:assert"
import { existsSync, readFileSync } from "node:fs"
import { appendFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin/effect"
import { Location } from "@opencode/schema/location"
import { Model } from "@opencode/schema/model"
import { Provider } from "@opencode/schema/provider"
import { Cause, Deferred, Effect, Exit, Fiber, Schema, Scope } from "effect"

const id = "fixture.model-context.d32"
const info = Schema.decodeUnknownSync(Provider.Info)
const catalog = Location.response(Schema.Array(Provider.Info))
const journal = Schema.Array(Schema.String)
const reading = Schema.Struct({
  before: journal,
  list: catalog,
  x: Location.response(Provider.Info),
  y: Location.response(Provider.Info),
  after: journal,
})
const replay = Schema.Struct({ before: journal, isUndefined: Schema.Boolean, after: journal })
const scope = {
  input: Schema.Unknown,
  output: Schema.Struct({
    before: journal,
    beforeC: journal,
    inside: journal,
    snapshot: reading,
    reload: replay,
    after: journal,
    restored: reading,
    outcome: Schema.String,
  }),
}
const definition = Rpc.define({
  id,
  methods: {
    baseline: { input: Schema.Unknown, output: catalog },
    read: { input: Schema.Unknown, output: reading },
    failScope: scope,
    interruptScope: scope,
    reload: { input: Schema.Unknown, output: replay },
    cleanup: {
      input: Schema.Unknown,
      output: Schema.Struct({ before: journal, afterC: journal, afterA: journal, list: catalog }),
    },
  },
  events: {},
})

export default Plugin.define({
  id,
  effect: (ctx) => Effect.gen(function* () {
    const marker = `${ctx.location.directory}/d32-marker`
    const scoped = `${ctx.location.directory}/d32-scope-marker`
    yield* Effect.addFinalizer(() => Effect.promise(() => appendFile(marker, "finalized\n")))
    const initial = yield* ctx.provider.list()
    deepStrictEqual(initial, { location: ctx.location, data: initial.data })
    ok(Array.isArray(initial.data))
    const baseline = structuredClone(initial)
    const calls: string[] = []
    const x = Provider.ID.make("zz-x")
    const y = Provider.ID.make("aa-y")
    const z = Provider.ID.make("mm-z")
    const env = { type: "env", name: "TEST_UNUSED" } as const
    const first = info({
      id: x, name: "X", activation: "enabled", package: "", headers: { "x-fixture": "before" },
    })
    const anthropic = info({
      id: x, name: "Updated X", activation: "enabled", package: "@opencode/ai/providers/anthropic",
      headers: { "x-fixture": "after" },
    })
    const cleared = { settings: undefined, body: undefined, variants: undefined }
    const updated = { ...anthropic, ...cleared }
    const empty = { id: z, name: z, activation: "auto", package: "" }
    const created = info({ ...empty, name: "Created Z" })
    const other = info({ id: y, name: "Y", activation: "enabled", package: "" })
    const model = (provider: typeof x, name: string) => ({ ...Model.Info.default(provider, Model.ID.make(name)), name })
    const models = [model(x, "z"), model(x, "a")]
    const hidden = [model(y, "hidden")]
    const record = (provider: Provider.Info, items: Model.Info[], sourceConnection?: typeof env) => ({
      provider, models: items.map((item) => [item.id, item]), sourceConnection,
    })
    const visibleRecord = record(first, models)
    const changedRecord = record(updated, models)
    const createdRecord = record(created, [])
    const hiddenRecord = record(other, hidden, env)
    const renamed = info({ ...other, name: "Updated Y" })
    const renamedRecord = record(renamed, hidden, env)
    type Entry = {
      provider: Provider.Info
      models: ReadonlyMap<string, Model.Info>
      sourceConnection?: unknown
    }
    const records = (entries: readonly Entry[]) => entries.map((entry) => ({
      provider: entry.provider, models: [...entry.models], sourceConnection: entry.sourceConnection,
    }))
    let original: ReturnType<typeof records> | undefined
    function check(
      editor: { list(): readonly Entry[], get(id: string): Entry | undefined },
      expected: (typeof visibleRecord)[],
      references: readonly Entry[],
    ) {
      ok(original)
      const entries = [...editor.list()]
      strictEqual(entries.length, original.length + expected.length)
      references.forEach((entry, index) => strictEqual(entries[index], entry))
      entries.forEach((entry) => strictEqual(editor.get(entry.provider.id), entry))
      deepStrictEqual(records(entries.slice(original.length)), expected)
      for (const id of [x, y, z]) {
        if (!expected.some((entry) => entry.provider.id === id)) strictEqual(editor.get(id), undefined)
      }
      return entries
    }
    function checkOriginal(entries: readonly Entry[]) {
      ok(original)
      strictEqual(Bun.deepEquals(records(entries.slice(0, original.length)), original, true), true)
    }
    const a = yield* ctx.provider.transform((editor) => {
      calls.push("A")
      const before = [...editor.list()]
      original ??= structuredClone(records(before))
      check(editor, [], before)
      editor.add({ info: structuredClone(first), models: structuredClone(models) })
      const added = check(editor, [visibleRecord], before)
      editor.add({ info: structuredClone(other), models: structuredClone(hidden), sourceConnection: { ...env } })
      checkOriginal(check(editor, [visibleRecord, hiddenRecord], added))
    })
    const outer = yield* Effect.scope
    let observer: typeof a | undefined
    const byID = (a: { id: string }, b: { id: string }) => a.id.localeCompare(b.id)
    const publicInfo = (changed: boolean, provider: { id: string, settings?: unknown, body?: unknown, variants?: unknown }) => {
      if (provider.id !== x || !changed) return provider
      strictEqual(provider.settings, undefined)
      strictEqual(provider.body, undefined)
      strictEqual(provider.variants, undefined)
      return { ...cleared, ...provider }
    }
    const read = (name: "A" | "AB") => Effect.gen(function* () {
      const before = [...calls]
      const list = yield* ctx.provider.list()
      deepStrictEqual(list, { location: ctx.location, data: list.data })
      ok(Array.isArray(list.data))
      const expected = name === "AB" ? updated : first
      const available = [...baseline.data, expected]
      const actual = list.data.map((provider) => publicInfo(name === "AB", provider))
      deepStrictEqual(actual.sort(byID), available.sort(byID))
      const current = yield* ctx.provider.get({ providerID: x })
      deepStrictEqual({ ...current, data: publicInfo(name === "AB", current.data) }, {
        location: ctx.location, data: expected,
      })
      const bound = yield* ctx.provider.get({ providerID: y })
      deepStrictEqual(bound, { location: ctx.location, data: name === "AB" ? renamed : other })
      yield* ctx.provider.get({ providerID: z }).pipe(Effect.match({
        onFailure: (error) => {
          ok(error instanceof Error)
          strictEqual(error.message, `Provider not found: ${z}`)
        },
        onSuccess: () => { throw new Error("Temporary provider still available") },
      }))
      return { before, list, x: current, y: bound, after: [...calls] }
    }).pipe(Effect.orDie)
    const reload = () => Effect.gen(function* () {
      const before = [...calls]
      const result = yield* ctx.provider.reload()
      return { before, isUndefined: result === undefined, after: [...calls] }
    }).pipe(Effect.orDie)
    yield* read("A")
    let beforeC: string[] = []
    let changed = true
    let snapshot: typeof reading.Type | undefined
    let replayResult: { before: string[], after: string[], isUndefined: boolean } | undefined
    const temporary = Effect.gen(function* () {
      yield* Effect.addFinalizer(() => Effect.promise(() => appendFile(scoped, "finalized\n")))
      yield* ctx.provider.transform((editor) => {
        calls.push("B")
        const before = check(editor, [visibleRecord, hiddenRecord], [])
        const current = editor.get(x)
        ok(current)
        const provider = current.provider
        let updates = 0
        const result = editor.update(x, (value) => {
          strictEqual(++updates, 1)
          strictEqual(provider, value)
          deepStrictEqual(first, value)
          value.name = "Updated X"
          ok(value.headers)
          value.headers["x-fixture"] = "after"
          value.id = y
          value.package = "@ai-sdk/anthropic"
        })
        strictEqual(result, undefined)
        strictEqual(updates, 1)
        deepStrictEqual(provider, updated)
        strictEqual(current.provider, provider)
        check(editor, [changedRecord, hiddenRecord], before)
        let inserts = 0
        const inserted = editor.update(z, (value) => {
          strictEqual(++inserts, 1)
          deepStrictEqual(empty, value)
          value.name = "Created Z"
        })
        strictEqual(inserted, undefined)
        strictEqual(inserts, 1)
        check(editor, [changedRecord, hiddenRecord, createdRecord], before)
        editor.remove(z)
        checkOriginal(check(editor, [changedRecord, hiddenRecord], before))
        const bound = editor.get(y)
        ok(bound)
        let renames = 0
        const resultY = editor.update(y, (value) => {
          strictEqual(++renames, 1)
          strictEqual(bound.provider, value)
          deepStrictEqual(other, value)
          value.name = "Updated Y"
        })
        strictEqual(resultY, undefined)
        strictEqual(renames, 1)
        checkOriginal(check(editor, [changedRecord, renamedRecord], before))
      })

      beforeC = [...calls]
      const c = yield* ctx.provider.transform((editor) => {
        calls.push("C")
        const expected = changed ? [changedRecord, renamedRecord] : [visibleRecord, hiddenRecord]
        checkOriginal(check(editor, expected, []))
      }).pipe(Effect.provideService(Scope.Scope, outer))
      observer = c
      const visible = yield* read("AB")
      deepStrictEqual(visible.before, visible.after)
      replayResult = yield* reload()
      deepStrictEqual(replayResult.before, visible.after)
      const inside = yield* read("AB")
      deepStrictEqual(inside.before, replayResult.after)
      deepStrictEqual(inside.after, inside.before)
      snapshot = structuredClone(inside)
      strictEqual(existsSync(scoped), false)
      strictEqual(existsSync(marker), false)
      return [...calls]
    }).pipe(Effect.orDie)

    const restored = (before: string[], inside: string[], outcome: string) => Effect.gen(function* () {
      const after = [...calls]
      strictEqual(readFileSync(scoped, "utf8"), "finalized\n")
      strictEqual(existsSync(marker), false)
      ok(replayResult)
      ok(snapshot)
      return { before, beforeC, inside, snapshot, reload: replayResult, after, outcome, restored: yield* read("A") }
    })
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
        for (const providerID of [x, y, z]) {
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
      failScope: () => Effect.gen(function* () {
        const before = [...calls]
        const failure = new Error("D32 scope failure")
        let inside: string[] = []
        const error = yield* Effect.flip(Effect.scoped(Effect.gen(function* () {
          inside = yield* temporary
          changed = false
          return yield* Effect.fail(failure)
        })))
        strictEqual(error, failure)
        strictEqual(error.message, "D32 scope failure")
        return yield* restored(before, inside, error.message)
      }),
      interruptScope: () => Effect.gen(function* () {
        const before = [...calls]
        const ready = yield* Deferred.make<string[]>()
        const fiber = yield* Effect.forkChild(Effect.scoped(Effect.gen(function* () {
          yield* Deferred.complete(ready, temporary)
          yield* Effect.never
        })))
        const inside = yield* Deferred.await(ready)
        const visible = yield* read("AB")
        deepStrictEqual(visible.before, inside)
        deepStrictEqual(visible.after, inside)
        strictEqual(existsSync(scoped), false)
        strictEqual(existsSync(marker), false)
        strictEqual(fiber.pollUnsafe(), undefined)
        changed = false
        yield* Fiber.interrupt(fiber)
        const exit = yield* Fiber.await(fiber)
        strictEqual(Exit.isFailure(exit) && Cause.hasInterruptsOnly(exit.cause), true)
        return yield* restored(before, inside, "interrupted")
      }).pipe(Effect.orDie),
    })
  }).pipe(Effect.orDie),
})
