import { deepStrictEqual, ok, strictEqual } from "node:assert"
import { existsSync, readFileSync, writeFileSync } from "node:fs"
import { appendFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin/effect"
import { Model } from "@opencode/schema/model"
import { Provider } from "@opencode/schema/provider"
import { Effect, Schema, Scope } from "effect"
import { language } from "./d99-provider"

const id = "fixture.model-context.d99"
const definition = Rpc.define({
  id,
  methods: {
    scope: { input: Schema.Unknown, output: Schema.Array(Schema.String) },
  },
  events: {},
})
const url = new URL("./d99-provider.ts", import.meta.url).href
const providerID = Provider.ID.make("p")
const model = { providerID, id: Model.ID.make("m") }
const chat = { ...Model.Info.default(providerID, model.id), name: "D99", type: "chat" }
const info = Schema.decodeUnknownSync(Provider.Info)

export default Plugin.define({
  id,
  effect: (ctx) => Effect.gen(function* () {
    const directory = ctx.location.directory
    function stage(name: string) {
      writeFileSync(`${directory}/d99-stage`, name)
    }
    let request = "first"
    stage("catalog")
    yield* ctx.provider.transform((editor) => {
      editor.list().forEach((entry) => editor.remove(entry.provider.id))
      editor.add({
        info: info({
          id: providerID, name: "P", activation: "enabled", package: `aisdk:${url}`,
          settings: { apiKey: "fixture-d99" }, headers: { "x-fixture": request },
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
      strictEqual(fields.get("apiKey"), "fixture-d99")
      strictEqual(fields.get("headers")?.["x-fixture"], request)
      ok(fields.has("body"))
      strictEqual(typeof fields.get("fetch"), "function")
    }
    const marker = `${directory}/d99-marker`
    const scoped = `${directory}/d99-scope-marker`
    yield* Effect.addFinalizer(() => Effect.promise(() => appendFile(marker, "finalized\n")))
    const outer = yield* Effect.scope
    const register = (label: string, filter?: { providerID: typeof providerID }) => Effect.gen(function* () {
      stage(`register sdk ${label}`)
      const sdk = yield* ctx.aisdk.hook("sdk", (input) => Effect.gen(function* () {
        stage(`sdk ${label} input`)
        calls.push(`sdk ${label}`)
        check(input.model, input.options)
        strictEqual(input.package, url)
        const previous = input.sdk
        yield* Effect.sleep("5 millis")
        input.sdk = {
          ...previous,
          languageModel(modelId: string) {
            return language(modelId, previous.languageModel(modelId).provider + label)
          },
        }
        calls.push(`sdk ${label} done`)
      }), filter)
      stage(`register language ${label}`)
      const lang = yield* ctx.aisdk.hook("language", (input) => Effect.gen(function* () {
        stage(`language ${label} input`)
        calls.push(`language ${label}`)
        check(input.model, input.options)
        const initial = input.sdk.languageModel(model.id)
        const prior = input.language ?? initial
        yield* Effect.sleep("5 millis")
        input.language = language(model.id, prior.provider + label.toLowerCase())
        calls.push(`language ${label} done`)
      }), filter)
      return Effect.gen(function* () {
        stage(`dispose sdk ${label}`)
        yield* sdk.dispose
        stage(`dispose language ${label}`)
        yield* lang.dispose
      })
    })
    const a = yield* register("A", { providerID })
    const other = yield* register("X", { providerID: Provider.ID.make("other") })
    stage("register rpc")
    yield* ctx.rpc.register(definition, {
      scope: () => Effect.gen(function* () {
        const records: string[] = []
        const generate = (prompt: string, order: string, text: string) => Effect.gen(function* () {
          request = prompt
          stage(`${prompt} reload`)
          yield* ctx.provider.reload()
          stage(`${prompt} generate`)
          const result = yield* ctx.generate.text(prompt === "second" ? { prompt } : { prompt, model })
          stage(`${prompt} callback order`)
          deepStrictEqual(calls, ["sdk", "language"].flatMap((event) =>
            [...order].flatMap((label) => [`${event} ${label}`, `${event} ${label} done`]),
          ))
          stage(`${prompt} generation result`)
          deepStrictEqual(result, { text })
          records.push(result.text)
          calls.length = 0
          strictEqual(existsSync(marker), false)
        })
        const registrations = yield* Effect.scoped(Effect.gen(function* () {
          yield* Effect.addFinalizer(() => Effect.promise(() => appendFile(scoped, "finalized\n")))
          const b = yield* register("B")
          const c = yield* register("C", { providerID }).pipe(Effect.provideService(Scope.Scope, outer))
          yield* generate("first", "ABC", "first|pABCabc")
          strictEqual(existsSync(scoped), false)
          return { b, c }
        }))
        stage("scope closed")
        strictEqual(readFileSync(scoped, "utf8"), "finalized\n")
        strictEqual(existsSync(marker), false)
        yield* generate("second", "AC", "second|pACac")
        yield* registrations.b
        yield* registrations.b
        yield* generate("repeat", "AC", "repeat|pACac")
        yield* registrations.c
        yield* registrations.c
        yield* generate("single", "A", "single|pAa")
        yield* a
        yield* a
        yield* other
        yield* generate("hello", "", "world")
        strictEqual(readFileSync(scoped, "utf8"), "finalized\n")
        return records
      }).pipe(Effect.orDie),
    })
  }).pipe(Effect.orDie),
})
