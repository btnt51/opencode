import { deepStrictEqual, ok, strictEqual } from "node:assert"
import { existsSync, readFileSync } from "node:fs"
import { appendFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin/effect"
import { Location } from "@opencode/schema/location"
import { Model } from "@opencode/schema/model"
import { Provider } from "@opencode/schema/provider"
import { Cause, Deferred, Effect, Exit, Fiber, Schema, Scope } from "effect"

const id = "fixture.model-context.d44"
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
    const marker = `${ctx.location.directory}/d44-marker`
    const scoped = `${ctx.location.directory}/d44-scope-marker`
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
    const empty = info({ id: z, name: z, activation: "auto", package: "" })
    const other = info({ id: y, name: "Y", activation: "enabled", package: "" })
    const model = (provider: typeof x, name: string) => ({ ...Model.Info.default(provider, Model.ID.make(name)), name })
    const models = [model(x, "z"), model(x, "a")]
    const hidden = [model(y, "hidden")]
    const record = (provider: Provider.Info, items: Model.Info[], sourceConnection?: typeof env) => ({
      provider, models: items.map((item) => [item.id, item]), sourceConnection,
    })
    const visibleRecord = record(first, models)
    const hiddenRecord = record(other, hidden, env)
    const target = model(x, "z")
    const updated = {
      ...target, name: "Updated z", limit: { ...target.limit, output: 4321 },
      package: "@opencode/ai/providers/anthropic", variants: [], settings: undefined, headers: undefined, body: undefined,
    }
    const sibling = model(x, "a")
    const changedRecord = record(first, [{ ...updated, name: "Updated again" }, sibling])
    const addedID = Model.ID.make("new")
    const addedModel = (provider: typeof x) => ({ ...Model.Info.default(provider, addedID), name: "Added" })
    const extendedRecord = record(other, [...hidden, addedModel(y)], env)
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
    const inputSnapshot = { models, hidden }
    let inputs = structuredClone(inputSnapshot)
    function checkInputs() {
      deepStrictEqual(inputs, inputSnapshot)
    }
    const a = yield* ctx.provider.transform((editor) => {
      calls.push("A")
      const before = [...editor.list()]
      original ??= structuredClone(records(before))
      check(editor, [], before)
      inputs = structuredClone(inputSnapshot)
      editor.add({ info: structuredClone(first), models: inputs.models })
      const added = check(editor, [visibleRecord], before)
      editor.add({ info: structuredClone(other), models: inputs.hidden, sourceConnection: { ...env } })
      checkOriginal(check(editor, [visibleRecord, hiddenRecord], added))
      checkInputs()
    })
    const outer = yield* Effect.scope
    let observer: typeof a | undefined
    const byID = (a: { id: string }, b: { id: string }) => a.id.localeCompare(b.id)
    const read = () => Effect.gen(function* () {
      const before = [...calls]
      const list = yield* ctx.provider.list()
      deepStrictEqual(list, { location: ctx.location, data: list.data })
      ok(Array.isArray(list.data))
      deepStrictEqual([...list.data].sort(byID), [...baseline.data, first].sort(byID))
      const current = yield* ctx.provider.get({ providerID: x })
      deepStrictEqual(current, { location: ctx.location, data: first })
      const bound = yield* ctx.provider.get({ providerID: y })
      deepStrictEqual(bound, { location: ctx.location, data: other })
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
    yield* read()
    let beforeC: string[] = []
    let changed = true
    let snapshot: typeof reading.Type | undefined
    let replayResult: { before: string[], after: string[], isUndefined: boolean } | undefined
    const temporary = Effect.gen(function* () {
      yield* Effect.addFinalizer(() => Effect.promise(() => appendFile(scoped, "finalized\n")))
      yield* ctx.provider.transform((editor) => {
        calls.push("B")
        const before = check(editor, [visibleRecord, hiddenRecord], [])
        const current = structuredClone(editor.get(x)?.models.get(target.id))
        deepStrictEqual(current, target)
        let updates = 0
        strictEqual(editor.models.update(x, target.id, (value) => {
          strictEqual(++updates, 1)
          deepStrictEqual(current, value)
          value.name = "Updated z"
          value.limit.output = 4321
          value.id = sibling.id
          value.providerID = y
          value.package = "@ai-sdk/anthropic"
        }), undefined)
        strictEqual(updates, 1)
        check(editor, [record(first, [updated, sibling]), hiddenRecord], before)
        checkInputs()
        const previous = structuredClone(editor.get(x)?.models.get(target.id))
        deepStrictEqual(previous, updated)
        let repeats = 0
        strictEqual(editor.models.update(x, target.id, (value) => {
          strictEqual(++repeats, 1)
          deepStrictEqual(previous, value)
          value.name = "Updated again"
        }), undefined)
        strictEqual(repeats, 1)
        check(editor, [changedRecord, hiddenRecord], before)
        checkInputs()
        for (const provider of [y, z]) {
          let inserts = 0
          strictEqual(editor.models.update(provider, addedID, (value) => {
            strictEqual(++inserts, 1)
            deepStrictEqual(Model.Info.default(provider, addedID), value)
            value.name = "Added"
          }), undefined)
          strictEqual(inserts, 1)
          const extra = provider === z ? [record(empty, [addedModel(z)])] : []
          check(editor, [changedRecord, extendedRecord, ...extra], before)
          checkInputs()
        }
        editor.remove(z)
        checkOriginal(check(editor, [changedRecord, extendedRecord], before))
        checkInputs()
      })

      beforeC = [...calls]
      const c = yield* ctx.provider.transform((editor) => {
        calls.push("C")
        const expected = changed ? [changedRecord, extendedRecord] : [visibleRecord, hiddenRecord]
        checkOriginal(check(editor, expected, []))
        checkInputs()
      }).pipe(Effect.provideService(Scope.Scope, outer))
      observer = c
      const visible = yield* read()
      deepStrictEqual(visible.before, visible.after)
      replayResult = yield* reload()
      deepStrictEqual(replayResult.before, visible.after)
      const inside = yield* read()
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
      return { before, beforeC, inside, snapshot, reload: replayResult, after, outcome, restored: yield* read() }
    })
    yield* ctx.rpc.register(definition, {
      baseline: () => Effect.succeed(baseline),
      read,
      reload,
      cleanup: () => Effect.gen(function* () {
        const before = [...calls]
        ok(observer)
        yield* observer.dispose
        const afterC = [...calls]
        yield* read()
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
        const failure = new Error("D44 scope failure")
        let inside: string[] = []
        const exit = yield* Effect.exit(Effect.scoped(Effect.gen(function* () {
          inside = yield* temporary
          changed = false
          return yield* Effect.fail(failure)
        })))
        ok(Exit.isFailure(exit))
        strictEqual(exit.cause.reasons.length, 1)
        const reason = exit.cause.reasons[0]
        ok(reason && Cause.isFailReason(reason))
        const error = reason.error
        strictEqual(error, failure)
        strictEqual(error.message, "D44 scope failure")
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
        const visible = yield* read()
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
