import { appendFile } from "node:fs/promises"
import { isDeepStrictEqual } from "node:util"
import { Plugin, Rpc } from "@opencode/plugin"
import { Model } from "@opencode/schema/model"
import { Provider } from "@opencode/schema/provider"
import { Schema } from "effect"

const id = "fixture.model-context.d54.healthy"
const definition = Rpc.define({
  id,
  methods: {
    ping: { input: {}, output: {} },
    reload: { input: {}, output: {} },
    read: { input: {}, output: {} },
    status: { input: {}, output: {} },
  },
  events: {},
})

export default Plugin.define({
  id,
  async setup(ctx) {
    const location = { directory: ctx.location.directory }
    const providerID = Provider.ID.make("fixture-d54")
    const headers = { "x-fixture": "d54" }
    const provider = Schema.decodeUnknownSync(Provider.Info)({
      id: providerID, name: "D54", activation: "enabled", package: "fixture-d54", headers,
    })
    const z = { ...Model.Info.default(providerID, Model.ID.make("z")), name: "z", type: "chat" }
    const i = { ...Model.Info.default(providerID, Model.ID.make("i")), name: "i", type: "image" }
    await ctx.provider.transform((editor) => {
      editor.list().forEach((record) => editor.remove(record.provider.id))
      editor.add({ info: structuredClone(provider), models: structuredClone([z, i]) })
    })
    let calls = 0
    await ctx.model.transform((editor) => {
      calls += 1
      editor.update(providerID, z.id, (item) => {
        item.name += "-healthy"
      })
    })
    let name = "z-prior-healthy"
    async function read() {
      const beforeList = calls
      const chat = await ctx.model.list()
      const afterList = calls
      const image = await ctx.model.list({ types: ["image"] })
      const afterImage = calls
      return {
        beforeList, afterList, afterImage,
        chat: chat.data.map((item) => item.name),
        image: image.data.map((item) => item.name),
        chatMatches: isDeepStrictEqual(chat, { location, data: [{ ...z, name, package: "fixture-d54", headers }] }),
        imageMatches: isDeepStrictEqual(image, { location, data: [{ ...i, package: "fixture-d54", headers }] }),
      }
    }
    await ctx.rpc.register(definition, {
      ping: async () => calls,
      read,
      reload: async () => {
        const before = calls
        const result = await ctx.model.reload()
        const after = calls
        name = "z-healthy"
        return { before, after, isUndefined: result === undefined, ...await read() }
      },
      status: async () => {
        const plugins = await ctx.plugin.list()
        const state = plugins.data.find((plugin) => plugin.id === "fixture.model-context.d54.broken")?.state
        return {
          status: state?.status ?? "",
          modelTransform: state?.status === "failed" && (state.error ?? "").includes("model.transform"),
        }
      },
    })
    return async () => {
      await appendFile(`${location.directory}/d54-healthy-marker`, "finalized\n")
    }
  },
})
