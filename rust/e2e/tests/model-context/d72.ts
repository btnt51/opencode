import { deepStrictEqual, notStrictEqual, ok, strictEqual } from "node:assert"
import { existsSync, readFileSync } from "node:fs"
import { appendFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin/effect"
import { Model } from "@opencode/schema/model"
import { Provider } from "@opencode/schema/provider"
import { Cause, Deferred, Effect, Exit, Fiber, Schema, Scope } from "effect"

const id = "fixture.model-context.d72"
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
    const marker = `${location.directory}/d72-marker`
    const scoped = `${location.directory}/d72-scope-marker`
    yield* Effect.addFinalizer(() => Effect.promise(() => appendFile(marker, "finalized\n")))
    const outer = yield* Effect.scope
    const initial = yield* ctx.model.list()
    const images = yield* ctx.model.list({ types: ["image"] })
    deepStrictEqual(initial, { location, data: initial.data })
    deepStrictEqual(images, { location, data: images.data })
    const original = structuredClone(initial.data)
    const originalImages = structuredClone(images.data)
    const calls: string[] = []
    const x = Provider.ID.make("zz-x")
    const w = Provider.ID.make("aa-w")
    const headers = { "x-fixture": "d72" }
    const info = Schema.decodeUnknownSync(Provider.Info)({
      id: x, name: "X", activation: "enabled", package: "fixture-d72", headers,
    })
    const z = { ...Model.Info.default(x, Model.ID.make("z")), name: "z", type: "chat", time: { released: 20 } }
    const i = { ...Model.Info.default(x, Model.ID.make("i")), name: "i", type: "image" }
    const d = { ...Model.Info.default(x, Model.ID.make("d")), name: "d", type: "chat", enabled: false }
    const y = Provider.ID.make("fixture-d72-unavailable")
    const hidden = Schema.decodeUnknownSync(Provider.Info)({
      id: y, name: "Y", activation: "auto", package: "", integrationID: "fixture-d72-unavailable",
    })
    const other = Schema.decodeUnknownSync(Provider.Info)({ ...info, id: w, name: "W" })
    const apple = { ...Model.Info.default(w, Model.ID.make("a")), name: "a", type: "chat", time: { released: 10 } }
    const source = [
      { info, models: [z, i, d] },
      { info: other, models: [apple] },
      { info: hidden, models: [Model.Info.default(y, z.id)] },
    ]
    const inputs: (typeof source)[] = []
    const providers = yield* ctx.provider.transform((editor) => {
      calls.push("provider")
      editor.list().forEach((record) => editor.remove(record.provider.id))
      const record = structuredClone(source)
      inputs.push(record)
      record.forEach((entry) => editor.add(entry))
      ok(editor.get(y)?.models.has(z.id))
    })
    const a = yield* ctx.model.transform((editor) => {
      calls.push("A")
      const all = editor.list()
      const again = editor.list()
      notStrictEqual(all, again)
      deepStrictEqual(all, [z, i, d, apple])
      deepStrictEqual(again, all)
      const filtered = [...editor.list(x), ...editor.list(w)]
      for (const [providerID, expected] of [[x, [z, i, d]], [w, [apple]], [y, []], ["unknown", []]] as const) {
        const first = editor.list(providerID)
        const second = editor.list(providerID)
        notStrictEqual(first, second)
        deepStrictEqual(first, expected)
        deepStrictEqual(second, expected)
        first.forEach((item, index) => strictEqual(second[index], item))
      }
      all.forEach((item, index) => {
        strictEqual(again[index], item)
        strictEqual(filtered[index], item)
        strictEqual(editor.get(index === 3 ? w : x, item.id), item)
      })
      const item = all[0]
      ok(item)
      item.name = "A"
      deepStrictEqual(editor.list(), [{ ...z, name: "A" }, i, d, apple])
    })
    const inherited = { package: "fixture-d72", headers, compatibility: undefined, settings: undefined, body: undefined }
    const read = (name: string) => Effect.gen(function* () {
      const chat = yield* ctx.model.list()
      deepStrictEqual(chat, { location, data: [{ ...z, name, ...inherited }, { ...apple, ...inherited }] })
      const image = yield* ctx.model.list({ types: ["image"] })
      deepStrictEqual(image, { location, data: name === "B" ? [] : [{ ...i, ...inherited }] })
      for (const input of inputs) deepStrictEqual(input, source)
      const current = chat.data[0]
      ok(current)
      return current.name
    })
    const scope = (interrupt: boolean) => Effect.gen(function* () {
      const records: { journal: string, name: string }[] = []
      const check = (expected: string, name: string) => Effect.gen(function* () {
        deepStrictEqual(calls, [...expected])
        yield* read(name)
        const actual = yield* read(name)
        deepStrictEqual(calls, [...expected])
        records.push({ journal: calls.join(""), name: actual })
        calls.length = 0
      })
      const reload = (expected: string, name: string) => Effect.gen(function* () {
        strictEqual(yield* ctx.model.reload(), undefined)
        yield* check(expected, name)
      })
      let current = "B"
      let observer: typeof a | undefined
      const temporary = Effect.gen(function* () {
        yield* Effect.addFinalizer(() => Effect.promise(() => appendFile(scoped, "finalized\n")))
        yield* ctx.model.transform((editor) => {
          calls.push("B")
          const before = editor.list()
          deepStrictEqual(before, [{ ...z, name: "A" }, i, d, apple])
          const item = before[0]
          ok(item)
          item.name = "B"
          editor.remove(x, i.id)
          deepStrictEqual(before, [{ ...z, name: "B" }, i, d, apple])
          const after = editor.list()
          const fromX = editor.list(x)
          const fromW = editor.list(w)
          deepStrictEqual(after, [{ ...z, name: "B" }, d, apple])
          deepStrictEqual(fromX, [{ ...z, name: "B" }, d])
          deepStrictEqual(fromW, [apple])
          strictEqual(after[0], before[0])
          strictEqual(after[1], before[2])
          strictEqual(after[2], before[3])
          strictEqual(fromX[0], before[0])
          strictEqual(fromX[1], before[2])
          strictEqual(fromW[0], before[3])
          strictEqual(editor.get(x, z.id), before[0])
          strictEqual(editor.get(x, d.id), before[2])
          strictEqual(editor.get(w, apple.id), before[3])
        })
        const c = yield* ctx.model.transform((editor) => {
          calls.push("C")
          const expected = [{ ...z, name: current }, ...(current === "B" ? [] : [i]), d]
          deepStrictEqual(editor.list(x), expected)
          deepStrictEqual(editor.list(), [...expected, apple])
        }).pipe(Effect.provideService(Scope.Scope, outer))
        yield* read("B")
        ok(calls.includes("provider"))
        calls.length = 0
        yield* check("", "B")
        yield* reload("ABC", "B")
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
        yield* read("B")
        deepStrictEqual(calls, [])
        strictEqual(existsSync(marker), false)
        strictEqual(existsSync(scoped), false)
        strictEqual(fiber.pollUnsafe(), undefined)
        current = "A"
        yield* Fiber.interrupt(fiber)
        const exit = yield* Fiber.await(fiber)
        ok(Exit.isFailure(exit))
        ok(Cause.hasInterruptsOnly(exit.cause))
      } else {
        const expectedError = new Error("D72 scope failure")
        const exit = yield* Effect.exit(Effect.scoped(Effect.gen(function* () {
          yield* temporary
          current = "A"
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
      yield* check("AC", "A")
      yield* reload("AC", "A")
      yield* observer.dispose
      yield* check("A", "A")
      yield* a.dispose
      yield* check("", "z")
      yield* providers.dispose
      deepStrictEqual(yield* ctx.model.list(), { location, data: original })
      deepStrictEqual(yield* ctx.model.list({ types: ["image"] }), { location, data: originalImages })
      deepStrictEqual(calls, [])
      return records
    }).pipe(Effect.orDie)
    yield* ctx.rpc.register(definition, {
      failScope: () => scope(false),
      interruptScope: () => scope(true),
    })
  }).pipe(Effect.orDie),
})
