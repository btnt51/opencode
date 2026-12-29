import { deepStrictEqual, strictEqual } from "node:assert"
import { existsSync, readFileSync, writeFileSync } from "node:fs"
import { appendFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin/effect"
import { Model } from "@opencode/schema/model"
import { Provider } from "@opencode/schema/provider"
import { Effect, Schema } from "effect"

const id = "fixture.model-context.d111"
const definition = Rpc.define({
  id,
  methods: {
    scope: { input: Schema.Unknown, output: Schema.Array(Schema.Unknown) },
  },
  events: {},
})
const providerID = Provider.ID.make("p")
const model = { providerID, id: Model.ID.make("m") }

export default Plugin.define({
  id,
  effect: (ctx) => Effect.gen(function* () {
    const directory = ctx.location.directory
    function stage(name: string) {
      writeFileSync(`${directory}/d111-stage`, name)
    }
    stage("fixture")
    const [baseURL, red, blue] = Schema.decodeUnknownSync(Schema.Tuple([Schema.String, Schema.String, Schema.String]))(
      readFileSync(`${directory}/d111-input`, "utf8").split("\n"),
    )
    const mime = "image/png"
    const images = [red, blue].map((data) => ({ type: "image", data, mime }))
    stage("provider")
    const info = Schema.decodeUnknownSync(Provider.Info)({
      id: providerID,
      name: "P",
      activation: "enabled",
      package: "@opencode/ai/providers/xai/images",
      settings: { baseURL, apiKey: "fixture" },
    })
    yield* ctx.provider.transform((editor) => {
      editor.list().forEach((entry) => editor.remove(entry.provider.id))
      editor.add({
        info: structuredClone(info),
        models: [{ ...Model.Info.default(providerID, model.id), name: "Original", type: "image" }],
      })
    })
    const marker = `${directory}/d111-marker`
    const scoped = `${directory}/d111-scope-marker`
    yield* Effect.addFinalizer(() => Effect.promise(() => appendFile(marker, "finalized\n")))
    const catalog = (name: string) => Effect.gen(function* () {
      stage(`catalog ${name}`)
      const list = yield* ctx.model.list({ types: ["image"] })
      deepStrictEqual(list.data.map((item) => [item.providerID, item.id, item.name]), [["p", "m", name]])
    })
    stage("register rpc")
    yield* ctx.rpc.register(definition, {
      scope: () => Effect.gen(function* () {
        const { registration, edit } = yield* Effect.scoped(Effect.gen(function* () {
          yield* Effect.addFinalizer(() => Effect.promise(() => appendFile(scoped, "finalized\n")))
          stage("transform")
          const registration = yield* ctx.model.transform((editor) => {
            editor.update(providerID, model.id, (item) => {
              item.name = "Renamed"
              item.modelID = Model.ID.make("mapped")
            })
          })
          yield* catalog("Renamed")
          stage("edit request")
          const edit = yield* ctx.experimental.generate.image({
            model,
            prompt: "blend",
            images: [{ data: blue, mime, name: "blue.png" }],
            n: 2,
            aspect: "16:9",
            resolution: "2K",
          })
          stage("edit result")
          deepStrictEqual(edit, { images, native: { xai: { usage: { images: 2 } } } })
          strictEqual(existsSync(scoped), false)
          strictEqual(existsSync(marker), false)
          return { registration, edit }
        }))
        stage("scope closed")
        strictEqual(readFileSync(scoped, "utf8"), "finalized\n")
        strictEqual(existsSync(marker), false)
        yield* catalog("Original")
        stage("url request")
        const url = yield* ctx.experimental.generate.image({ model, prompt: "sky" })
        stage("url result")
        deepStrictEqual(url, { images: [{ type: "image", data: blue, mime }] })
        stage("dispose twice")
        yield* registration.dispose
        yield* registration.dispose
        stage("repeat request")
        const repeat = yield* ctx.experimental.generate.image({ model, prompt: "sunset" })
        stage("repeat result")
        deepStrictEqual(repeat, { images: [{ type: "image", data: red, mime }] })
        strictEqual(readFileSync(scoped, "utf8"), "finalized\n")
        strictEqual(existsSync(marker), false)
        return [edit, url, repeat]
      }).pipe(Effect.orDie),
    })
  }).pipe(Effect.orDie),
})
