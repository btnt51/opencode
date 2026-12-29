import { deepStrictEqual, ok, strictEqual } from "node:assert"
import { existsSync, readFileSync, writeFileSync } from "node:fs"
import { appendFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin/effect"
import { Model } from "@opencode/schema/model"
import { Provider } from "@opencode/schema/provider"
import { Cause, Deferred, Effect, Exit, Fiber, Schema } from "effect"

const id = "fixture.model-context.d108"
const definition = Rpc.define({
  id,
  methods: {
    failScope: { input: Schema.Unknown, output: Schema.Array(Schema.String) },
    interruptScope: { input: Schema.Unknown, output: Schema.Array(Schema.String) },
  },
  events: {},
})
const url = new URL("./d108-provider.ts", import.meta.url).href
const providerID = Provider.ID.make("p")
const model = { providerID, id: Model.ID.make("m") }
const models = [
  { ...Model.Info.default(providerID, model.id), name: "Explicit", type: "chat", time: { released: 10 } },
  { ...Model.Info.default(providerID, Model.ID.make("default")), name: "Default", type: "chat", time: { released: 20 } },
]

export default Plugin.define({
  id,
  effect: (ctx) => Effect.gen(function* () {
    const directory = ctx.location.directory
    const journal = `${directory}/d108-journal`
    function stage(name: string) {
      writeFileSync(`${directory}/d108-stage`, name)
    }
    stage("catalog")
    const info = Schema.decodeUnknownSync(Provider.Info)({
      id: providerID, name: "P", activation: "enabled", package: `aisdk:${url}`,
      headers: { "x-journal": journal },
    })
    yield* ctx.provider.transform((editor) => {
      editor.list().forEach((entry) => editor.remove(entry.provider.id))
      editor.add({ info: structuredClone(info), models: structuredClone(models) })
    })
    const marker = `${directory}/d108-marker`
    const scoped = `${directory}/d108-scope-marker`
    yield* Effect.addFinalizer(() => Effect.promise(() => appendFile(marker, "finalized\n")))
    const scope = (interrupt: boolean) => Effect.gen(function* () {
      const expected: { modelId: string, prompt: string }[] = []
      const results: string[] = []
      const generate = (prompt: string, modelId: string, text: string) => Effect.gen(function* () {
        stage(`${prompt} generate`)
        const result = yield* ctx.experimental.generate.text(modelId === "default" ? { prompt } : { prompt, model })
        stage(`${prompt} journal`)
        expected.push({ modelId, prompt })
        const records = readFileSync(journal, "utf8").trimEnd().split("\n").map((line) => JSON.parse(line))
        deepStrictEqual(records, expected)
        stage(`${prompt} result`)
        deepStrictEqual(result, { text })
        results.push(result.text)
        strictEqual(existsSync(marker), false)
      })
      let dispose: Effect.Effect<void> | undefined
      const temporary = Effect.gen(function* () {
        yield* Effect.addFinalizer(() => Effect.promise(() => appendFile(scoped, "finalized\n")))
        stage("scoped catalog")
        const registration = yield* ctx.model.transform((editor) => {
          editor.update(providerID, model.id, (item) => {
            item.name = "Renamed"
            item.modelID = Model.ID.make("mapped")
          })
        })
        const list = yield* ctx.model.list()
        deepStrictEqual(list.data.map((item) => item.name), ["Default", "Renamed"])
        deepStrictEqual(list.data.map((item) => item.id), ["default", "m"])
        yield* generate("first", "mapped", "mapped|first")
        strictEqual(existsSync(scoped), false)
        dispose = registration.dispose
      }).pipe(Effect.orDie)
      if (interrupt) {
        const ready = yield* Deferred.make<void>()
        const fiber = yield* Effect.forkChild(Effect.scoped(Effect.gen(function* () {
          yield* Deferred.complete(ready, temporary)
          yield* Effect.never
        })))
        yield* Deferred.await(ready)
        stage("interrupt scope")
        strictEqual(existsSync(marker), false)
        strictEqual(existsSync(scoped), false)
        strictEqual(fiber.pollUnsafe(), undefined)
        yield* Fiber.interrupt(fiber)
        const exit = yield* Fiber.await(fiber)
        ok(Exit.isFailure(exit))
        ok(Cause.hasInterruptsOnly(exit.cause))
      } else {
        const failure = new Error("D108 scope failure")
        const exit = yield* Effect.exit(Effect.scoped(Effect.gen(function* () {
          yield* temporary
          stage("fail scope")
          return yield* Effect.fail(failure)
        })))
        ok(Exit.isFailure(exit))
        strictEqual(exit.cause.reasons.length, 1)
        const reason = exit.cause.reasons[0]
        ok(reason && Cause.isFailReason(reason))
        strictEqual(reason.error, failure)
      }
      ok(dispose)
      stage("scope closed")
      strictEqual(readFileSync(scoped, "utf8"), "finalized\n")
      strictEqual(existsSync(marker), false)
      const restored = yield* ctx.model.list()
      deepStrictEqual(restored.data.map((item) => item.name), ["Default", "Explicit"])
      yield* generate("hello", "m", "world")
      yield* generate("choose", "default", "default|choose")
      stage("dispose twice")
      yield* dispose
      yield* dispose
      yield* generate("repeat", "m", "m|repeat")
      strictEqual(readFileSync(scoped, "utf8"), "finalized\n")
      return results
    }).pipe(Effect.orDie)
    stage("register rpc")
    yield* ctx.rpc.register(definition, {
      failScope: () => scope(false),
      interruptScope: () => scope(true),
    })
  }).pipe(Effect.orDie),
})
