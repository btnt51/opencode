import { deepStrictEqual, ok, strictEqual } from "node:assert"
import { appendFile } from "node:fs/promises"
import { isDeepStrictEqual } from "node:util"
import { Plugin, Rpc } from "@opencode/plugin"
import { Model } from "@opencode/schema/model"
import { Provider } from "@opencode/schema/provider"
import { Schema } from "effect"

const id = "fixture.model-context.d66.healthy"
const definition = Rpc.define({
  id,
  methods: {
    ping: { input: {}, output: {} },
    reload: { input: {}, output: {} },
    read: { input: {}, output: {} },
    status: { input: {}, output: {} },
    restore: { input: {}, output: {} },
  },
  events: {},
})

export default Plugin.define({
  id,
  async setup(ctx) {
    const location = { directory: ctx.location.directory }
    const baseline = structuredClone(await ctx.model.list())
    const images = structuredClone(await ctx.model.list({ types: ["image"] }))
    const x = Provider.ID.make("fixture-d66")
    const headers = { "x-fixture": "d66" }
    const info = Schema.decodeUnknownSync(Provider.Info)({
      id: x, name: "X", activation: "enabled", package: "fixture-d66", headers,
    })
    const z = { ...Model.Info.default(x, Model.ID.make("z")), name: "z", type: "chat", time: { released: 20 } }
    const i = { ...Model.Info.default(x, Model.ID.make("i")), name: "i", type: "image" }
    const d = { ...Model.Info.default(x, Model.ID.make("d")), name: "d", type: "chat", enabled: false }
    const y = Provider.ID.make("fixture-d66-unavailable")
    const hidden = Schema.decodeUnknownSync(Provider.Info)({
      id: y, name: "Y", activation: "auto", package: "", integrationID: "fixture-d66-unavailable",
    })
    const w = Provider.ID.make("fixture-d66-w")
    const other = Schema.decodeUnknownSync(Provider.Info)({ ...info, id: w, name: "W" })
    const wz = { ...Model.Info.default(w, z.id), name: "W-z", type: "chat", time: { released: 10 } }
    const models = [z, i, d]
    const source = [
      { info, models },
      { info: other, models: [wz] },
      { info: hidden, models: [Model.Info.default(y, z.id)] },
    ]
    const records: (typeof source)[] = []
    const providers = await ctx.provider.transform((editor) => {
      editor.list().forEach((record) => editor.remove(record.provider.id))
      const record = structuredClone(source)
      records.push(record)
      record.forEach((entry) => editor.add(entry))
      ok(editor.get(y)?.models.has(z.id))
    })
    let calls = 0
    const cleanInputs: boolean[] = []
    let recovering = false
    const registration = await ctx.model.transform((editor) => {
      calls += 1
      if (recovering) cleanInputs.push(isDeepStrictEqual(editor.list(), [...models, wz]))
      deepStrictEqual(editor.get(x, i.id), i)
      deepStrictEqual(editor.get(x, d.id), d)
      deepStrictEqual(editor.get(w, z.id), wz)
      editor.update(x, z.id, (item) => {
        item.name += "-healthy"
      })
    })
    let name = "B-healthy"
    let providerCalls: number | undefined
    async function read() {
      const beforeList = calls
      const chat = await ctx.model.list()
      const afterList = calls
      providerCalls ??= records.length
      strictEqual(records.length, providerCalls)
      const image = await ctx.model.list({ types: ["image"] })
      const afterImage = calls
      strictEqual(records.length, providerCalls)
      return {
        beforeList, afterList, afterImage,
        cleanInputs: [...cleanInputs],
        sourceMatches: records.length > 0 && records.every((record) => isDeepStrictEqual(record, source)),
        baselineMatches: isDeepStrictEqual(baseline.location, location) && isDeepStrictEqual(images.location, location),
        chat: chat.data.map((item) => item.name),
        image: image.data.map((item) => item.name),
        chatMatches: isDeepStrictEqual(chat, {
          location, data: [
            { ...z, name, package: "fixture-d66", headers },
            { ...wz, package: "fixture-d66", headers },
          ],
        }),
        imageMatches: isDeepStrictEqual(image, { location, data: [{ ...i, package: "fixture-d66", headers }] }),
      }
    }
    await ctx.rpc.register(definition, {
      ping: async () => calls,
      read,
      reload: async () => {
        strictEqual(records.length, providerCalls)
        const before = calls
        recovering = true
        const result = await ctx.model.reload()
        strictEqual(records.length, providerCalls)
        const after = calls
        name = "z-healthy"
        return { before, after, isUndefined: result === undefined, ...await read() }
      },
      status: async () => {
        const plugins = await ctx.plugin.list()
        const state = plugins.data.find((plugin) => plugin.id === "fixture.model-context.d66.broken")?.state
        return {
          status: state?.status ?? "",
          error: state?.status === "failed" ? state.error : "",
          ref: state?.status === "failed" ? state.ref : "",
          healthy: plugins.data.find((plugin) => plugin.id === id)?.state.status,
        }
      },
      restore: async () => {
        strictEqual(records.length, providerCalls)
        deepStrictEqual(cleanInputs, [true, true, true])
        await registration.dispose()
        await providers.dispose()
        deepStrictEqual(await ctx.model.list(), baseline)
        deepStrictEqual(await ctx.model.list({ types: ["image"] }), images)
        return location
      },
    })
    return async () => {
      await appendFile(`${location.directory}/d66-healthy-marker`, "finalized\n")
    }
  },
})
