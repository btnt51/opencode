import { deepStrictEqual, strictEqual } from "node:assert"
import { existsSync, readFileSync, writeFileSync } from "node:fs"
import { appendFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin/effect"
import { Model } from "@opencode/schema/model"
import { Provider } from "@opencode/schema/provider"
import { Effect, Schema } from "effect"

const id = "fixture.model-context.d107"
const definition = Rpc.define({
  id,
  methods: {
    scope: { input: Schema.Unknown, output: Schema.Array(Schema.String) },
  },
  events: {},
})
const url = new URL("./d107-provider.ts", import.meta.url).href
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
    const journal = `${directory}/d107-journal`
    function stage(name: string) {
      writeFileSync(`${directory}/d107-stage`, name)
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
    const marker = `${directory}/d107-marker`
    const scoped = `${directory}/d107-scope-marker`
    yield* Effect.addFinalizer(() => Effect.promise(() => appendFile(marker, "finalized\n")))
    stage("register rpc")
    yield* ctx.rpc.register(definition, {
      scope: () => Effect.gen(function* () {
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
        const extra = yield* Effect.scoped(Effect.gen(function* () {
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
          return registration
        }))
        stage("scope closed")
        strictEqual(readFileSync(scoped, "utf8"), "finalized\n")
        strictEqual(existsSync(marker), false)
        const restored = yield* ctx.model.list()
        deepStrictEqual(restored.data.map((item) => item.name), ["Default", "Explicit"])
        yield* generate("hello", "m", "world")
        yield* generate("choose", "default", "default|choose")
        stage("dispose twice")
        yield* extra.dispose
        yield* extra.dispose
        yield* generate("repeat", "m", "m|repeat")
        strictEqual(readFileSync(scoped, "utf8"), "finalized\n")
        return results
      }).pipe(Effect.orDie),
    })
  }).pipe(Effect.orDie),
})
