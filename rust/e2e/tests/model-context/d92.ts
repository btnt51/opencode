import { deepStrictEqual, ok, strictEqual } from "node:assert"
import { existsSync, readFileSync } from "node:fs"
import { appendFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin/effect"
import { Model } from "@opencode/schema/model"
import { Provider } from "@opencode/schema/provider"
import { Cause, Deferred, Effect, Exit, Fiber, Schema, Scope } from "effect"

const id = "fixture.model-context.d92"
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
    const marker = `${location.directory}/d92-marker`
    const scoped = `${location.directory}/d92-scope-marker`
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
    const headers = { "x-fixture": "d92" }
    const info = Schema.decodeUnknownSync(Provider.Info)({
      id: x, name: "X", activation: "enabled", package: "fixture-d92", headers,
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
      const all = editor.list()
      const fromX = editor.list(x)
      const fromW = editor.list(w)
      deepStrictEqual(all, expected)
      deepStrictEqual(fromX, expected.filter((item) => item.providerID === x))
      deepStrictEqual(fromW, [wz])
      const filtered = [...fromX, ...fromW]
      expected.forEach((model, index) => {
        const found = editor.get(model.providerID, model.id)
        deepStrictEqual(found, model)
        strictEqual(found, all[index])
        strictEqual(found, filtered[index])
      })
      for (const id of [x, w]) strictEqual(editor.get(id, "redirect"), undefined)
      for (const id of [y, "unknown"]) {
        strictEqual(editor.get(id, z.id), undefined)
        deepStrictEqual(editor.list(id), [])
      }
      deepStrictEqual(editor.provider.list(), expectedProviders)
      for (const entry of expectedProviders) {
        const record = editor.provider.get(entry.provider.id)
        ok(record)
        deepStrictEqual(record, entry)
        deepStrictEqual([...record.models], [...entry.models])
      }
      for (const record of inputs) deepStrictEqual(record, source)
      return [...all]
    }
    let providerCalls: number | undefined
    const inherited = { package: "fixture-d92", headers, compatibility: undefined, settings: undefined, body: undefined }
    const read = (items: Model.Info[]) => Effect.gen(function* () {
      const chat = yield* ctx.model.list()
      deepStrictEqual(chat, { location, data: items.map((item) => ({ ...item, ...inherited })) })
      const image = yield* ctx.model.list({ types: ["image"] })
      deepStrictEqual(image, { location, data: [{ ...i, ...inherited }] })
      if (providerCalls !== undefined) strictEqual(inputs.length, providerCalls)
      for (const input of inputs) deepStrictEqual(input, source)
      const head = chat.data[0]
      ok(head)
      return head.name
    })
    function edit(editor: Editor, prior: Model.Info, next: Model.Info, replace = false) {
      const before = catalog(editor, [prior, i, d, wz])
      const existing = editor.get(x, z.id)
      ok(existing)
      let count = 0
      strictEqual(editor.update(x, z.id, (item) => {
        count++
        strictEqual(item, existing)
        strictEqual(item, editor.list()[0])
        strictEqual(item, editor.get(x, z.id))
        item.name = next.name
        if (replace) {
          ok(item.time)
          item.time.released = 25
          item.id = Model.ID.make("redirect")
          item.providerID = w
          item.modelID = Model.ID.make("override")
        }
      }), undefined)
      strictEqual(count, 1)
      strictEqual(editor.get(x, z.id), existing)
      const after = catalog(editor, [next, i, d, wz])
      before.forEach((item, index) => strictEqual(after[index], item))
    }
    const first = { ...z, name: "A" }
    const second = { ...z, name: "B" }
    const prepare = Effect.gen(function* () {
      yield* read([z, wz])
      const changed = { ...z, name: "edited", time: { ...z.time, released: 25 }, modelID: Model.ID.make("override") }
      const t = Model.Info.default(x, Model.ID.make("t"))
      const created = { ...t, name: "created", type: "chat", time: { ...t.time, released: 30 } }
      const repeated = { ...created, name: "repeated" }
      const u = Model.Info.default(x, Model.ID.make("u"))
      const added = { ...u, name: "added", type: "chat", time: { ...u.time, released: 40 } }
      for (const scenario of ["existing", "create", "repeat", y, "unknown"]) {
        const extra = scenario === "create" ? created : scenario === "repeat" ? repeated : undefined
        const head = scenario === "existing" ? changed : z
        const extras = scenario === "repeat" ? [repeated, added] : extra ? [extra] : []
        const expected = [head, i, d, ...extras, wz]
        const chat = [...extras.slice().reverse(), head, wz]
        let applied = false
        const writer = yield* ctx.model.transform((editor) => {
          const initialRefs = catalog(editor, original)
          if (scenario === "existing") {
            edit(editor, z, changed, true)
          } else if (extra) {
            strictEqual(editor.get(x, t.id), undefined)
            let count = 0
            strictEqual(editor.update(x, t.id, (item) => {
              count++
              deepStrictEqual({ model: item }, { model: t })
              item.name = created.name
              item.type = "chat"
              item.time = { ...item.time, released: 30 }
            }), undefined)
            strictEqual(count, 1)
            const withT = catalog(editor, [...models, created, wz])
            strictEqual(withT[4], initialRefs[3])
            if (scenario === "repeat") {
              strictEqual(editor.get(x, u.id), undefined)
              let additions = 0
              strictEqual(editor.update(x, u.id, (item) => {
                additions++
                deepStrictEqual({ model: item }, { model: u })
                item.name = added.name
                item.type = "chat"
                item.time = { ...item.time, released: 40 }
              }), undefined)
              strictEqual(additions, 1)
              const before = catalog(editor, [...models, created, added, wz])
              strictEqual(before[3], withT[3])
              strictEqual(before[5], withT[4])
              strictEqual(editor.update(x, t.id, (item) => {
                count++
                strictEqual(item, before[3])
                deepStrictEqual(item, created)
                item.name = repeated.name
              }), undefined)
              strictEqual(count, 2)
              const after = catalog(editor, expected)
              before.forEach((item, index) => strictEqual(after[index], item))
            }
          } else {
            let count = 0
            strictEqual(editor.update(scenario, z.id, () => { count++ }), undefined)
            strictEqual(count, 0)
            strictEqual(editor.get(scenario, z.id), undefined)
            deepStrictEqual(editor.list(scenario), [])
          }
          const result = catalog(editor, expected)
          strictEqual(result.at(-1), initialRefs[3])
          applied = true
        }).pipe(Effect.provideService(Scope.Scope, outer))
        let observed = false
        const observer = yield* ctx.model.transform((editor) => {
          catalog(editor, expected)
          observed = true
        }).pipe(Effect.provideService(Scope.Scope, outer))
        yield* read(chat)
        ok(applied)
        ok(observed)
        yield* observer.dispose
        yield* writer.dispose
        yield* read([z, wz])
      }
      return yield* ctx.model.transform((editor) => {
        calls.push("A")
        edit(editor, z, first)
      }).pipe(Effect.provideService(Scope.Scope, outer))
    })
    const scope = (interrupt: boolean) => Effect.gen(function* () {
      const a = yield* prepare
      const records: { journal: string, name: string }[] = []
      const check = (expected: string, chosen: Model.Info) => Effect.gen(function* () {
        deepStrictEqual(calls, [...expected])
        yield* read([chosen, wz])
        const actual = yield* read([chosen, wz])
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
          edit(editor, first, second)
        })
        const c = yield* ctx.model.transform((editor) => {
          calls.push("C")
          catalog(editor, [current, i, d, wz])
        }).pipe(Effect.provideService(Scope.Scope, outer))
        yield* read([second, wz])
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
        yield* read([second, wz])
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
        const expectedError = new Error("D92 scope failure")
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
      yield* check("", z)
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
