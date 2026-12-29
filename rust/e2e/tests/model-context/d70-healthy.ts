import { deepStrictEqual, ok } from "node:assert"
import { appendFile } from "node:fs/promises"
import { isDeepStrictEqual } from "node:util"
import { Plugin, Rpc } from "@opencode/plugin"
import { Model } from "@opencode/schema/model"
import { Provider } from "@opencode/schema/provider"
import { Schema } from "effect"

const id = "fixture.model-context.d70.healthy"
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
    const baseline = structuredClone(await ctx.model.list())
    const images = structuredClone(await ctx.model.list({ types: ["image"] }))
    const x = Provider.ID.make("zz-x")
    const w = Provider.ID.make("aa-w")
    const headers = { "x-fixture": "d70" }
    const info = Schema.decodeUnknownSync(Provider.Info)({
      id: x, name: "X", activation: "enabled", package: "fixture-d70", headers,
    })
    const z = { ...Model.Info.default(x, Model.ID.make("z")), name: "z", type: "chat", time: { released: 20 } }
    const i = { ...Model.Info.default(x, Model.ID.make("i")), name: "i", type: "image" }
    const d = { ...Model.Info.default(x, Model.ID.make("d")), name: "d", type: "chat", enabled: false }
    const y = Provider.ID.make("fixture-d70-unavailable")
    const hidden = Schema.decodeUnknownSync(Provider.Info)({
      id: y, name: "Y", activation: "auto", package: "", integrationID: "fixture-d70-unavailable",
    })
    const other = Schema.decodeUnknownSync(Provider.Info)({ ...info, id: w, name: "W" })
    const apple = { ...Model.Info.default(w, Model.ID.make("a")), name: "a", type: "chat", time: { released: 10 } }
    const source = [
      { info, models: [z, i, d] },
      { info: other, models: [apple] },
      { info: hidden, models: [Model.Info.default(y, z.id)] },
    ]
    const records: (typeof source)[] = []
    await ctx.provider.transform((editor) => {
      editor.list().forEach((record) => editor.remove(record.provider.id))
      const record = structuredClone(source)
      records.push(record)
      record.forEach((entry) => editor.add(entry))
      ok(editor.get(y)?.models.has(z.id))
    })
    let calls = 0
    await ctx.model.transform((editor) => {
      calls += 1
      deepStrictEqual(editor.list().slice(1), [i, d, apple])
      editor.update(x, z.id, (item) => {
        item.name += "-healthy"
      })
    })
    let name = "B-healthy"
    async function read() {
      const beforeList = calls
      const chat = await ctx.model.list()
      const afterList = calls
      const image = await ctx.model.list({ types: ["image"] })
      const afterImage = calls
      return {
        beforeList, afterList, afterImage,
        sourceMatches: records.length > 0 && records.every((record) => isDeepStrictEqual(record, source)),
        baselineMatches: isDeepStrictEqual(baseline.location, location) && isDeepStrictEqual(images.location, location),
        chat: chat.data.map((item) => item.name),
        image: image.data.map((item) => item.name),
        chatMatches: isDeepStrictEqual(chat, {
          location, data: [
            { ...z, name, package: "fixture-d70", headers },
            { ...apple, package: "fixture-d70", headers },
          ],
        }),
        imageMatches: isDeepStrictEqual(image, { location, data: [{ ...i, package: "fixture-d70", headers }] }),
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
        const state = plugins.data.find((plugin) => plugin.id === "fixture.model-context.d70.broken")?.state
        return {
          status: state?.status ?? "",
          modelTransform: state?.status === "failed" && (state.error ?? "").includes("model.transform"),
        }
      },
    })
    return async () => {
      await appendFile(`${location.directory}/d70-healthy-marker`, "finalized\n")
    }
  },
})
