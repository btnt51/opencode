import { deepStrictEqual, ok, strictEqual } from "node:assert"
import { appendFile } from "node:fs/promises"
import { isDeepStrictEqual } from "node:util"
import { Plugin, Rpc } from "@opencode/plugin"
import { Model } from "@opencode/schema/model"
import { Provider } from "@opencode/schema/provider"
import { Schema } from "effect"

const id = "fixture.model-context.d74.healthy"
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
    const x = Provider.ID.make("zz-x")
    const headers = { "x-fixture": "d74" }
    const info = Schema.decodeUnknownSync(Provider.Info)({
      id: x, name: "X", activation: "enabled", package: "fixture-d74", headers,
    })
    const z = { ...Model.Info.default(x, Model.ID.make("z")), name: "z", type: "chat", time: { released: 20 } }
    const i = { ...Model.Info.default(x, Model.ID.make("i")), name: "i", type: "image" }
    const d = { ...Model.Info.default(x, Model.ID.make("d")), name: "d", type: "chat", enabled: false }
    const y = Provider.ID.make("mm-y")
    const hidden = Schema.decodeUnknownSync(Provider.Info)({ ...info, id: y, name: "Y" })
    const yz = { ...Model.Info.default(y, z.id), name: "Y-z", type: "chat" }
    const sourceConnection = { type: "env", name: "TEST_UNUSED" } as const
    const w = Provider.ID.make("aa-w")
    const other = Schema.decodeUnknownSync(Provider.Info)({ ...info, id: w, name: "W" })
    const wz = { ...Model.Info.default(w, z.id), name: "W-z", type: "chat", time: { released: 10 } }
    const models = [z, i, d]
    const source = [
      { info, models },
      { info: other, models: [wz] },
      { info: hidden, models: [yz], sourceConnection },
    ]
    const records: (typeof source)[] = []
    const providers = await ctx.provider.transform((editor) => {
      editor.list().forEach((record) => editor.remove(record.provider.id))
      const record = structuredClone(source)
      records.push(record)
      record.forEach((entry) => editor.add(entry))
      ok(editor.get(y)?.models.has(z.id))
    })
    const expectedProviders = source.map((entry) => ({
      provider: entry.info,
      models: new Map<string, Model.Info>(entry.models.map((model) => [model.id, model] as const)),
      sourceConnection: entry.sourceConnection,
    }))
    function checkProviders(editor: Parameters<Parameters<typeof ctx.model.transform>[0]>[0]) {
      const saved = [x, y, w].map((id) => {
        const expected = expectedProviders.find((entry) => entry.provider.id === id)
        ok(expected)
        const record = editor.provider.get(id)
        ok(record)
        deepStrictEqual(record, expected)
        deepStrictEqual([...record.models], [...expected.models])
        strictEqual(editor.provider.get(id), record)
        return {
          id, expected, record, provider: record.provider, models: record.models,
          connection: record.sourceConnection, pairs: [...record.models],
        }
      })
      strictEqual(editor.provider.get("unknown"), undefined)
      strictEqual(editor.provider.get("unknown"), undefined)
      strictEqual(new Set(saved.map((entry) => entry.models.get(z.id))).size, 3)
      function verify() {
        const entries = editor.provider.list()
        deepStrictEqual(entries, expectedProviders)
        for (const prior of saved) {
          const record = editor.provider.get(prior.id)
          ok(record)
          strictEqual(record, prior.record)
          strictEqual(entries.find((entry) => entry.provider.id === prior.id), record)
          strictEqual(record.provider, prior.provider)
          strictEqual(record.models, prior.models)
          strictEqual(record.sourceConnection, prior.connection)
          deepStrictEqual(record, prior.expected)
          deepStrictEqual([...record.models], [...prior.expected.models])
          for (const [key, model] of prior.pairs) strictEqual(record.models.get(key), model)
        }
        strictEqual(editor.get(y, z.id), undefined)
        deepStrictEqual(editor.list(y), [])
        deepStrictEqual(editor.list(), [...editor.list(x), ...editor.list(w)])
        for (const record of records) deepStrictEqual(record, source)
      }
      verify()
      return verify
    }
    let calls = 0
    const cleanInputs: boolean[] = []
    let recovering = false
    const registration = await ctx.model.transform((editor) => {
      calls += 1
      const verifyProviders = checkProviders(editor)
      if (recovering) cleanInputs.push(isDeepStrictEqual(editor.list(), [...models, wz]))
      deepStrictEqual(editor.get(x, i.id), i)
      deepStrictEqual(editor.get(x, d.id), d)
      deepStrictEqual(editor.get(w, z.id), wz)
      editor.update(x, z.id, (item) => {
        item.name += "-healthy"
      })
      verifyProviders()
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
            { ...z, name, package: "fixture-d74", headers },
            { ...wz, package: "fixture-d74", headers },
          ],
        }),
        imageMatches: isDeepStrictEqual(image, { location, data: [{ ...i, package: "fixture-d74", headers }] }),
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
        const state = plugins.data.find((plugin) => plugin.id === "fixture.model-context.d74.broken")?.state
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
        name = "z"
        const restored = await read()
        strictEqual(restored.chatMatches, true)
        strictEqual(restored.imageMatches, true)
        strictEqual(restored.sourceMatches, true)
        strictEqual(calls, count)
        deepStrictEqual(cleanInputs, [true, true, true])
        await providers.dispose()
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
      await appendFile(`${location.directory}/d74-healthy-marker`, "finalized\n")
    }
  },
})
