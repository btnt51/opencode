import { deepStrictEqual, ok, strictEqual } from "node:assert"
import { appendFile } from "node:fs/promises"
import { isDeepStrictEqual } from "node:util"
import { Plugin, Rpc } from "@opencode/plugin"
import { Model } from "@opencode/schema/model"
import { Provider } from "@opencode/schema/provider"
import { Schema } from "effect"

const id = "fixture.model-context.d86.healthy"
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
    const initial = await ctx.model.list()
    const initialImages = await ctx.model.list({ types: ["image"] })
    const initialDefault = await ctx.model.default()
    for (const result of [initial, initialImages, initialDefault]) {
      ok(Object.hasOwn(result, "data"))
      deepStrictEqual(result, { location, data: result.data })
    }
    const baseline = structuredClone(initial)
    const images = structuredClone(initialImages)
    const originalDefault = structuredClone(initialDefault)
    ok(Array.isArray(baseline.data))
    ok(Array.isArray(images.data))
    const x = Provider.ID.make("fixture-d86")
    const headers = { "x-fixture": "d86" }
    const info = Schema.decodeUnknownSync(Provider.Info)({
      id: x, name: "X", activation: "enabled", package: "fixture-d86", headers,
    })
    const z = { ...Model.Info.default(x, Model.ID.make("z")), name: "z", type: "chat", time: { released: 20 } }
    const i = { ...Model.Info.default(x, Model.ID.make("i")), name: "i", type: "image" }
    const d = { ...Model.Info.default(x, Model.ID.make("d")), name: "d", type: "chat", enabled: false }
    const y = Provider.ID.make("fixture-d86-unavailable")
    const hidden = Schema.decodeUnknownSync(Provider.Info)({
      id: y, name: "Y", activation: "auto", package: "", integrationID: "fixture-d86-unavailable",
    })
    const w = Provider.ID.make("fixture-d86-w")
    const other = Schema.decodeUnknownSync(Provider.Info)({ ...info, id: w, name: "W" })
    const wz = { ...Model.Info.default(w, z.id), name: "W-z", type: "chat", time: { released: 10 } }
    const f = { ...Model.Info.default(x, Model.ID.make("f")), name: "f", type: "chat", time: { released: 30 } }
    const models = [z, i, d, f]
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
    const expected = (model: Model.Info) => ({ ...model, package: "fixture-d86", headers })
    let calls = 0
    const cleanInputs: boolean[] = []
    let recovering = false
    const registration = await ctx.model.transform((editor) => {
      calls += 1
      const selected = editor.default.get()
      if (!recovering) {
        deepStrictEqual(editor.list(), [...models, wz])
        deepStrictEqual(selected, { providerID: w, modelID: wz.id })
        return
      }
      cleanInputs.push(isDeepStrictEqual(editor.list(), [...models, wz]) && selected === undefined)
      strictEqual(selected, undefined)
      strictEqual(editor.default.get(), undefined)
      strictEqual(editor.default.set(x, z.id), undefined)
      deepStrictEqual(editor.default.get(), { providerID: x, modelID: z.id })
      strictEqual(editor.default.set(x, z.id), undefined)
      deepStrictEqual(editor.default.get(), { providerID: x, modelID: z.id })
    })
    let chosen = wz
    let providerCalls: number | undefined
    async function read() {
      const beforeList = calls
      const chat = await ctx.model.list()
      const afterList = calls
      providerCalls ??= records.length
      strictEqual(records.length, providerCalls)
      const image = await ctx.model.list({ types: ["image"] })
      const afterImage = calls
      const result = await ctx.model.default()
      const afterDefault = calls
      strictEqual(records.length, providerCalls)
      return {
        beforeList, afterList, afterImage, afterDefault,
        cleanInputs: [...cleanInputs],
        sourceMatches: records.length > 0 && records.every((record) => isDeepStrictEqual(record, source)),
        baselineMatches: isDeepStrictEqual(baseline.location, location) && isDeepStrictEqual(images.location, location),
        chat: chat.data.map((item) => item.name),
        image: image.data.map((item) => item.name),
        chatMatches: isDeepStrictEqual(chat, { location, data: [f, z, wz].map(expected) }),
        chosen: result.data?.name,
        defaultMatches: isDeepStrictEqual(result, { location, data: expected(chosen) }),
        imageMatches: isDeepStrictEqual(image, { location, data: [{ ...i, package: "fixture-d86", headers }] }),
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
        chosen = z
        return { before, after, isUndefined: result === undefined, ...await read() }
      },
      status: async () => {
        const plugins = await ctx.plugin.list()
        const state = plugins.data.find((plugin) => plugin.id === "fixture.model-context.d86.broken")?.state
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
        const count = calls
        await registration.dispose()
        chosen = f
        const restored = await read()
        strictEqual(restored.defaultMatches, true)
        strictEqual(restored.chatMatches, true)
        strictEqual(restored.imageMatches, true)
        strictEqual(restored.sourceMatches, true)
        strictEqual(calls, count)
        deepStrictEqual(cleanInputs, [true, true, true])
        await providers.dispose()
        deepStrictEqual(await ctx.model.default(), originalDefault)
        deepStrictEqual(await ctx.model.list(), baseline)
        deepStrictEqual(await ctx.model.list({ types: ["image"] }), images)
        strictEqual(calls, count)
        strictEqual(records.length, providerCalls)
        deepStrictEqual(cleanInputs, [true, true, true])
        for (const record of records) deepStrictEqual(record, source)
        return location
      },
    })
    return async () => {
      await appendFile(`${location.directory}/d86-healthy-marker`, "finalized\n")
    }
  },
})
