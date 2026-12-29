import { deepStrictEqual, ok, strictEqual } from "node:assert"
import { writeFileSync } from "node:fs"
import { appendFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin"
import { Model } from "@opencode/schema/model"
import { Provider } from "@opencode/schema/provider"
import { Schema } from "effect"
import { language } from "./d97-provider"

const id = "fixture.model-context.d97"
const definition = Rpc.define({
  id,
  methods: {
    matrix: { input: {}, output: {} },
    disposeB: { input: {}, output: {} },
    disposeAll: { input: {}, output: {} },
  },
  events: {},
})
const url = new URL("./d97-provider.ts", import.meta.url).href
const providerID = Provider.ID.make("p")
const model = { providerID, id: Model.ID.make("m") }
const chat = { ...Model.Info.default(providerID, model.id), name: "D97", type: "chat" }
const info = Schema.decodeUnknownSync(Provider.Info)

export default Plugin.define({
  id,
  async setup(ctx) {
    const directory = ctx.location.directory
    function stage(name: string) {
      writeFileSync(`${directory}/d97-stage`, name)
    }
    let request = "first"
    stage("catalog")
    await ctx.provider.transform((editor) => {
      editor.list().forEach((entry) => editor.remove(entry.provider.id))
      editor.add({
        info: info({
          id: providerID, name: "P", activation: "enabled", package: `aisdk:${url}`,
          settings: { apiKey: "fixture-d97" }, headers: { "x-fixture": request },
        }),
        models: [structuredClone(chat)],
      })
    })
    const calls: string[] = []
    function check(item: Model.Info, options: object) {
      strictEqual(item.id, model.id)
      strictEqual(item.providerID, providerID)
      strictEqual(item.name, chat.name)
      strictEqual(item.type, "chat")
      const fields = new Map(Object.entries(options))
      strictEqual(fields.get("name"), providerID)
      strictEqual(fields.get("apiKey"), "fixture-d97")
      strictEqual(fields.get("headers")?.["x-fixture"], request)
      ok(fields.has("body"))
      strictEqual(typeof fields.get("fetch"), "function")
    }
    async function register(label: string, filter?: { providerID: typeof providerID }) {
      stage(`register sdk ${label}`)
      const sdk = await ctx.aisdk.hook("sdk", async (input) => {
        stage(`sdk ${label} input`)
        calls.push(`sdk ${label}`)
        check(input.model, input.options)
        strictEqual(input.package, url)
        const previous = input.sdk
        await new Promise((resolve) => setTimeout(resolve, 5))
        input.sdk = {
          ...previous,
          languageModel(modelId: string) {
            const prior = previous.languageModel(modelId)
            return language(modelId, prior.provider + label)
          },
        }
        calls.push(`sdk ${label} done`)
        stage(`sdk ${label} done`)
      }, filter)
      stage(`register language ${label}`)
      const lang = await ctx.aisdk.hook("language", async (input) => {
        stage(`language ${label} input`)
        calls.push(`language ${label}`)
        check(input.model, input.options)
        const initial = input.sdk.languageModel(model.id)
        strictEqual(initial.provider, request === "first" ? "pABC" : "pAC")
        const prior = input.language ?? initial
        await new Promise((resolve) => setTimeout(resolve, 5))
        input.language = language(model.id, prior.provider + label.toLowerCase())
        calls.push(`language ${label} done`)
        stage(`language ${label} done`)
      }, filter)
      return async () => {
        stage(`dispose sdk ${label}`)
        await sdk.dispose()
        stage(`dispose language ${label}`)
        await lang.dispose()
      }
    }
    const a = await register("A", { providerID })
    const other = await register("X", { providerID: Provider.ID.make("other") })
    const b = await register("B")
    const c = await register("C", { providerID })
    async function generate(prompt: string, order: string, text: string) {
      request = prompt
      stage("reload")
      await ctx.provider.reload()
      stage("generate")
      const result = await ctx.generate.text(prompt === "second" ? { prompt } : { prompt, model })
      stage("callback order")
      deepStrictEqual(calls, ["sdk", "language"].flatMap((event) =>
        [...order].flatMap((label) => [`${event} ${label}`, `${event} ${label} done`]),
      ))
      stage("generation result")
      deepStrictEqual(result, { text })
      calls.length = 0
      return order
    }
    stage("register rpc")
    await ctx.rpc.register(definition, {
      matrix: () => generate("first", "ABC", "first|pABCabc"),
      disposeB: async () => {
        await b()
        await b()
        return generate("second", "AC", "second|pACac")
      },
      disposeAll: async () => {
        await a()
        await c()
        await other()
        return generate("hello", "", "world")
      },
    })
    return async () => {
      await appendFile(`${directory}/d97-marker`, "finalized\n")
    }
  },
})
