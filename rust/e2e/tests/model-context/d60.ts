import { appendFile } from "node:fs/promises"
import { deepStrictEqual, ok, strictEqual } from "node:assert"
import { existsSync, readFileSync } from "node:fs"
import { Plugin, Rpc } from "@opencode/plugin/effect"
import { Model } from "@opencode/schema/model"
import { Provider } from "@opencode/schema/provider"
import { Cause, Deferred, Effect, Exit, Fiber, Schema, Scope } from "effect"

const id = "fixture.model-context.d60"
const definition = Rpc.define({
  id,
  methods: {
    matrix: { input: Schema.Unknown, output: Schema.Array(Schema.Array(Schema.String)) },
    failScope: { input: Schema.Unknown, output: Schema.Array(Schema.Array(Schema.String)) },
    interruptScope: { input: Schema.Unknown, output: Schema.Array(Schema.Array(Schema.String)) },
  },
  events: {},
})

const info = Schema.decodeUnknownSync(Provider.Info)
const x = Provider.ID.make("fixture-d60")
const y = Provider.ID.make("fixture-d60-hidden")
const free = Provider.ID.make("opencode")
const headers = { "x-fixture": "d60", "x-shared": "provider" }
const provider = (id: typeof x) => info({ id, name: id, activation: "enabled", package: "fixture-d60", headers })
const hidden = info({ id: y, name: "Y", activation: "auto", package: "", integrationID: "fixture-d60-unavailable" })

function chat(name: string, released: number, input: string[], output: string[], providerID = x): Model.Info {
  const base = Model.Info.default(providerID, Model.ID.make(name))
  return {
    ...base, name, type: "chat", time: { released },
    capabilities: { ...base.capabilities, input, output },
  }
}

const badInput = chat("bad-input", 60, ["image"], ["text"])
const badOutput = chat("bad-output", 50, ["text"], ["image"])
const text = { ...chat("text", 40, ["image", "text/plain"], ["image", "text/plain"]), headers: { "x-shared": "model" } }
const empty = chat("empty", 30, [], [])
const old = chat("old", 20, ["text"], ["text"])
const emptyInputImage = chat("empty-input-image", 30, [], ["image"])
const emptyOutputImage = chat("empty-output-image", 30, ["image"], [])
const emptyInputText = chat("empty-input-text", 30, [], ["text/plain"])
const emptyOutputText = chat("empty-output-text", 30, ["text/plain"], [])
const opaque = { ...chat("opaque", 10, ["image"], ["image"]), compatibility: { requireReasoning: false } }
const disabled = { ...chat("disabled", 80, [], []), enabled: false }
const image = { ...chat("image", 90, [], []), type: "image" }
const unavailable = chat("hidden", 100, [], [], y)
const priority = chat("big-pickle", 1, [], [], free)
const newer = chat("newer", 2, [], [], free)
const normal = [badInput, badOutput, text, empty, old, opaque]

