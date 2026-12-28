import { deepStrictEqual, notStrictEqual, ok, strictEqual } from "node:assert"
import { existsSync, readFileSync } from "node:fs"
import { appendFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin/effect"
import { Location } from "@opencode/schema/location"
import { Model } from "@opencode/schema/model"
import { Provider } from "@opencode/schema/provider"
import { Cause, Deferred, Effect, Exit, Fiber, Schema, Scope } from "effect"

const id = "fixture.model-context.d20"
const info = Schema.decodeUnknownSync(Provider.Info)
const catalog = Location.response(Schema.Array(Provider.Info))
const journal = Schema.Array(Schema.String)
const reading = Schema.Struct({
  before: journal,
  list: catalog,
  bound: Location.response(Provider.Info),
  unbound: Location.response(Provider.Info),
  after: journal,
})
const scope = {
  input: Schema.Unknown,
  output: Schema.Struct({
    before: journal,
    beforeC: journal,
    inside: journal,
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
    cleanup: {
      input: Schema.Unknown,
      output: Schema.Struct({ before: journal, afterC: journal, afterA: journal, list: catalog }),
    },
    failScope: scope,
    interruptScope: scope,
    reload: {
      input: Schema.Unknown,
      output: Schema.Struct({ before: journal, after: journal, isUndefined: Schema.Boolean }),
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
    const owner = `${ctx.location.directory}/d20-owner-marker`
    const scoped = `${ctx.location.directory}/d20-scope-marker`
    const marker = (path: string) => Effect.addFinalizer(() => Effect.promise(() => appendFile(path, "finalized\n")))
    yield* marker(owner)
    const initial = yield* ctx.provider.list()
    deepStrictEqual(initial, { location: ctx.location, data: initial.data })
    ok(Array.isArray(initial.data))
    const baseline = structuredClone(initial)
    const calls: string[] = []
    const x = Provider.ID.make("d20-zz-x")
    const y = Provider.ID.make("d20-aa-y")
    const env = { type: "env", name: "TEST_UNUSED" } as const
    const credential = { type: "credential", id: "cred_test", label: "test", method: "key" } as const
    const originalInfo = info({
      id: x, name: "X", body: { legacy: true }, activation: "enabled", package: "", headers: { "x-fixture": "before" },
    })
    const other = info({ id: y, name: "Y", activation: "enabled", package: "" })
    const replacement = info({
      id: x, name: "X replaced", activation: "enabled", package: "", headers: { "x-fixture": "before" },
    })
    const model = (key: string, name: string) => ({ ...Model.Info.default(y, Model.ID.make(key)), name })
    const original = model("old", "original")
    const duplicate = model("zz", "first")
    const middle = model("aa", "middle")
    const last = model("zz", "last")
    const originalModels = [[original.id, { ...original, providerID: x }]]
    const replacementModels = [
      [last.id, { ...last, providerID: x }],
      [middle.id, { ...middle, providerID: x }],
    ]
    const a = yield* ctx.provider.transform((editor) => {
      calls.push("A")
      const before = checkLists(editor.list(), editor.list(), (id) => editor.get(id))
      const headers = { "x-fixture": "before" }
      const input = { ...structuredClone(originalInfo), headers }
      const models = [structuredClone(original)]
      strictEqual(editor.add({ info: input, models, sourceConnection: { ...env } }), undefined)
      headers["x-fixture"] = "after"
      deepStrictEqual(models, [original])
      const early = checkLists(editor.list(), editor.list(), (id) => editor.get(id))
      const added = editor.get(x)
      ok(added)
      notStrictEqual(added.provider, input)
      deepStrictEqual(added.provider, originalInfo)
      deepStrictEqual(added.sourceConnection, env)
      deepStrictEqual([...added.models], [[original.id, { ...original, providerID: x }]])
      deepStrictEqual(early, [...before, added])
      strictEqual(editor.add({ info: { ...other }, models: [] }), undefined)
      const entries = checkLists(editor.list(), editor.list(), (id) => editor.get(id))
      const second = editor.get(y)
      ok(second)
      deepStrictEqual(second.provider, other)
      strictEqual(second.sourceConnection, undefined)
      strictEqual(second.models.size, 0)
      deepStrictEqual(entries, [...before, added, second])
      deepStrictEqual(early, [...before, added])
      strictEqual(entries.at(-2), added)
    })

    const outer = yield* Effect.scope
    let observer: typeof a | undefined
    const byID = (a: { id: string }, b: { id: string }) => a.id.localeCompare(b.id)
    const read = (name: "A" | "AB") => Effect.gen(function* () {
      const before = [...calls]
      const list = yield* ctx.provider.list()
      deepStrictEqual(list, { location: ctx.location, data: list.data })
      ok(Array.isArray(list.data))
      deepStrictEqual([...list.data].sort(byID), [...baseline.data, other].sort(byID))
      deepStrictEqual(calls, before)
      const bound = yield* ctx.provider.get({ providerID: x })
      deepStrictEqual(bound, { location: ctx.location, data: name === "AB" ? replacement : originalInfo })
      const unbound = yield* ctx.provider.get({ providerID: y })
      deepStrictEqual(unbound, { location: ctx.location, data: other })
      deepStrictEqual(calls, before)
      return { before, list, bound, unbound, after: [...calls] }
    }).pipe(Effect.orDie)

    let beforeC: string[] = []
    let replaced = true
    const temporary = Effect.gen(function* () {
      yield* marker(scoped)
      yield* ctx.provider.transform((editor) => {
        calls.push("B")
        const before = checkLists(editor.list(), editor.list(), (id) => editor.get(id))
        const old = editor.get(x)
        const second = editor.get(y)
        ok(old && second)
        strictEqual(before.at(-2), old)
        strictEqual(before.at(-1), second)
        const snapshot = [...before]
        const records = (entries: typeof before) => entries.map((entry) => ({
          provider: entry.provider,
          models: Array.from(entry.models.entries()),
          sourceConnection: entry.sourceConnection,
        }))
        const early = structuredClone(records(before))
        const headers = { "x-fixture": "before" }
        const input = { ...replacement, headers }
        const models = structuredClone([duplicate, middle, last])
        const originals = [duplicate, middle, last]
        strictEqual(editor.add({ info: input, models, sourceConnection: { ...credential } }), undefined)
        headers["x-fixture"] = "after"
        deepStrictEqual(models, originals)
        const entries = checkLists(editor.list(), editor.list(), (id) => editor.get(id))
        const current = editor.get(x)
        ok(current)
        notStrictEqual(current, old)
        notStrictEqual(current.provider, input)
        deepStrictEqual(current.provider, replacement)
        deepStrictEqual(current.sourceConnection, credential)
        strictEqual("body" in current.provider, false)
        deepStrictEqual([...current.models], replacementModels)
        strictEqual(current.models.get(duplicate.id)?.name, "last")
        deepStrictEqual(entries, [...snapshot.slice(0, -2), current, second])
        strictEqual(entries.at(-1), second)
        deepStrictEqual(before, snapshot)
        deepStrictEqual(records(before), early)
        deepStrictEqual(records(snapshot), early)
        before.forEach((entry, index) => strictEqual(entry, snapshot[index]))
        strictEqual(before.at(-2), old)
        deepStrictEqual(old.provider, originalInfo)
        deepStrictEqual(old.sourceConnection, env)
        deepStrictEqual([...old.models], [[original.id, { ...original, providerID: x }]])
      })

      beforeC = [...calls]
      const c = yield* ctx.provider.transform((editor) => {
        calls.push("C")
        const entries = checkLists(editor.list(), editor.list(), (id) => editor.get(id))
        const current = editor.get(x)
        const second = editor.get(y)
        ok(current && second)
        strictEqual(entries.at(-2), current)
        strictEqual(entries.at(-1), second)
        deepStrictEqual(current.provider, replaced ? replacement : originalInfo)
        strictEqual("body" in current.provider, !replaced)
        deepStrictEqual([...current.models], replaced ? replacementModels : originalModels)
        deepStrictEqual(current.sourceConnection, replaced ? credential : env)
        deepStrictEqual(second.provider, other)
        strictEqual(second.models.size, 0)
        strictEqual(second.sourceConnection, undefined)
      }).pipe(Effect.provideService(Scope.Scope, outer))
      observer = c
      yield* read("AB")
      yield* read("AB")
      strictEqual(existsSync(scoped), false)
      strictEqual(existsSync(owner), false)
      return [...calls]
    }).pipe(Effect.orDie)

    const restored = (before: string[], inside: string[], outcome: string) => Effect.gen(function* () {
      const after = [...calls]
      strictEqual(readFileSync(scoped, "utf8"), "finalized\n")
      strictEqual(existsSync(owner), false)
      return { before, beforeC, inside, after, outcome, restored: yield* read("A") }
    })
    yield* ctx.rpc.register(definition, {
      baseline: () => Effect.succeed(baseline),
      read: () => read("A"),
      cleanup: () => Effect.gen(function* () {
        const before = [...calls]
        ok(observer)
        yield* observer.dispose
        const afterC = [...calls]
        yield* read("A")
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
      failScope: () => Effect.gen(function* () {
        const before = [...calls]
        const failure = new Error("D20 scope failure")
        let inside: string[] = []
        const error = yield* Effect.flip(Effect.scoped(Effect.gen(function* () {
          inside = yield* temporary
          replaced = false
          return yield* Effect.fail(failure)
        })))
        strictEqual(error, failure)
        strictEqual(error.message, "D20 scope failure")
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
        strictEqual(existsSync(scoped), false)
        strictEqual(existsSync(owner), false)
        strictEqual(fiber.pollUnsafe(), undefined)
        replaced = false
        yield* Fiber.interrupt(fiber)
        const exit = yield* Fiber.await(fiber)
        strictEqual(Exit.isFailure(exit) && Cause.hasInterruptsOnly(exit.cause), true)
        return yield* restored(before, inside, "interrupted")
      }).pipe(Effect.orDie),
      reload: () => Effect.gen(function* () {
        const before = [...calls]
        const result = yield* ctx.provider.reload()
        return { before, after: [...calls], isUndefined: result === undefined }
      }).pipe(Effect.orDie),
    })
  }).pipe(Effect.orDie),
})
