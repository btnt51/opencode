import { deepStrictEqual } from "node:assert"
import { readFileSync, writeFileSync } from "node:fs"
import { appendFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin"
import { Model } from "@opencode/schema/model"
import { Provider } from "@opencode/schema/provider"
import { Schema } from "effect"

const id = "fixture.model-context.d109"
const definition = Rpc.define({
  id,
  methods: {
    edit: { input: {}, output: {} },
    generate: { input: {}, output: {} },
    dimensions: { input: {}, output: {} },
  },
  events: {},
})
const providerID = Provider.ID.make("p")
const model = { providerID, id: Model.ID.make("m") }

export default Plugin.define({
  id,
  async setup(ctx) {
    const directory = ctx.location.directory
    function stage(name: string) {
      writeFileSync(`${directory}/d109-stage`, name)
    }
    stage("fixture")
    const [baseURL, red, blue] = Schema.decodeUnknownSync(Schema.Tuple([Schema.String, Schema.String, Schema.String]))(
      readFileSync(`${directory}/d109-input`, "utf8").split("\n"),
    )
    const mime = "image/png"
    const images = [red, blue].map((data) => ({ type: "image", data, mime }))
    stage("provider")
    const info = Schema.decodeUnknownSync(Provider.Info)({
      id: providerID,
      name: "P",
      activation: "enabled",
      package: "@opencode/ai/providers/xai/images",
      settings: { baseURL, apiKey: "fixture", accessToken: "fixture-access", authToken: "fixture-auth", seed: 42 },
    })
    await ctx.provider.transform((editor) => {
      editor.list().forEach((entry) => editor.remove(entry.provider.id))
      editor.add({
        info: structuredClone(info),
        models: [{ ...Model.Info.default(providerID, model.id), name: "Original", type: "image" }],
      })
    })
    stage("transform")
    const registration = await ctx.model.transform((editor) => {
      editor.update(providerID, model.id, (item) => {
        item.name = "Renamed"
        item.modelID = Model.ID.make("mapped")
      })
    })
    async function catalog(name: string) {
      stage(`catalog ${name}`)
      const list = await ctx.model.list({ types: ["image"] })
      deepStrictEqual(list.data.map((item) => [item.providerID, item.id, item.name]), [["p", "m", name]])
    }
    stage("register rpc")
    await ctx.rpc.register(definition, {
      edit: async () => {
        await catalog("Renamed")
        stage("edit request")
        const result = await ctx.experimental.generate.image({
          model,
          prompt: "blend",
          images: [{ data: blue, mime, name: "blue.png" }, { data: red, mime }],
          n: 2,
          aspect: "16:9",
          resolution: "2K",
        })
        stage("edit result")
        deepStrictEqual(result, { images, native: { xai: { usage: { images: 2 } } } })
        return result
      },
      generate: async () => {
        stage("dispose twice")
        await registration.dispose()
        await registration.dispose()
        await catalog("Original")
        stage("generation request")
        const result = await ctx.experimental.generate.image({ model, prompt: "sky" })
        stage("generation result")
        deepStrictEqual(result, { images: [{ type: "image", data: blue, mime }] })
        return result
      },
      dimensions: async () => {
        stage("dimensions request")
        const result = await ctx.experimental.generate.image({
          model, prompt: "sunset", aspect: "0:1", resolution: "custom",
        })
        stage("dimensions result")
        deepStrictEqual(result, { images: [{ type: "image", data: red, mime }] })
        return result
      },
    })
    return async () => {
      await appendFile(`${directory}/d109-marker`, "finalized\n")
    }
  },
})
