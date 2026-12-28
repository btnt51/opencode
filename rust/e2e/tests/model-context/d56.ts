import { deepStrictEqual, ok, strictEqual } from "node:assert"
import { existsSync, readFileSync } from "node:fs"
import { appendFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin/effect"
import { Model } from "@opencode/schema/model"
import { Provider } from "@opencode/schema/provider"
import { Cause, Deferred, Effect, Exit, Fiber, Schema, Scope } from "effect"

const id = "fixture.model-context.d56"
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
    const marker = `${location.directory}/d56-marker`
    const scoped = `${location.directory}/d56-scope-marker`
    yield* Effect.addFinalizer(() => Effect.promise(() => appendFile(marker, "finalized\n")))
    const outer = yield* Effect.scope
    const initial = yield* ctx.model.list()
    const images = yield* ctx.model.list({ types: ["image"] })
    deepStrictEqual(initial, { location, data: initial.data })
    deepStrictEqual(images, { location, data: images.data })
    const original = structuredClone(initial.data)
    const originalImages = structuredClone(images.data)
    const providerID = Provider.ID.make("fixture-d56")
    const headers = { "x-fixture": "d56" }
    const provider = Schema.decodeUnknownSync(Provider.Info)({
      id: providerID, name: "D56", activation: "enabled", package: "fixture-d56", headers,
    })
    const z = { ...Model.Info.default(providerID, Model.ID.make("z")), name: "z", type: "chat" }
    const i = { ...Model.Info.default(providerID, Model.ID.make("i")), name: "i", type: "image" }
    const inherited = { package: "fixture-d56", headers, compatibility: undefined, settings: undefined, body: undefined }
    const calls: string[] = []
    const providers = yield* ctx.provider.transform((editor) => {
      calls.push("provider")
      editor.list().forEach((record) => editor.remove(record.provider.id))
      editor.add({ info: structuredClone(provider), models: structuredClone([z, i]) })
    })
    let selected = "A1"
    const a = yield* ctx.model.transform((editor) => {
      calls.push("A")
      editor.update(providerID, z.id, (item) => {
        strictEqual(item.name, "z")
        item.name = selected
      })
    })
    const read = (name: string) => Effect.gen(function* () {
      const chat = yield* ctx.model.list()
      deepStrictEqual(chat, { location, data: [{ ...z, name, ...inherited }] })
      const image = yield* ctx.model.list({ types: ["image"] })
      deepStrictEqual(image, { location, data: [{ ...i, ...inherited }] })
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
      let suffix = "-B"
      let registrations: { b: typeof a, c: typeof a } | undefined
      const temporary = Effect.gen(function* () {
        yield* Effect.addFinalizer(() => Effect.promise(() => appendFile(scoped, "finalized\n")))
        const b = yield* ctx.model.transform((editor) => {
          calls.push("B")
          editor.update(providerID, z.id, (item) => {
            strictEqual(item.name, selected)
            item.name += "-B"
          })
        })
        const c = yield* ctx.model.transform((editor) => {
          calls.push("C")
          strictEqual(editor.get(providerID, z.id)?.name, selected + suffix)
        }).pipe(Effect.provideService(Scope.Scope, outer))
        yield* read("A1-B")
        ok(calls.includes("provider"))
        calls.length = 0
        yield* check("", "A1-B")
        selected = "A2"
        yield* check("", "A1-B")
        yield* reload("ABC", "A2-B")
        yield* reload("ABC", "A2-B")
        strictEqual(existsSync(marker), false)
        strictEqual(existsSync(scoped), false)
        registrations = { b, c }
      }).pipe(Effect.orDie)
      if (interrupt) {
        const ready = yield* Deferred.make<void>()
        const fiber = yield* Effect.forkChild(Effect.scoped(Effect.gen(function* () {
          yield* Deferred.complete(ready, temporary)
          yield* Effect.never
        })))
        yield* Deferred.await(ready)
        yield* read("A2-B")
        deepStrictEqual(calls, [])
        strictEqual(existsSync(marker), false)
        strictEqual(existsSync(scoped), false)
        strictEqual(fiber.pollUnsafe(), undefined)
        suffix = ""
        yield* Fiber.interrupt(fiber)
        const exit = yield* Fiber.await(fiber)
        ok(Exit.isFailure(exit))
        ok(Cause.hasInterruptsOnly(exit.cause))
      } else {
        const expectedError = new Error("D56 scope failure")
        const exit = yield* Effect.exit(Effect.scoped(Effect.gen(function* () {
          yield* temporary
          suffix = ""
          return yield* Effect.fail(expectedError)
        })))
        ok(Exit.isFailure(exit))
        strictEqual(exit.cause.reasons.length, 1)
        const reason = exit.cause.reasons[0]
        ok(reason && Cause.isFailReason(reason))
        strictEqual(reason.error, expectedError)
      }
      ok(registrations)
      strictEqual(readFileSync(scoped, "utf8"), "finalized\n")
      strictEqual(existsSync(marker), false)
      yield* check("AC", "A2")
      yield* registrations.b.dispose
      yield* check("", "A2")
      yield* reload("AC", "A2")
      yield* registrations.c.dispose
      yield* check("A", "A2")
      yield* reload("A", "A2")
      yield* a.dispose
      yield* check("", "z")
      yield* reload("", "z")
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
