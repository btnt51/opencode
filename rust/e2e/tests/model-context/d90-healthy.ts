import { deepStrictEqual, ok, strictEqual } from "node:assert"
import { appendFileSync, existsSync } from "node:fs"
import { appendFile } from "node:fs/promises"
import { isDeepStrictEqual } from "node:util"
import { Plugin, Rpc } from "@opencode/plugin"
import { Model } from "@opencode/schema/model"
import { Provider } from "@opencode/schema/provider"
import { Schema } from "effect"

const id = "fixture.model-context.d90.healthy"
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
    for (const result of [initial, initialImages]) {
      ok(Object.hasOwn(result, "data"))
      ok(Array.isArray(result.data))
      deepStrictEqual(result, { location, data: result.data })
    }
    const baseline = structuredClone(initial)
    const images = structuredClone(initialImages)
    const x = Provider.ID.make("zz-x")
    const headers = { "x-fixture": "d90" }
    const info = Schema.decodeUnknownSync(Provider.Info)({
      id: x, name: "X", activation: "enabled", package: "fixture-d90", headers,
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
    type Editor = Parameters<Parameters<typeof ctx.model.transform>[0]>[0]
    const original = [...models, wz]
    function catalog(editor: Editor, expected: Model.Info[]) {
      const all = editor.list()
      const fromX = editor.list(x)
      const fromW = editor.list(w)
      deepStrictEqual(all, expected)
      deepStrictEqual(fromX, expected.filter((item) => item.providerID === x))
      deepStrictEqual(fromW, expected.filter((item) => item.providerID === w))
      const filtered = [...fromX, ...fromW]
      expected.forEach((model, index) => {
        const found = editor.get(model.providerID, model.id)
        deepStrictEqual(found, model)
        strictEqual(found, all[index])
        strictEqual(found, filtered[index])
      })
      for (const id of [x, w]) strictEqual(editor.get(id, "redirect"), undefined)
      for (const id of [y, "unknown"]) {
        strictEqual(editor.get(id, z.id), undefined)
        deepStrictEqual(editor.list(id), [])
      }
      deepStrictEqual(editor.provider.list(), expectedProviders)
      for (const entry of expectedProviders) {
        const record = editor.provider.get(entry.provider.id)
        ok(record)
        deepStrictEqual(record, entry)
        deepStrictEqual([...record.models], [...entry.models])
      }
      for (const record of records) deepStrictEqual(record, source)
      return [...all]
    }
    const expected = (model: Model.Info) => ({ ...model, package: "fixture-d90", headers })
    const changed = { ...z, name: "B" }
    const healthy = { ...wz, name: "W-healthy" }
    const order = `${location.directory}/d90-order`
    let calls = 0
    const cleanInputs: boolean[] = []
    let recovering = false
    const registration = await ctx.model.transform((editor) => {
      calls += 1
      if (existsSync(order)) appendFileSync(order, `H${calls}\n`)
      const head = recovering ? z : changed
      if (recovering) cleanInputs.push(isDeepStrictEqual(editor.list(), original))
      const before = catalog(editor, [head, i, d, wz])
      let count = 0
      strictEqual(editor.update(w, wz.id, (item) => {
        count++
        strictEqual(editor.get(w, wz.id), item)
        strictEqual(editor.list()[3], item)
        item.name = healthy.name
      }), undefined)
      strictEqual(count, 1)
      const after = catalog(editor, [head, i, d, healthy])
      strictEqual(before[3], after[3])
    })
    let active = true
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
        chatMatches: isDeepStrictEqual(chat, { location, data: [recovering ? z : changed, active ? healthy : wz].map(expected) }),
        imageMatches: isDeepStrictEqual(image, { location, data: [{ ...i, package: "fixture-d90", headers }] }),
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
        return { before, after, isUndefined: result === undefined, ...await read() }
      },
      status: async () => {
        const plugins = await ctx.plugin.list()
        const state = plugins.data.find((plugin) => plugin.id === "fixture.model-context.d90.broken")?.state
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
        active = false
        const restored = await read()
        strictEqual(restored.chatMatches, true)
        strictEqual(restored.imageMatches, true)
        strictEqual(restored.sourceMatches, true)
        strictEqual(calls, count)
        deepStrictEqual(cleanInputs, [true, true, true])
        await providers.dispose()
        const chat = await ctx.model.list()
        const image = await ctx.model.list({ types: ["image"] })
        for (const result of [chat, image]) {
          ok(Object.hasOwn(result, "data"))
          ok(Array.isArray(result.data))
          deepStrictEqual(result, { location, data: result.data })
        }
        deepStrictEqual(chat, baseline)
        deepStrictEqual(image, images)
        strictEqual(calls, count)
        strictEqual(records.length, providerCalls)
        deepStrictEqual(cleanInputs, [true, true, true])
        for (const record of records) deepStrictEqual(record, source)
        return location
      },
    })
    return async () => {
      await appendFile(`${location.directory}/d90-healthy-marker`, "finalized\n")
    }
  },
})
