import { deepStrictEqual, ok } from "node:assert"
import { readFileSync, writeFileSync } from "node:fs"
import { appendFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin"
import { Model } from "@opencode/schema/model"
import { Provider } from "@opencode/schema/provider"
import { Schema } from "effect"

const id = "fixture.model-context.d106"
const definition = Rpc.define({
  id,
  methods: {
    missing: { input: {}, output: {} },
    image: { input: {}, output: {} },
    video: { input: {}, output: {} },
    decision: { input: {}, output: {} },
  },
  events: {},
})
const url = new URL("./d106-provider.ts", import.meta.url).href
const providerID = Provider.ID.make("p")
const other = Provider.ID.make("q")
const model = { providerID, id: Model.ID.make("c") }
const models = [
  { ...Model.Info.default(providerID, model.id), name: "Chat", type: "chat", time: { released: 10 } },
  { ...Model.Info.default(providerID, Model.ID.make("i")), name: "Image", type: "image", time: { released: 20 } },
  { ...Model.Info.default(providerID, Model.ID.make("video")), name: "Video", type: "video" },
  { ...Model.Info.default(providerID, Model.ID.make("decision")), name: "Decision", type: "decision" },
]

export default Plugin.define({
  id,
  async setup(ctx) {
    const directory = ctx.location.directory
    const journal = `${directory}/d106-journal`
    function stage(name: string) {
      writeFileSync(`${directory}/d106-stage`, name)
    }
    stage("catalog")
    const info = Schema.decodeUnknownSync(Provider.Info)({
      id: providerID, name: "P", activation: "enabled", package: `aisdk:${url}`,
      headers: { "x-journal": journal },
    })
    await ctx.provider.transform((editor) => {
      editor.list().forEach((entry) => editor.remove(entry.provider.id))
      editor.add({ info: structuredClone(info), models: structuredClone(models) })
      editor.add({
        info: Schema.decodeUnknownSync(Provider.Info)({ ...info, id: other, name: "Q" }),
        models: [{ ...Model.Info.default(other, Model.ID.make("m")), name: "Q image", type: "image" }],
      })
    })
    const extra = await ctx.model.transform((editor) => {
      editor.update(providerID, model.id, (item) => { item.name = "Renamed" })
    })
    writeFileSync(journal, "")
    const expected: { modelId: string, prompt: string }[] = []
    function checkJournal() {
      const lines = readFileSync(journal, "utf8").trimEnd()
      const records = lines ? lines.split("\n").map((line) => JSON.parse(line)) : []
      deepStrictEqual(records, expected)
    }
    async function check(id: "m" | "i" | "video" | "decision", prompt: string, text: string) {
      stage(`${id} catalog`)
      const chat = await ctx.model.list()
      const image = await ctx.model.list({ types: ["image"] })
      deepStrictEqual(chat.data.map((item) => [item.providerID, item.id, item.name]), [
        ["p", "c", id === "m" ? "Renamed" : "Chat"],
      ])
      deepStrictEqual(image.data.map((item) => [item.providerID, item.id, item.type]).sort(), [
        ["p", "i", "image"],
        ["q", "m", "image"],
      ])
      for (const type of ["video", "decision"]) {
        const list = await ctx.model.list({ types: [type] })
        deepStrictEqual(list.data.map((item) => [item.providerID, item.id, item.type]), [["p", type, type]])
      }
      stage(`${id} before rejection`)
      checkJournal()
      const error: unknown = await ctx.experimental.generate.text({
        prompt: "hello", model: { providerID, id: Model.ID.make(id) },
      }).then(() => undefined, (reason: unknown) => reason)
      stage(`${id} rejection`)
      ok(error && typeof error === "object")
      const fields = {
        _tag: "_tag" in error ? error._tag : undefined,
        providerID: "providerID" in error ? error.providerID : undefined,
        modelID: "modelID" in error ? error.modelID : undefined,
        message: "message" in error ? error.message : undefined,
        ...(id !== "m" ? { capability: "capability" in error ? error.capability : undefined } : {}),
      }
      const summary = Object.entries(fields).map(([key, value]) =>
        `${key}=${typeof value === "string" ? value.split("\n")[0]?.slice(0, 100) : typeof value}`,
      ).join(" ")
      stage(`${id} rejection ${summary}`)
      deepStrictEqual(fields, id === "m" ? {
        _tag: "Generate.ModelNotFoundError", providerID: "p", modelID: "m", message: "Model not found: p/m",
      } : {
        _tag: "Generate.UnsupportedModelError", providerID: "p", modelID: id, capability: "chat",
        message: `p/${id} is a ${id === "i" ? "image" : id} model, not a chat model`,
      })
      stage(`${id} rejected journal`)
      checkJournal()
      stage(`${id} recovery`)
      const result = await ctx.experimental.generate.text({ prompt, model })
      expected.push({ modelId: "c", prompt })
      stage(`${id} recovery journal`)
      checkJournal()
      stage(`${id} recovery result`)
      deepStrictEqual(result, { text })
      return result
    }
    stage("register rpc")
    await ctx.rpc.register(definition, {
      missing: () => check("m", "hello", "world"),
      image: async () => {
        stage("dispose twice")
        await extra.dispose()
        await extra.dispose()
        return check("i", "after-image", "c|after-image")
      },
      video: () => check("video", "after-video", "c|after-video"),
      decision: () => check("decision", "after-decision", "c|after-decision"),
    })
    return async () => {
      await appendFile(`${directory}/d106-marker`, "finalized\n")
    }
  },
})
