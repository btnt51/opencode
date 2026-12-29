import { deepStrictEqual } from "node:assert"
import { readFileSync, writeFileSync } from "node:fs"
import { appendFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin"
import { Model } from "@opencode/schema/model"
import { Provider } from "@opencode/schema/provider"
import { Schema } from "effect"

const id = "fixture.model-context.d105"
const definition = Rpc.define({
  id,
  methods: {
    explicit: { input: {}, output: {} },
    implicit: { input: {}, output: {} },
    again: { input: {}, output: {} },
  },
  events: {},
})
const url = new URL("./d105-provider.ts", import.meta.url).href
const providerID = Provider.ID.make("p")
const model = { providerID, id: Model.ID.make("m") }
const models = [
  { ...Model.Info.default(providerID, model.id), name: "Explicit", type: "chat", time: { released: 10 } },
  { ...Model.Info.default(providerID, Model.ID.make("default")), name: "Default", type: "chat", time: { released: 20 } },
]

export default Plugin.define({
  id,
  async setup(ctx) {
    const directory = ctx.location.directory
    const journal = `${directory}/d105-journal`
    function stage(name: string) {
      writeFileSync(`${directory}/d105-stage`, name)
    }
    stage("catalog")
    const info = Schema.decodeUnknownSync(Provider.Info)({
      id: providerID, name: "P", activation: "enabled", package: `aisdk:${url}`,
      headers: { "x-journal": journal },
    })
    await ctx.provider.transform((editor) => {
      editor.list().forEach((entry) => editor.remove(entry.provider.id))
      editor.add({ info: structuredClone(info), models: structuredClone(models) })
    })
    const extra = await ctx.model.transform((editor) => {
      editor.update(providerID, model.id, (item) => {
        item.name = "Renamed"
        item.modelID = Model.ID.make("mapped")
      })
    })
    const expected: { modelId: string, prompt: string }[] = []
    async function generate(prompt: string, modelId: string, text: string) {
      stage(`${prompt} generate`)
      const result = await ctx.experimental.generate.text(modelId === "default" ? { prompt } : { prompt, model })
      stage(`${prompt} journal`)
      expected.push({ modelId, prompt })
      const records = readFileSync(journal, "utf8").trimEnd().split("\n").map((line) => JSON.parse(line))
      deepStrictEqual(records, expected)
      stage(`${prompt} result`)
      deepStrictEqual(result, { text })
      return result
    }
    stage("register rpc")
    await ctx.rpc.register(definition, {
      explicit: async () => {
        stage("transformed catalog")
        const list = await ctx.model.list()
        deepStrictEqual(list.data.map((item) => item.name), ["Default", "Renamed"])
        deepStrictEqual(list.data.map((item) => item.id), ["default", "m"])
        return generate("first", "mapped", "mapped|first")
      },
      implicit: async () => {
        stage("dispose twice")
        await extra.dispose()
        await extra.dispose()
        const list = await ctx.model.list()
        deepStrictEqual(list.data.map((item) => item.name), ["Default", "Explicit"])
        return generate("choose", "default", "default|choose")
      },
      again: () => generate("hello", "m", "world"),
    })
    return async () => {
      await appendFile(`${directory}/d105-marker`, "finalized\n")
    }
  },
})
