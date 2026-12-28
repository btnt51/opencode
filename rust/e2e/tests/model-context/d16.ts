import { deepStrictEqual, ok, strictEqual } from "node:assert"
import { existsSync, readFileSync } from "node:fs"
import { appendFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin/effect"
import { Location } from "@opencode/schema/location"
import { Provider } from "@opencode/schema/provider"
import { Cause, Deferred, Effect, Exit, Fiber, Schema } from "effect"

const id = "fixture.model-context.d16"
const catalog = Location.response(Schema.Array(Provider.Info))
const journal = Schema.Array(Schema.String)
const reading = Schema.Struct({
  list: catalog,
  get: Location.response(Provider.Info),
  before: journal,
  after: journal,
})
const scope = {
  input: Schema.Unknown,
  output: Schema.Struct({
    before: journal,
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
    failScope: scope,
    interruptScope: scope,
    reload: {
      input: Schema.Unknown,
      output: Schema.Struct({ before: journal, after: journal, isUndefined: Schema.Boolean }),
    },
  },
  events: {},
})

export default Plugin.define({
  id,
  effect: (ctx) => Effect.gen(function* () {
    const owner = `${ctx.location.directory}/d16-owner-marker`
    const scoped = `${ctx.location.directory}/d16-scope-marker`
    const marker = (path: string) => Effect.addFinalizer(() => Effect.promise(() => appendFile(path, "finalized\n")))
    yield* marker(owner)
    const initial = yield* ctx.provider.list()
    deepStrictEqual(initial, { location: ctx.location, data: initial.data })
    ok(Array.isArray(initial.data))
    const baseline = structuredClone(initial)
    const calls: string[] = []
    const x = Schema.decodeUnknownSync(Provider.Info)({
      id: "d16-x", name: "A", activation: "enabled", package: "",
    })
    yield* ctx.provider.transform((editor) => {
      calls.push("A")
      editor.add({ info: { ...x }, models: [] })
      deepStrictEqual(editor.get(x.id)?.provider, x)
    })

    const byID = (a: { id: string }, b: { id: string }) => a.id.localeCompare(b.id)
    const read = (name: string) => Effect.gen(function* () {
      const expected = { ...x, name }
      const before = [...calls]
      const list = yield* ctx.provider.list()
      deepStrictEqual(list, { location: ctx.location, data: list.data })
      ok(Array.isArray(list.data))
      deepStrictEqual([...list.data].sort(byID), [...baseline.data, expected].sort(byID))
      deepStrictEqual(calls, before)
      const get = yield* ctx.provider.get({ providerID: x.id })
      deepStrictEqual(get, { location: ctx.location, data: expected })
      deepStrictEqual(calls, before)
      return { list, get, before, after: [...calls] }
    }).pipe(Effect.orDie)

    const temporary = Effect.gen(function* () {
      yield* marker(scoped)
      yield* ctx.provider.transform((editor) => {
        calls.push("B")
        deepStrictEqual(editor.get(x.id)?.provider, x)
        const result = editor.update(x.id, (provider) => {
          deepStrictEqual({ ...provider }, x)
          provider.name += "B"
        })
        strictEqual(result, undefined)
        deepStrictEqual(editor.get(x.id)?.provider, { ...x, name: "AB" })
      })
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
      return { before, inside, after, outcome, restored: yield* read("A") }
    })
    yield* ctx.rpc.register(definition, {
      baseline: () => Effect.succeed(baseline),
      read: () => read("A"),
      failScope: () => Effect.gen(function* () {
        const before = [...calls]
        const failure = new Error("D16 scope failure")
        let inside: string[] = []
        const error = yield* Effect.flip(Effect.scoped(Effect.gen(function* () {
          inside = yield* temporary
          return yield* Effect.fail(failure)
        })))
        strictEqual(error, failure)
        strictEqual(error.message, "D16 scope failure")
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