export default Plugin.define({
  id,
  effect: (ctx) => Effect.gen(function* () {
    const location = ctx.location
    const marker = `${location.directory}/d60-marker`
    const scoped = `${location.directory}/d60-scope-marker`
    yield* Effect.addFinalizer(() => Effect.promise(() => appendFile(marker, "finalized\n")))
    const outer = yield* Effect.scope
    const original = structuredClone((yield* ctx.model.list()).data)
    const originalDefault = structuredClone((yield* ctx.model.default()).data)
    let catalog = "empty"
    let candidate = emptyInputImage
    const providers = yield* ctx.provider.transform((editor) => {
      editor.list().forEach((record) => editor.remove(record.provider.id))
      if (catalog === "empty") return
      if (catalog === "pair") {
        editor.add({ info: provider(x), models: structuredClone([old, candidate]) })
        return
      }
      if (catalog === "free") {
        editor.add({ info: provider(free), models: structuredClone([newer, priority]) })
        return
      }
      const models = catalog === "none" ? [badOutput, badInput]
        : catalog === "arrays" ? [empty] : [old, disabled, opaque, image, empty, text, badInput, badOutput]
      const visible = catalog === "normal" ? info({
        ...provider(x), compatibility: { reasoningField: "reasoning_content", requireReasoning: true },
      }) : provider(x)
      editor.add({ info: visible, models: structuredClone(models) })
      editor.add({ info: structuredClone(hidden), models: structuredClone([unavailable]) })
    })
    const expected = (item: Model.Info) => ({
      ...item, package: "fixture-d60", headers: { ...headers, ...item.headers },
      settings: undefined, body: undefined,
      compatibility: catalog === "normal"
        ? { reasoningField: "reasoning_content", requireReasoning: item.id !== opaque.id }
        : undefined,
    })
    const read = (items: Model.Info[], chosen?: Model.Info) => Effect.gen(function* () {
      const result = yield* ctx.model.default()
      ok(Object.hasOwn(result, "data"))
      deepStrictEqual(result, { location, data: chosen ? expected(chosen) : undefined })
      const list = yield* ctx.model.list()
      deepStrictEqual(list, { location, data: items.map(expected) })
      return [result.data?.id ?? "", ...list.data.map((item) => item.id)]
    })
    const scope = (interrupt: boolean) => Effect.gen(function* () {
      const calls: string[] = []
      const records: string[][] = []
      const check = (journal: string, chosen: Model.Info) => Effect.gen(function* () {
        deepStrictEqual(calls, [...journal])
        const first = yield* read(normal, chosen)
        const second = yield* read(normal, chosen)
        deepStrictEqual(second, first)
        deepStrictEqual(calls, [...journal])
        records.push([calls.join(""), ...first])
        calls.length = 0
      })
      const a = yield* ctx.model.transform((editor) => {
        calls.push("A")
        strictEqual(editor.default.set(x, old.id), undefined)
      }).pipe(Effect.provideService(Scope.Scope, outer))
      let current = opaque.id
      let registrations: { b: typeof a, c: typeof a } | undefined
      const temporary = Effect.gen(function* () {
        yield* Effect.addFinalizer(() => Effect.promise(() => appendFile(scoped, "finalized\n")))
        const b = yield* ctx.model.transform((editor) => {
          calls.push("B")
          deepStrictEqual(editor.default.get(), { providerID: x, modelID: old.id })
          strictEqual(editor.default.set(x, opaque.id), undefined)
        })
        const c = yield* ctx.model.transform((editor) => {
          calls.push("C")
          deepStrictEqual(editor.default.get(), { providerID: x, modelID: current })
        }).pipe(Effect.provideService(Scope.Scope, outer))
        calls.length = 0
        strictEqual(yield* ctx.model.reload(), undefined)
        yield* check("ABC", opaque)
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
        yield* read(normal, opaque)
        deepStrictEqual(calls, [])
        strictEqual(existsSync(marker), false)
        strictEqual(existsSync(scoped), false)
        strictEqual(fiber.pollUnsafe(), undefined)
        current = old.id
        yield* Fiber.interrupt(fiber)
        const exit = yield* Fiber.await(fiber)
        ok(Exit.isFailure(exit))
        ok(Cause.hasInterruptsOnly(exit.cause))
      } else {
        const expectedError = new Error("D60 scope failure")
        const exit = yield* Effect.exit(Effect.scoped(Effect.gen(function* () {
          yield* temporary
          current = old.id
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
      yield* check("AC", old)
      yield* registrations.b.dispose
      yield* check("", old)
      yield* registrations.c.dispose
      yield* check("A", old)
      yield* a.dispose
      yield* check("", text)
      yield* providers.dispose
      deepStrictEqual(yield* ctx.model.list(), { location, data: original })
      deepStrictEqual(yield* ctx.model.default(), { location, data: originalDefault })
      deepStrictEqual(calls, [])
      return records
    }).pipe(Effect.orDie)
    yield* ctx.rpc.register(definition, {
      matrix: () => Effect.gen(function* () {
        const rows = [yield* read([])]
        catalog = "none"
        yield* ctx.provider.reload()
        rows.push(yield* read([badInput, badOutput]))
        catalog = "arrays"
        yield* ctx.provider.reload()
        rows.push(yield* read([empty], empty))
        catalog = "pair"
        for (const [model, chosen] of [
          [emptyInputImage, old],
          [emptyOutputImage, old],
          [emptyInputText, emptyInputText],
          [emptyOutputText, emptyOutputText],
        ] as const) {
          candidate = model
          yield* ctx.provider.reload()
          rows.push(yield* read([model, old], chosen))
        }
        catalog = "free"
        yield* ctx.provider.reload()
        rows.push(yield* read([priority, newer], priority))
        catalog = "normal"
        yield* ctx.provider.reload()
        rows.push(yield* read(normal, text))
        for (const [providerID, modelID] of [
          [x, Model.ID.make("missing")], [x, disabled.id], [y, unavailable.id], [x, image.id],
        ] as const) {
          let applied = false
          const invalid = yield* ctx.model.transform((editor) => {
            applied = editor.default.set(providerID, modelID) === undefined
          }).pipe(Effect.provideService(Scope.Scope, outer))
          rows.push(yield* read(normal, text))
          ok(applied)
          yield* invalid.dispose
        }
        return rows
      }).pipe(Effect.orDie),
      failScope: () => scope(false),
      interruptScope: () => scope(true),
    })
  }).pipe(Effect.orDie),
})
