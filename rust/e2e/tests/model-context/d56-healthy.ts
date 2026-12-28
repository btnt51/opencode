import { appendFile } from "node:fs/promises"
import { isDeepStrictEqual } from "node:util"
import { Plugin, Rpc } from "@opencode/plugin/effect"
import { Model } from "@opencode/schema/model"
import { Provider } from "@opencode/schema/provider"
import { Effect, Schema } from "effect"

const id = "fixture.model-context.d56.healthy"
const fields = {
  beforeList: Schema.Number, afterList: Schema.Number, afterImage: Schema.Number,
  chat: Schema.Array(Schema.String), image: Schema.Array(Schema.String),
  chatMatches: Schema.Boolean, imageMatches: Schema.Boolean,
}
const definition = Rpc.define({
  id,
  methods: {
    ping: { input: Schema.Unknown, output: Schema.Number },
    reload: {
      input: Schema.Unknown,
      output: Schema.Struct({ ...fields, before: Schema.Number, after: Schema.Number, isUndefined: Schema.Boolean }),
    },
    read: { input: Schema.Unknown, output: Schema.Struct(fields) },
    status: {
      input: Schema.Unknown,
      output: Schema.Struct({ status: Schema.String, modelTransform: Schema.Boolean }),
    },
  },
  events: {},
})

export default Plugin.define({
  id,
  effect: (ctx) => Effect.gen(function* () {
    const location = ctx.location
    const marker = `${location.directory}/d56-healthy-marker`
    yield* Effect.addFinalizer(() => Effect.promise(() => appendFile(marker, "finalized\n")))
    const providerID = Provider.ID.make("fixture-d56")
    const headers = { "x-fixture": "d56" }
    const provider = Schema.decodeUnknownSync(Provider.Info)({
      id: providerID, name: "D56", activation: "enabled", package: "fixture-d56", headers,
    })
    const z = { ...Model.Info.default(providerID, Model.ID.make("z")), name: "z", type: "chat" }
    const i = { ...Model.Info.default(providerID, Model.ID.make("i")), name: "i", type: "image" }
    yield* ctx.provider.transform((editor) => {
      editor.list().forEach((record) => editor.remove(record.provider.id))
      editor.add({ info: structuredClone(provider), models: structuredClone([z, i]) })
    })
    let calls = 0
    yield* ctx.model.transform((editor) => {
      calls += 1
      editor.update(providerID, z.id, (item) => {
        item.name += "-healthy"
      })
    })
    let name = "z-prior-healthy"
    const inherited = { package: "fixture-d56", headers, compatibility: undefined, settings: undefined, body: undefined }
    const read = () => Effect.gen(function* () {
      const beforeList = calls
      const chat = yield* ctx.model.list()
      const afterList = calls
      const image = yield* ctx.model.list({ types: ["image"] })
      const afterImage = calls
      return {
        beforeList, afterList, afterImage,
        chat: chat.data.map((item) => item.name),
        image: image.data.map((item) => item.name),
        chatMatches: isDeepStrictEqual(chat, { location, data: [{ ...z, name, ...inherited }] }),
        imageMatches: isDeepStrictEqual(image, { location, data: [{ ...i, ...inherited }] }),
      }
    }).pipe(Effect.orDie)
    yield* ctx.rpc.register(definition, {
      ping: () => Effect.sync(() => calls),
      read,
      reload: () => Effect.gen(function* () {
        const before = calls
        const result = yield* ctx.model.reload()
        const after = calls
        name = "z-healthy"
        return { before, after, isUndefined: result === undefined, ...(yield* read()) }
      }).pipe(Effect.orDie),
      status: () => Effect.gen(function* () {
        const plugins = yield* ctx.plugin.list()
        const state = plugins.data.find((plugin) => plugin.id === "fixture.model-context.d56.broken")?.state
        return {
          status: state?.status ?? "",
          modelTransform: state?.status === "failed" && (state.error ?? "").includes("model.transform"),
        }
      }).pipe(Effect.orDie),
    })
  }).pipe(Effect.orDie),
})
