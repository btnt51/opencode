import { deepStrictEqual, ok, strictEqual } from "node:assert"
import { readFileSync, writeFileSync } from "node:fs"
import { appendFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin"
import { Model } from "@opencode/schema/model"
import { Provider } from "@opencode/schema/provider"
import { Schema } from "effect"
import { trackedLanguage } from "./d98-provider"

const id = "fixture.model-context.d98"
const definition = Rpc.define({
  id,
  methods: {
    sdk: { input: {}, output: {} },
    language: { input: {}, output: {} },
    baseline: { input: {}, output: {} },
  },
  events: {},
})
const url = new URL("./d98-provider.ts", import.meta.url).href
const providerID = Provider.ID.make("p")
const model = { providerID, id: Model.ID.make("m") }
const chat = { ...Model.Info.default(providerID, model.id), name: "D98", type: "chat" }
const info = Schema.decodeUnknownSync(Provider.Info)

export default Plugin.define({
  id,
  async setup(ctx) {
    const directory = ctx.location.directory
    function stage(name: string) {
      writeFileSync(`${directory}/d98-stage`, name)
    }
    const journal = `${directory}/d98-journal`
    writeFileSync(journal, "")
    const expected: { modelId: string, prompt: string }[] = []
    function checkJournal() {
      const lines = readFileSync(journal, "utf8").trimEnd()
      const records = lines ? lines.split("\n").map((line) => JSON.parse(line)) : []
      deepStrictEqual(records, expected)
    }
    let request = "first"
    stage("catalog")
    await ctx.provider.transform((editor) => {
      editor.list().forEach((entry) => editor.remove(entry.provider.id))
      editor.add({
        info: info({
          id: providerID, name: "P", activation: "enabled", package: `aisdk:${url}`,
          settings: { apiKey: "fixture-d98" }, headers: { "x-fixture": request, "x-journal": journal },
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
      strictEqual(fields.get("apiKey"), "fixture-d98")
      strictEqual(fields.get("headers")?.["x-fixture"], request)
      ok(fields.has("body"))
      strictEqual(typeof fields.get("fetch"), "function")
    }
    async function scenario(event: "sdk" | "language") {
      async function register(label: string, filter?: { providerID: typeof providerID }) {
        stage(`register ${event} ${label}`)
        async function visit(item: Model.Info, options: object) {
          stage(`${event} ${label} input`)
          calls.push(label)
          check(item, options)
          await new Promise((resolve) => setTimeout(resolve, 5))
          if (label === "B") throw new Error("boom")
        }
        if (event === "sdk") {
          return ctx.aisdk.hook("sdk", async (input) => {
            strictEqual(input.package, url)
            await visit(input.model, input.options)
            const previous = input.sdk
            input.sdk = {
              ...previous,
              languageModel(modelId: string) {
                return trackedLanguage(modelId, previous.languageModel(modelId).provider + label, journal)
              },
            }
          }, filter)
        }
        return ctx.aisdk.hook("language", async (input) => {
          await visit(input.model, input.options)
          const prior = input.language ?? input.sdk.languageModel(model.id)
          input.language = trackedLanguage(model.id, prior.provider + label, journal)
        }, filter)
      }
      const observed: string[] = []
      const observer = event === "sdk" ? await ctx.aisdk.hook("language", () => {
        observed.push(request)
      }) : undefined
      const a = await register("A", { providerID })
      const other = await register("X", { providerID: Provider.ID.make("other") })
      const b = await register("B")
      const c = await register("C", { providerID })
      request = `${event}-failure`
      stage("reload failure case")
      await ctx.provider.reload()
      stage("generate failure case")
      const error: unknown = await ctx.generate.text({ prompt: request, model }).then(
        () => undefined,
        (reason: unknown) => reason,
      )
      stage("expected rejection")
      ok(error && typeof error === "object")
      const fields = {
        _tag: "_tag" in error ? error._tag : undefined,
        field: "field" in error ? error.field : undefined,
        message: "message" in error ? error.message : undefined,
      }
      const summary = Object.entries(fields).map(([key, value]) =>
        `${key}=${typeof value === "string" ? value.split("\n")[0]?.slice(0, 100) : typeof value}`,
      ).join(" ")
      stage(`rejection ${summary}`)
      deepStrictEqual(fields, {
        _tag: "Generate.InvalidRequestError",
        field: "model",
        message: "Cannot initialize p/m: boom",
      })
      stage("failure order")
      const failed = calls.splice(0).join("")
      strictEqual(failed, "AB")
      stage("no generation on rejection")
      deepStrictEqual(observed, [])
      checkJournal()
      stage("dispose B twice")
      await b.dispose()
      await b.dispose()
      request = `${event}-recovery`
      stage("reload recovery")
      await ctx.provider.reload()
      stage("generate recovery")
      const result = await ctx.generate.text({ prompt: request, model })
      stage("recovery order")
      const recovered = calls.splice(0).join("")
      strictEqual(recovered, "AC")
      stage("recovery journal")
      deepStrictEqual(observed, event === "sdk" ? [request] : [])
      expected.push({ modelId: "m", prompt: request })
      checkJournal()
      stage("recovery result")
      deepStrictEqual(result, { text: `${request}|pAC` })
      stage("dispose remaining")
      await a.dispose()
      await c.dispose()
      await other.dispose()
      await observer?.dispose()
      return `${failed}-${recovered}`
    }
    stage("register rpc")
    await ctx.rpc.register(definition, {
      sdk: () => scenario("sdk"),
      language: () => scenario("language"),
      baseline: async () => {
        request = "hello"
        stage("baseline")
        await ctx.provider.reload()
        const result = await ctx.generate.text({ prompt: request, model })
        deepStrictEqual(result, { text: "world" })
        deepStrictEqual(calls, [])
        expected.push({ modelId: "m", prompt: "hello" })
        checkJournal()
        return result.text
      },
    })
    return async () => {
      await appendFile(`${directory}/d98-marker`, "finalized\n")
    }
  },
})
