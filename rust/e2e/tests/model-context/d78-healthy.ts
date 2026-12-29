import { deepStrictEqual, notStrictEqual, ok, strictEqual } from "node:assert"
import { appendFile } from "node:fs/promises"
import { isDeepStrictEqual } from "node:util"
import { Plugin, Rpc } from "@opencode/plugin"
import { Model } from "@opencode/schema/model"
import { Provider } from "@opencode/schema/provider"
import { Schema } from "effect"

const id = "fixture.model-context.d78.healthy"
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
    const headers = { "x-fixture": "d78" }
    const info = Schema.decodeUnknownSync(Provider.Info)({
      id: x, name: "X", activation: "enabled", package: "fixture-d78", headers,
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
      const entries = editor.provider.list()
      deepStrictEqual(entries, expectedProviders)
      strictEqual(editor.provider.get("unknown"), undefined)
      strictEqual(editor.provider.get("unknown"), undefined)
      for (const [index, expected] of expectedProviders.entries()) {
        const record = editor.provider.get(expected.provider.id)
        ok(record)
        strictEqual(record, entries[index])
        strictEqual(editor.provider.get(expected.provider.id), record)
        deepStrictEqual(record, expected)
        deepStrictEqual([...record.models], [...expected.models])
      }
      const namesakes = entries.map((entry) => entry.models.get(z.id))
      strictEqual(new Set(namesakes).size, 3)
      const again = editor.provider.list()
      notStrictEqual(entries, again)
      deepStrictEqual(again, expectedProviders)
      entries.forEach((entry, index) => strictEqual(again[index], entry))
      strictEqual(editor.get(y, z.id), undefined)
      deepStrictEqual(editor.list(y), [])
      deepStrictEqual(editor.list(), [...editor.list(x), ...editor.list(w)])
      for (const record of records) deepStrictEqual(record, source)
      const saved = entries.map((entry) => ({
        record: entry,
        provider: entry.provider,
        connection: entry.sourceConnection,
        models: entry.models,
        pairs: [...entry.models],
      }))
      return () => {
        const after = editor.provider.list()
        notStrictEqual(entries, after)
        notStrictEqual(again, after)
        deepStrictEqual(entries, expectedProviders)
        deepStrictEqual(again, expectedProviders)
        deepStrictEqual(after, expectedProviders)
        saved.forEach((prior, index) => {
          const entry = after[index]
          ok(entry)
          strictEqual(entries[index], prior.record)
          strictEqual(again[index], prior.record)
          strictEqual(entry, prior.record)
          strictEqual(editor.provider.get(prior.provider.id), entry)
          strictEqual(entry.provider, prior.provider)
          strictEqual(entry.sourceConnection, prior.connection)
          strictEqual(entry.models, prior.models)
          deepStrictEqual([...entry.models], prior.pairs)
          for (const [key, model] of prior.pairs) strictEqual(entry.models.get(key), model)
        })
        for (const record of records) deepStrictEqual(record, source)
      }
    }
    let calls = 0
    const cleanInputs: boolean[] = []
    let recovering = false
    const registration = await ctx.model.transform((editor) => {
      calls += 1
      const verifyProviders = checkProviders(editor)
      if (recovering) cleanInputs.push(isDeepStrictEqual(editor.list(), [...models, wz]))
      deepStrictEqual(editor.list().slice(1), [i, d, wz])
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
            { ...z, name, package: "fixture-d78", headers },
            { ...wz, package: "fixture-d78", headers },
          ],
        }),
        imageMatches: isDeepStrictEqual(image, { location, data: [{ ...i, package: "fixture-d78", headers }] }),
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
        const state = plugins.data.find((plugin) => plugin.id === "fixture.model-context.d78.broken")?.state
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
      await appendFile(`${location.directory}/d78-healthy-marker`, "finalized\n")
    }
  },
})
