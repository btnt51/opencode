import { deepStrictEqual } from "node:assert"
import { readFileSync, writeFileSync } from "node:fs"
import { appendFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin"
import { Model } from "@opencode/schema/model"
import { Provider } from "@opencode/schema/provider"
import { Schema } from "effect"

const id = "fixture.model-context.d113"
const definition = Rpc.define({
  id,
  methods: {
    mapped: { input: {}, output: {} },
    restored: { input: {}, output: {} },
    single: { input: {}, output: {} },
    pair: { input: {}, output: {} },
    collision: { input: {}, output: {} },
    state: { input: {}, output: {} },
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
      writeFileSync(`${directory}/d113-stage`, name)
    }
    stage("fixture")
    const [baseURL, data, second] = Schema.decodeUnknownSync(Schema.Tuple([Schema.String, Schema.String, Schema.String]))(
      readFileSync(`${directory}/d113-input`, "utf8").split("\n"),
    )
    stage("provider")
    const info = Schema.decodeUnknownSync(Provider.Info)({
      id: providerID,
      name: "P",
      activation: "enabled",
      package: "@opencode/ai/providers/openrouter/decisions",
      settings: { baseURL, apiKey: "fixture", accessToken: "fixture-access", authToken: "fixture-auth", seed: 42 },
    })
    await ctx.provider.transform((editor) => {
      editor.list().forEach((entry) => editor.remove(entry.provider.id))
      editor.add({
        info: structuredClone(info),
        models: [
          { ...Model.Info.default(providerID, model.id), name: "Original", type: "decision" },
          ...(["assets", "state"] as const).map((mediaInput) => ({
            ...Model.Info.default(providerID, Model.ID.make(mediaInput)),
            name: mediaInput,
            type: "decision" as const,
            compatibility: { mediaInput },
          })),
        ],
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
      const list = await ctx.model.list({ types: ["decision"] })
      deepStrictEqual(list.data.map((item) => [item.providerID, item.id, item.name]).sort(), [
        ["p", "assets", "assets"], ["p", "m", name], ["p", "state", "state"],
      ])
    }
    const first = { type: "file", data, mime: "image/png", name: "a.png" } as const
    const next = { ...first, data: second, name: "b.png" }
    const check = { type: "text", text: "check" } as const
    const assets = { providerID, id: Model.ID.make("assets") }
    type Request = Parameters<typeof ctx.experimental.generate.decisions>[0]
    async function decide(text: string, input: Request["input"], selected = model) {
      stage(`${text} request`)
      const result = await ctx.experimental.generate.decisions({
        model: selected,
        input,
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
          { name: "skip", type: "predicate", instructions: text === "collision" ? "check <image-3>" : "Skip" },
        ],
      })
      stage(`${text} result`)
      const expected: unknown = JSON.parse(readFileSync(`${directory}/d113-${text}.json`, "utf8"))
      deepStrictEqual(result, expected)
      return result
    }
    stage("register rpc")
    await ctx.rpc.register(definition, {
      mapped: async () => {
        await catalog("Renamed")
        return decide("check", [check, { type: "json", value: { id: 7 } }, first])
      },
      restored: async () => {
        stage("dispose twice")
        await registration.dispose()
        await registration.dispose()
        await catalog("Original")
        return decide("repeat", [{ type: "text", text: "repeat" }, { type: "json", value: { id: 7 } }, first])
      },
      single: () => decide("single", [check, first], assets),
      pair: () => decide("pair", [check, first, next], assets),
      collision: () => decide("collision", [
        { type: "text", text: "keep <image-1>" },
        { type: "json", value: { nested: ["<image-2>"] } },
        first,
        next,
      ], assets),
      state: () => decide("state", [
        check,
        { type: "file", mime: "application/x-fixture", name: "a.bin", data },
        { type: "file", mime: "audio/constructor", data: "YWJj" },
        { type: "file", mime: "audio/x-wav", data: "YWJj" },
      ], { providerID, id: Model.ID.make("state") }),
    })
    return async () => {
      await appendFile(`${directory}/d113-marker`, "finalized\n")
    }
  },
})
