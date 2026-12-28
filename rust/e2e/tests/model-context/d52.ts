import { deepStrictEqual, ok, strictEqual } from "node:assert"
import { existsSync, readFileSync } from "node:fs"
import { appendFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin/effect"
import { Model } from "@opencode/schema/model"
import { Provider } from "@opencode/schema/provider"
import { Cause, Deferred, Effect, Exit, Fiber, Schema, Scope } from "effect"

const id = "fixture.model-context.d52"
const info = Schema.decodeUnknownSync(Provider.Info)
const definition = Rpc.define({
  id,
  methods: {
    groups: { input: Schema.Unknown, output: Schema.Array(Schema.Array(Schema.String)) },
    free: { input: Schema.Unknown, output: Schema.Array(Schema.String) },
    mixed: { input: Schema.Unknown, output: Schema.Array(Schema.String) },
    compatibility: { input: Schema.Unknown, output: Schema.Array(Schema.String) },
    failScope: { input: Schema.Unknown, output: Schema.Array(Schema.String) },
    interruptScope: { input: Schema.Unknown, output: Schema.Array(Schema.String) },
  },
  events: {},
})

const x = Provider.ID.make("zz-x")
const y = Provider.ID.make("aa-y")
const opencode = Provider.ID.make("opencode")
const headers = { "x-fixture": "provider", "x-shared": "provider" }
const visible = info({ id: x, name: "X", activation: "enabled", package: "fixture-x", headers })
const hidden = info({ id: y, name: "Y", activation: "auto", package: "", integrationID: "fixture-d52-unavailable" })
const free = info({ id: opencode, name: "Free", activation: "enabled", package: "", headers })
const compatibleID = Provider.ID.make("fixture-d52-compatibility")
const compatible = info({
  id: compatibleID, name: "Compatibility", activation: "enabled", package: "fixture-d52", headers,
  compatibility: { reasoningField: "reasoning_content", requireReasoning: true },
})

function model(provider: typeof x, name: string, released: number, type?: string): Model.Info {
  return {
    ...Model.Info.default(provider, Model.ID.make(name)),
    name,
    time: { released },
    ...(type ? { type } : {}),
  }
}

const z = { ...model(x, "z", 10), headers: { "x-shared": "model" } }
const a = model(x, "a", 30, "chat")
const b = model(x, "b", 30, "chat")
const i = model(x, "i", 20, "image")
const j = model(x, "j", 40, "image")
const models = [
  z, a, b, i, j,
  { ...model(x, "disabled-chat", 60, "chat"), enabled: false },
  { ...model(x, "disabled-image", 60, "image"), enabled: false },
]
const priority = [
  model(opencode, "big-pickle", 1),
  model(opencode, "deepseek-v4.1-flash-free", 2),
  model(opencode, "glm-5.3-flash-free", 3),
  model(opencode, "muse-spark-1.3-contributor-free", 4),
]
const newer = model(opencode, "newer", 70)
const older = model(opencode, "older", 50)
const outside = model(x, "outside", 60)
const inherited = model(compatibleID, "inherited", 20)
const overridden = { ...model(compatibleID, "overridden", 10), compatibility: { requireReasoning: false } }
const fromX = (item: Model.Info) => ({ ...item, package: "fixture-x", headers: { ...headers, ...item.headers } })
const fromFree = (item: Model.Info) => ({ ...item, package: "", headers })
const chat = [a, b, z].map(fromX)
const image = [j, i].map(fromX)

export default Plugin.define({
  id,
  effect: (ctx) => Effect.gen(function* () {
    const location = ctx.location
    const marker = `${location.directory}/d52-marker`
    const scoped = `${location.directory}/d52-scope-marker`
    yield* Effect.addFinalizer(() => Effect.promise(() => appendFile(marker, "finalized\n")))
    const outer = yield* Effect.scope
    const initial = yield* ctx.model.list()
    deepStrictEqual(initial, { location, data: initial.data })
    ok(Array.isArray(initial.data))
    const baseline = { location, data: structuredClone(initial.data) }
    let catalog = "groups"
    const providers = yield* ctx.provider.transform((editor) => {
      editor.list().forEach((record) => editor.remove(record.provider.id))
      editor.add({ info: structuredClone(hidden), models: [model(y, "hidden", 100)] })
      ok(editor.get(y)?.models.has("hidden"))
      if (catalog === "compatibility") {
        editor.add({ info: structuredClone(compatible), models: structuredClone([overridden, inherited]) })
        return
      }
      if (catalog === "groups") {
        editor.add({ info: structuredClone(visible), models: structuredClone(models) })
        return
      }
      editor.add({ info: structuredClone(free), models: structuredClone([older, ...priority].reverse().concat(newer)) })
      if (catalog === "mixed") editor.add({ info: structuredClone(visible), models: [structuredClone(outside)] })
    })
    const list = (items: Model.Info[], types?: string[]) => Effect.gen(function* () {
      const result = yield* (types ? ctx.model.list({ types }) : ctx.model.list())
      const data = items.map((item) => ({
        ...item,
        compatibility: catalog === "compatibility" ? item.compatibility : undefined,
        settings: undefined,
        body: undefined,
      }))
      deepStrictEqual(result, { location, data })
      return result.data.map((item) => item.id)
    })
    const scope = (interrupt: boolean) => Effect.gen(function* () {
      catalog = "groups"
      yield* ctx.provider.reload()
      const calls: string[] = []
      const check = (expected: string, name: string) => Effect.gen(function* () {
        strictEqual(calls.join(""), expected)
        const data = [a, b, { ...z, name }].map(fromX)
        yield* list(data)
        yield* list(data)
        strictEqual(calls.join(""), expected)
        return calls.join("")
      })
      const first = yield* ctx.model.transform((editor) => {
        calls.push("A")
        editor.update(x, z.id, (item) => {
          strictEqual(item.name, "z")
          item.name = "A"
        })
      }).pipe(Effect.provideService(Scope.Scope, outer))
      let current = "B"
      let observer: typeof first | undefined
      const temporary = Effect.gen(function* () {
        yield* Effect.addFinalizer(() => Effect.promise(() => appendFile(scoped, "finalized\n")))
        yield* ctx.model.transform((editor) => {
          calls.push("B")
          editor.update(x, z.id, (item) => {
            strictEqual(item.name, "A")
            item.name = "B"
          })
        })
        observer = yield* ctx.model.transform((editor) => {
          calls.push("C")
          strictEqual(editor.get(x, z.id)?.name, current)
        }).pipe(Effect.provideService(Scope.Scope, outer))
        calls.length = 0
        strictEqual(yield* ctx.model.reload(), undefined)
        const replay = yield* check("ABC", "B")
        strictEqual(existsSync(marker), false)
        strictEqual(existsSync(scoped), false)
        return replay
      }).pipe(Effect.orDie)
      let inside = ""
      if (interrupt) {
        const ready = yield* Deferred.make<string>()
        const fiber = yield* Effect.forkChild(Effect.scoped(Effect.gen(function* () {
          yield* Deferred.complete(ready, temporary)
          yield* Effect.never
        })))
        inside = yield* Deferred.await(ready)
        yield* check("ABC", "B")
        strictEqual(existsSync(scoped), false)
        strictEqual(existsSync(marker), false)
        strictEqual(fiber.pollUnsafe(), undefined)
        current = "A"
        calls.length = 0
        yield* Fiber.interrupt(fiber)
        const exit = yield* Fiber.await(fiber)
        ok(Exit.isFailure(exit))
        ok(Cause.hasInterruptsOnly(exit.cause))
      } else {
        const expectedError = new Error("D52 scope failure")
        const exit = yield* Effect.exit(Effect.scoped(Effect.gen(function* () {
          inside = yield* temporary
          current = "A"
          calls.length = 0
          return yield* Effect.fail(expectedError)
        })))
        ok(Exit.isFailure(exit))
        strictEqual(exit.cause.reasons.length, 1)
        const reason = exit.cause.reasons[0]
        ok(reason && Cause.isFailReason(reason))
        strictEqual(reason.error, expectedError)
      }
      strictEqual(existsSync(marker), false)
      strictEqual(readFileSync(scoped, "utf8"), "finalized\n")
      const after = yield* check("AC", "A")
      calls.length = 0
      strictEqual(yield* ctx.model.reload(), undefined)
      const replay = yield* check("AC", "A")
      calls.length = 0
      ok(observer)
      yield* observer.dispose
      const afterC = yield* check("A", "A")
      calls.length = 0
      yield* first.dispose
      const afterA = yield* check("", "z")
      yield* providers.dispose
      const restored = yield* ctx.model.list()
      deepStrictEqual(restored, baseline)
      strictEqual(calls.length, 0)
      return [interrupt ? "interrupted" : "failed", inside, after, replay, afterC, afterA, restored.location.directory]
    }).pipe(Effect.orDie)
    yield* ctx.rpc.register(definition, {
      groups: () => Effect.gen(function* () {
        return [
          yield* list(chat),
          yield* list(chat, []),
          yield* list(chat, ["chat"]),
          yield* list(image, ["image"]),
          yield* list([...image, ...chat], ["image", "unknown", "chat", "image"]),
          yield* list([...chat, ...image], ["chat", "image"]),
          yield* list([], ["unknown"]),
        ]
      }).pipe(Effect.orDie),
      free: () => Effect.gen(function* () {
        catalog = "free"
        yield* ctx.provider.reload()
        return yield* list([...priority, newer, older].map(fromFree))
      }).pipe(Effect.orDie),
      mixed: () => Effect.gen(function* () {
        catalog = "mixed"
        yield* ctx.provider.reload()
        return yield* list([fromFree(newer), fromX(outside), fromFree(older), ...priority.slice().reverse().map(fromFree)])
      }).pipe(Effect.orDie),
      compatibility: () => Effect.gen(function* () {
        catalog = "compatibility"
        yield* ctx.provider.reload()
        return yield* list([
          {
            ...inherited, package: "fixture-d52", headers,
            compatibility: { reasoningField: "reasoning_content", requireReasoning: true },
          },
          {
            ...overridden, package: "fixture-d52", headers,
            compatibility: { reasoningField: "reasoning_content", requireReasoning: false },
          },
        ])
      }).pipe(Effect.orDie),
      failScope: () => scope(false),
      interruptScope: () => scope(true),
    })
  }).pipe(Effect.orDie),
})
