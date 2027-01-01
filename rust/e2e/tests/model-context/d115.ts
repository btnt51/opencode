import { deepStrictEqual, strictEqual } from "node:assert"
import { existsSync, readFileSync, writeFileSync } from "node:fs"
import { appendFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin/effect"
import { Model } from "@opencode/schema/model"
import { Provider } from "@opencode/schema/provider"
import { Effect, Schema } from "effect"

const id = "fixture.model-context.d115"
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
      writeFileSync(`${directory}/d115-stage`, name)
    }
    stage("fixture")
    const [baseURL, data] = Schema.decodeUnknownSync(Schema.Tuple([Schema.String, Schema.String]))(
      readFileSync(`${directory}/d115-input`, "utf8").split("\n"),
    )
    stage("provider")
    const info = Schema.decodeUnknownSync(Provider.Info)({
      id: providerID,
      name: "P",
      activation: "enabled",
      package: "@opencode/ai/providers/openrouter/decisions",
      settings: { baseURL, apiKey: "fixture" },
    })
    yield* ctx.provider.transform((editor) => {
      editor.list().forEach((entry) => editor.remove(entry.provider.id))
      editor.add({
        info: structuredClone(info),
        models: [{ ...Model.Info.default(providerID, model.id), name: "Original", type: "decision" }],
      })
    })
    const decide = (text: string) => Effect.gen(function* () {
      stage(`${text} request`)
      const result = yield* ctx.experimental.generate.decisions({
        model,
        input: [
          { type: "text", text },
          { type: "json", value: { id: 7 } },
          { type: "file", data, mime: "image/png", name: "a.png" },
        ],
        questions: [
          {
            name: "pick", type: "choice", instructions: "Choose",
            choices: [{ value: true, description: "yes" }, { value: "other" }],
          },
          {
            name: "rank", type: "score", instructions: "Rank",
            levels: [{ label: "low" }, { label: "high", description: "urgent" }],
          },
          { name: "ok", type: "predicate", instructions: "Allow", criteria: { true: "allowed", false: "denied" } },
          { name: "skip", type: "predicate", instructions: "Skip" },
        ],
      })
      stage(`${text} result`)
      const expected: unknown = JSON.parse(readFileSync(`${directory}/d115-${text}.json`, "utf8"))
      deepStrictEqual(result, expected)
      return result
    })
    const marker = `${directory}/d115-marker`
    const scoped = `${directory}/d115-scope-marker`
    yield* Effect.addFinalizer(() => Effect.promise(() => appendFile(marker, "finalized\n")))
    const catalog = (name: string) => Effect.gen(function* () {
      stage(`catalog ${name}`)
      const list = yield* ctx.model.list({ types: ["decision"] })
      deepStrictEqual(list.data.map((item) => [item.providerID, item.id, item.name]), [["p", "m", name]])
    })
    stage("register rpc")
    yield* ctx.rpc.register(definition, {
      scope: () => Effect.gen(function* () {
        const { registration, mapped } = yield* Effect.scoped(Effect.gen(function* () {
          yield* Effect.addFinalizer(() => Effect.promise(() => appendFile(scoped, "finalized\n")))
          stage("transform")
          const registration = yield* ctx.model.transform((editor) => {
            editor.update(providerID, model.id, (item) => {
              item.name = "Renamed"
              item.modelID = Model.ID.make("mapped")
            })
          })
          yield* catalog("Renamed")
          const mapped = yield* decide("check")
          strictEqual(existsSync(scoped), false)
          strictEqual(existsSync(marker), false)
          return { registration, mapped }
        }))
        stage("scope closed")
        strictEqual(readFileSync(scoped, "utf8"), "finalized\n")
        strictEqual(existsSync(marker), false)
        yield* catalog("Original")
        const restored = yield* decide("restored")
        stage("dispose twice")
        yield* registration.dispose
        yield* registration.dispose
        const repeat = yield* decide("repeat")
        strictEqual(readFileSync(scoped, "utf8"), "finalized\n")
        strictEqual(existsSync(marker), false)
        return [mapped, restored, repeat]
      }).pipe(Effect.orDie),
    })
  }).pipe(Effect.orDie),
})
