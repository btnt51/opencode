import { deepStrictEqual, notStrictEqual, ok, strictEqual } from "node:assert"
import { existsSync, readFileSync } from "node:fs"
import { appendFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin/effect"
import { Model } from "@opencode/schema/model"
import { Provider } from "@opencode/schema/provider"
import { Cause, Deferred, Effect, Exit, Fiber, Schema, Scope } from "effect"

const id = "fixture.model-context.d96"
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
    const marker = `${location.directory}/d96-marker`
    const scoped = `${location.directory}/d96-scope-marker`
    yield* Effect.addFinalizer(() => Effect.promise(() => appendFile(marker, "finalized\n")))
    const outer = yield* Effect.scope
    const initial = yield* ctx.model.list()
    const images = yield* ctx.model.list({ types: ["image"] })
    ok(Array.isArray(initial.data))
    ok(Array.isArray(images.data))
    ok(Object.hasOwn(initial, "data"))
    ok(Object.hasOwn(images, "data"))
    deepStrictEqual(initial, { location, data: initial.data })
    deepStrictEqual(images, { location, data: images.data })
    const originalChat = structuredClone(initial.data)
    const originalImages = structuredClone(images.data)
    const calls: string[] = []
    const x = Provider.ID.make("zz-x")
    const headers = { "x-fixture": "d96" }
    const info = Schema.decodeUnknownSync(Provider.Info)({
      id: x, name: "X", activation: "enabled", package: "fixture-d96", headers,
    })
    const z = { ...Model.Info.default(x, Model.ID.make("z")), name: "z", type: "chat", time: { released: 20 } }
    const i = { ...Model.Info.default(x, Model.ID.make("i")), name: "i", type: "image" }
    const d = { ...Model.Info.default(x, Model.ID.make("d")), name: "d", type: "chat", enabled: false }
    const y = Provider.ID.make("mm-y")
    const hidden = Schema.decodeUnknownSync(Provider.Info)({ ...info, id: y, name: "Y" })
    const yz = { ...Model.Info.default(y, z.id), name: "Y-z", type: "chat" }
    const sourceConnection = { type: "env", name: "TEST_UNUSED" } as const
    const w = Provider.ID.make("aa-w")
    const other = Schema.decodeUnknownSync(Provider.Info)({ ...info, id: w, name: "W" })
    const wz = { ...Model.Info.default(w, z.id), name: "W-z", type: "chat", time: { released: 10 } }
    const models = [z, i, d]
    const source = [
      { info, models },
      { info: other, models: [wz] },
      { info: hidden, models: [yz], sourceConnection },
    ]
    const inputs: (typeof source)[] = []
    const providers = yield* ctx.provider.transform((editor) => {
      editor.list().forEach((record) => editor.remove(record.provider.id))
      const record = structuredClone(source)
      inputs.push(record)
      record.forEach((entry) => editor.add(entry))
      ok(editor.get(y)?.models.has(z.id))
    })
    const expectedProviders = source.map((entry) => ({
      provider: entry.info,
      models: new Map<string, Model.Info>(entry.models.map((model) => [model.id, model] as const)),
      sourceConnection: entry.sourceConnection,
    }))
    type Editor = Parameters<Parameters<typeof ctx.model.transform>[0]>[0]
    const original = [...models, wz]
    function catalog(editor: Editor, expected: Model.Info[]) {
      for (const id of [undefined, x, w, y]) {
        const first = id === undefined ? editor.list() : editor.list(id)
        const second = id === undefined ? editor.list() : editor.list(id)
        notStrictEqual(first, second)
        deepStrictEqual(first, id === undefined ? expected : expected.filter((item) => item.providerID === id))
        deepStrictEqual(second, first)
        first.forEach((item, index) => strictEqual(second[index], item))
      }
      for (const model of expected) deepStrictEqual(editor.get(model.providerID, model.id), model)
      deepStrictEqual(editor.provider.list(), expectedProviders)
      for (const entry of expectedProviders) {
        const record = editor.provider.get(entry.provider.id)
        ok(record)
        deepStrictEqual(record, entry)
        deepStrictEqual([...record.models], [...entry.models])
      }
      for (const record of inputs) deepStrictEqual(record, source)
    }
    function snapshot(editor: Editor, before: Model.Info[]) {
      catalog(editor, before)
      const all = editor.list()
      const fromX = editor.list(x)
      const fromW = editor.list(w)
      const saved = [...all]
      const savedX = [...fromX]
      const savedW = [...fromW]
      const byProvider = [...savedX, ...savedW]
      before.forEach((item, index) => {
        strictEqual(byProvider[index], saved[index])
        strictEqual(editor.get(item.providerID, item.id), saved[index])
      })
      return (after: Model.Info[]) => {
        catalog(editor, after)
        deepStrictEqual(all, before)
        deepStrictEqual(fromX, before.filter((item) => item.providerID === x))
        deepStrictEqual(fromW, before.filter((item) => item.providerID === w))
        saved.forEach((item, index) => strictEqual(all[index], item))
        savedX.forEach((item, index) => strictEqual(fromX[index], item))
        savedW.forEach((item, index) => strictEqual(fromW[index], item))
        const fresh = editor.list()
        const filtered = [...editor.list(x), ...editor.list(w)]
        after.forEach((item, index) => {
          const prior = saved.find((entry) => entry.providerID === item.providerID && entry.id === item.id)
          const current = editor.get(item.providerID, item.id)
          ok(current)
          if (prior) strictEqual(current, prior)
          strictEqual(fresh[index], current)
          strictEqual(filtered[index], current)
        })
      }
    }
    function remove(editor: Editor, providerID: string, modelID: string, before: Model.Info[], after: Model.Info[]) {
      const verify = snapshot(editor, before)
      strictEqual(editor.remove(providerID, modelID), undefined)
      strictEqual(editor.get(providerID, modelID), undefined)
      if (providerID !== x) deepStrictEqual(editor.list(providerID), [])
      verify(after)
    }
    let providerCalls: number | undefined
    const inherited = { package: "fixture-d96", headers, compatibility: undefined, settings: undefined, body: undefined }
    const read = (items: Model.Info[]) => Effect.gen(function* () {
      const chat = yield* ctx.model.list()
      const visible = items.filter((item) => item !== i && item !== d)
      deepStrictEqual(chat, { location, data: visible.map((item) => ({ ...item, ...inherited })) })
      const image = yield* ctx.model.list({ types: ["image"] })
      deepStrictEqual(image, { location, data: items.includes(i) ? [{ ...i, ...inherited }] : [] })
      if (providerCalls !== undefined) strictEqual(inputs.length, providerCalls)
      for (const input of inputs) deepStrictEqual(input, source)
      return [...chat.data, ...image.data].map((item) => item.name).join(",")
    })
    const first = [i, d, wz]
    const second = [d, wz]
    const prepare = Effect.gen(function* () {
      yield* read(original)
      const base = Model.Info.default(x, z.id)
      const recreated = { ...base, name: "recreated", type: "chat", time: { ...base.time, released: 30 } }
      for (const [providerID, modelID, removed, recreate] of [
        [x, z.id, first, false],
        [x, d.id, [z, i, wz], false],
        [x, "missing", original, false],
        ["unknown", z.id, original, false],
        [y, z.id, original, false],
        [x, z.id, first, true],
      ] as const) {
        const remaining = [...removed]
        const result = recreate ? [i, d, recreated, wz] : remaining
        let applied = false
        const writer = yield* ctx.model.transform((editor) => {
          remove(editor, providerID, modelID, original, remaining)
          remove(editor, providerID, modelID, remaining, remaining)
          if (recreate) {
            const verify = snapshot(editor, remaining)
            let count = 0
            strictEqual(editor.update(x, z.id, (item) => {
              count++
              deepStrictEqual({ model: item }, { model: base })
              item.name = recreated.name
              item.type = "chat"
              item.time = { ...item.time, released: 30 }
            }), undefined)
            strictEqual(count, 1)
            verify(result)
          }
          applied = true
        }).pipe(Effect.provideService(Scope.Scope, outer))
        let observed = false
        const observer = yield* ctx.model.transform((editor) => {
          catalog(editor, result)
          if (!recreate) strictEqual(editor.get(providerID, modelID), undefined)
          observed = true
        }).pipe(Effect.provideService(Scope.Scope, outer))
        yield* read(result)
        ok(applied)
        ok(observed)
        yield* observer.dispose
        yield* writer.dispose
        yield* read(original)
      }
      const clear = yield* ctx.model.transform((editor) => {
        remove(editor, x, z.id, original, first)
        remove(editor, x, i.id, first, second)
        remove(editor, x, d.id, second, [wz])
        remove(editor, w, wz.id, [wz], [])
        remove(editor, w, wz.id, [], [])
      }).pipe(Effect.provideService(Scope.Scope, outer))
      let emptyObserved = false
      const observer = yield* ctx.model.transform((editor) => {
        catalog(editor, [])
        emptyObserved = true
      }).pipe(Effect.provideService(Scope.Scope, outer))
      yield* read([])
      ok(emptyObserved)
      yield* observer.dispose
      yield* clear.dispose
      yield* read(original)
      return yield* ctx.model.transform((editor) => {
        calls.push("A")
        remove(editor, x, z.id, original, first)
      }).pipe(Effect.provideService(Scope.Scope, outer))
    })
    const scope = (interrupt: boolean) => Effect.gen(function* () {
      const a = yield* prepare
      const records: { journal: string, name: string }[] = []
      const check = (expected: string, chosen: Model.Info[]) => Effect.gen(function* () {
        deepStrictEqual(calls, [...expected])
        yield* read(chosen)
        const actual = yield* read(chosen)
        deepStrictEqual(calls, [...expected])
        records.push({ journal: calls.join(""), name: actual })
        calls.length = 0
      })
      const reload = (expected: string, chosen: Model.Info[]) => Effect.gen(function* () {
        strictEqual(yield* ctx.model.reload(), undefined)
        yield* check(expected, chosen)
      })
      let current: Model.Info[] = second
      let observer: typeof a | undefined
      const temporary = Effect.gen(function* () {
        yield* Effect.addFinalizer(() => Effect.promise(() => appendFile(scoped, "finalized\n")))
        yield* ctx.model.transform((editor) => {
          calls.push("B")
          strictEqual(editor.get(x, z.id), undefined)
          remove(editor, x, i.id, first, second)
        })
        const c = yield* ctx.model.transform((editor) => {
          calls.push("C")
          catalog(editor, current)
          strictEqual(editor.get(x, z.id), undefined)
          deepStrictEqual(editor.get(x, i.id), current === second ? undefined : i)
        }).pipe(Effect.provideService(Scope.Scope, outer))
        yield* read(second)
        providerCalls = inputs.length
        calls.length = 0
        yield* check("", second)
        yield* reload("ABC", second)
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
        yield* read(second)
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
        const expectedError = new Error("D96 scope failure")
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
      yield* check("AC", first)
      yield* reload("AC", first)
      yield* observer.dispose
      yield* check("A", first)
      yield* a.dispose
      yield* check("", original)
      yield* providers.dispose
      const restored = yield* ctx.model.list()
      const restoredImages = yield* ctx.model.list({ types: ["image"] })
      for (const result of [restored, restoredImages]) {
        ok(Object.hasOwn(result, "data"))
        ok(Array.isArray(result.data))
      }
      deepStrictEqual(restored, { location, data: originalChat })
      deepStrictEqual(restoredImages, { location, data: originalImages })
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
