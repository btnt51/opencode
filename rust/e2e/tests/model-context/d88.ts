import { deepStrictEqual, ok, strictEqual } from "node:assert"
import { existsSync, readFileSync } from "node:fs"
import { appendFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin/effect"
import { Model } from "@opencode/schema/model"
import { Provider } from "@opencode/schema/provider"
import { Cause, Deferred, Effect, Exit, Fiber, Schema, Scope } from "effect"

const id = "fixture.model-context.d88"
const journal = Schema.Array(Schema.Struct({ journal: Schema.String, name: Schema.String }))
const definition = Rpc.define({
  id,
  methods: {
    failScope: { input: Schema.Unknown, output: journal },
    interruptScope: { input: Schema.Unknown, output: journal },
  },
  events: {},
})

export default Plugin.define({
  id,
  effect: (ctx) => Effect.gen(function* () {
    const location = ctx.location
    const marker = `${location.directory}/d88-marker`
    const scoped = `${location.directory}/d88-scope-marker`
    yield* Effect.addFinalizer(() => Effect.promise(() => appendFile(marker, "finalized\n")))
    const outer = yield* Effect.scope
    const initial = yield* ctx.model.list()
    const images = yield* ctx.model.list({ types: ["image"] })
    ok(Object.hasOwn(initial, "data"))
    ok(Object.hasOwn(images, "data"))
    deepStrictEqual(initial, { location, data: initial.data })
    deepStrictEqual(images, { location, data: images.data })
    const original = structuredClone(initial.data)
    const originalImages = structuredClone(images.data)
    const calls: string[] = []
    const initialDefault = yield* ctx.model.default()
    ok(Object.hasOwn(initialDefault, "data"))
    deepStrictEqual(initialDefault, { location, data: initialDefault.data })
    const originalDefault = structuredClone(initialDefault.data)
    const x = Provider.ID.make("fixture-d88")
    const headers = { "x-fixture": "d88" }
    const info = Schema.decodeUnknownSync(Provider.Info)({
      id: x, name: "X", activation: "enabled", package: "fixture-d88", headers,
    })
    const z = { ...Model.Info.default(x, Model.ID.make("z")), name: "z", type: "chat", time: { released: 20 } }
    const i = { ...Model.Info.default(x, Model.ID.make("i")), name: "i", type: "image" }
    const d = { ...Model.Info.default(x, Model.ID.make("d")), name: "d", type: "chat", enabled: false }
    const y = Provider.ID.make("fixture-d88-unavailable")
    const hidden = Schema.decodeUnknownSync(Provider.Info)({
      id: y, name: "Y", activation: "auto", package: "", integrationID: "fixture-d88-unavailable",
    })
    const w = Provider.ID.make("fixture-d88-w")
    const other = Schema.decodeUnknownSync(Provider.Info)({ ...info, id: w, name: "W" })
    const wz = { ...Model.Info.default(w, z.id), name: "W-z", type: "chat", time: { released: 10 } }
    const f = { ...Model.Info.default(x, Model.ID.make("f")), name: "f", type: "chat", time: { released: 30 } }
    const models = [z, i, d, f]
    const source = [
      { info, models },
      { info: other, models: [wz] },
      { info: hidden, models: [Model.Info.default(y, z.id)] },
    ]
    const inputs: (typeof source)[] = []
    let empty = true
    const providers = yield* ctx.provider.transform((editor) => {
      editor.list().forEach((record) => editor.remove(record.provider.id))
      if (empty) return
      const record = structuredClone(source)
      inputs.push(record)
      record.forEach((entry) => editor.add(entry))
      ok(editor.get(y)?.models.has(z.id))
    })
    const first = { providerID: x, modelID: z.id }
    const second = { providerID: w, modelID: wz.id }
    function setTwice(editor: Parameters<Parameters<typeof ctx.model.transform>[0]>[0], pair: typeof first) {
      deepStrictEqual(editor.list(), [...models, wz])
      for (let attempt = 0; attempt < 2; attempt++) {
        strictEqual(editor.default.set(pair.providerID, pair.modelID), undefined)
        deepStrictEqual(editor.default.get(), pair)
        deepStrictEqual(editor.list(), [...models, wz])
      }
    }
    const expected = (item: Model.Info) => ({
      ...item, package: "fixture-d88", headers, compatibility: undefined, settings: undefined, body: undefined,
    })
    let providerCalls: number | undefined
    const read = (chosen?: Model.Info) => Effect.gen(function* () {
      const chat = yield* ctx.model.list()
      deepStrictEqual(chat, { location, data: empty ? [] : [f, z, wz].map(expected) })
      const image = yield* ctx.model.list({ types: ["image"] })
      deepStrictEqual(image, { location, data: empty ? [] : [expected(i)] })
      const result = yield* ctx.model.default()
      ok(Object.hasOwn(result, "data"))
      deepStrictEqual(result, { location, data: chosen ? expected(chosen) : undefined })
      if (providerCalls !== undefined) strictEqual(inputs.length, providerCalls)
      for (const input of inputs) deepStrictEqual(input, source)
      return result.data?.name ?? ""
    })
    const prepare = Effect.gen(function* () {
      yield* read()
      empty = false
      yield* ctx.provider.reload()
      yield* read(f)
      const replacement = yield* ctx.model.transform((editor) => {
        strictEqual(editor.default.get(), undefined)
        setTwice(editor, { providerID: x, modelID: f.id })
        setTwice(editor, first)
      }).pipe(Effect.provideService(Scope.Scope, outer))
      yield* read(z)
      yield* replacement.dispose
      yield* read(f)
      for (const [providerID, modelID] of [
        [x, Model.ID.make("missing")], [x, d.id], [x, i.id], [y, z.id],
      ] as const) {
        let applied = false
        const invalid = yield* ctx.model.transform((editor) => {
          strictEqual(editor.default.get(), undefined)
          strictEqual(editor.default.get(), undefined)
          setTwice(editor, { providerID, modelID })
          applied = true
        }).pipe(Effect.provideService(Scope.Scope, outer))
        let observed = false
        const observer = yield* ctx.model.transform((editor) => {
          deepStrictEqual(editor.list(), [...models, wz])
          deepStrictEqual(editor.default.get(), { providerID, modelID })
          observed = true
        }).pipe(Effect.provideService(Scope.Scope, outer))
        yield* read(f)
        ok(applied)
        ok(observed)
        yield* observer.dispose
        yield* invalid.dispose
        yield* read(f)
      }
      return yield* ctx.model.transform((editor) => {
        calls.push("A")
        strictEqual(editor.default.get(), undefined)
        strictEqual(editor.default.get(), undefined)
        setTwice(editor, first)
      }).pipe(Effect.provideService(Scope.Scope, outer))
    })
    const scope = (interrupt: boolean) => Effect.gen(function* () {
      const a = yield* prepare
      const records: { journal: string, name: string }[] = []
      const check = (expected: string, chosen: Model.Info) => Effect.gen(function* () {
        deepStrictEqual(calls, [...expected])
        yield* read(chosen)
        const actual = yield* read(chosen)
        deepStrictEqual(calls, [...expected])
        records.push({ journal: calls.join(""), name: actual })
        calls.length = 0
      })
      const reload = (expected: string, chosen: Model.Info) => Effect.gen(function* () {
        strictEqual(yield* ctx.model.reload(), undefined)
        yield* check(expected, chosen)
      })
      let current = second
      let observer: typeof a | undefined
      const temporary = Effect.gen(function* () {
        yield* Effect.addFinalizer(() => Effect.promise(() => appendFile(scoped, "finalized\n")))
        yield* ctx.model.transform((editor) => {
          calls.push("B")
          const prior = editor.default.get()
          deepStrictEqual(prior, first)
          setTwice(editor, second)
          deepStrictEqual(prior, first)
        })
        const c = yield* ctx.model.transform((editor) => {
          calls.push("C")
          deepStrictEqual(editor.default.get(), current)
        }).pipe(Effect.provideService(Scope.Scope, outer))
        yield* read(wz)
        providerCalls = inputs.length
        calls.length = 0
        yield* check("", wz)
        yield* reload("ABC", wz)
        strictEqual(existsSync(marker), false)
        strictEqual(existsSync(scoped), false)
        observer = c
      }).pipe(Effect.orDie)
      if (interrupt) {
        const ready = yield* Deferred.make<void>()
        const fiber = yield* Effect.forkChild(Effect.scoped(Effect.gen(function* () {
          yield* Deferred.complete(ready, temporary)
          yield* Effect.never
        })))
        yield* Deferred.await(ready)
        yield* read(wz)
        deepStrictEqual(calls, [])
        strictEqual(existsSync(marker), false)
        strictEqual(existsSync(scoped), false)
        strictEqual(fiber.pollUnsafe(), undefined)
        current = first
        yield* Fiber.interrupt(fiber)
        const exit = yield* Fiber.await(fiber)
        ok(Exit.isFailure(exit))
        ok(Cause.hasInterruptsOnly(exit.cause))
      } else {
        const expectedError = new Error("D88 scope failure")
        const exit = yield* Effect.exit(Effect.scoped(Effect.gen(function* () {
          yield* temporary
          current = first
          return yield* Effect.fail(expectedError)
        })))
        ok(Exit.isFailure(exit))
        strictEqual(exit.cause.reasons.length, 1)
        const reason = exit.cause.reasons[0]
        ok(reason && Cause.isFailReason(reason))
        strictEqual(reason.error, expectedError)
      }
      ok(observer)
      strictEqual(readFileSync(scoped, "utf8"), "finalized\n")
      strictEqual(existsSync(marker), false)
      yield* check("AC", z)
      yield* reload("AC", z)
      yield* observer.dispose
      yield* check("A", z)
      yield* a.dispose
      yield* check("", f)
      yield* providers.dispose
      deepStrictEqual(yield* ctx.model.list(), { location, data: original })
      deepStrictEqual(yield* ctx.model.list({ types: ["image"] }), { location, data: originalImages })
      const restoredDefault = yield* ctx.model.default()
      ok(Object.hasOwn(restoredDefault, "data"))
      deepStrictEqual(restoredDefault, { location, data: originalDefault })
      strictEqual(inputs.length, providerCalls)
      for (const input of inputs) deepStrictEqual(input, source)
      deepStrictEqual(calls, [])
      return records
    }).pipe(Effect.orDie)
    yield* ctx.rpc.register(definition, {
      failScope: () => scope(false),
      interruptScope: () => scope(true),
    })
  }).pipe(Effect.orDie),
})
