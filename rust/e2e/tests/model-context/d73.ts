import { deepStrictEqual, notStrictEqual, ok, strictEqual } from "node:assert"
import { appendFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin"
import { Model } from "@opencode/schema/model"
import { Provider } from "@opencode/schema/provider"
import { Schema } from "effect"

const id = "fixture.model-context.d73"
const definition = Rpc.define({
  id,
  methods: {
    reload: { input: {}, output: {} },
    disposeB: { input: {}, output: {} },
    repeatB: { input: {}, output: {} },
    disposeC: { input: {}, output: {} },
    disposeA: { input: {}, output: {} },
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
    const headers = { "x-fixture": "d73" }
    const info = Schema.decodeUnknownSync(Provider.Info)({
      id: x, name: "X", activation: "enabled", package: "fixture-d73", headers,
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
    const provider = await ctx.provider.transform((editor) => {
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
    const calls: string[] = []
    const a = await ctx.model.transform((editor) => {
      calls.push("A")
      const verifyProviders = checkProviders(editor)
      const item = editor.get(x, z.id)
      ok(item)
      const peer = editor.get(w, z.id)
      deepStrictEqual(peer, wz)
      notStrictEqual(peer, item)
      strictEqual(editor.list(w)[0], peer)
      for (const expected of models) {
        const found = editor.get(x, expected.id)
        deepStrictEqual(found, expected)
        strictEqual(editor.get(x, expected.id), found)
        strictEqual(editor.list(x).find((model) => model.id === expected.id), found)
      }
      for (const providerID of [y, "unknown"]) {
        strictEqual(editor.get(providerID, z.id), undefined)
        strictEqual(editor.get(providerID, z.id), undefined)
        deepStrictEqual(editor.list(providerID), [])
      }
      strictEqual(editor.get(x, "missing"), undefined)
      strictEqual(editor.get(x, "missing"), undefined)
      strictEqual(editor.list().length, models.length + 1)
      item.name = "A"
      strictEqual(editor.get(x, z.id), item)
      strictEqual(editor.get(w, z.id), peer)
      deepStrictEqual(peer, wz)
      deepStrictEqual(editor.get(x, z.id), { ...z, name: "A" })
      verifyProviders()
    })
    const b = await ctx.model.transform((editor) => {
      calls.push("B")
      const verifyProviders = checkProviders(editor)
      const item = editor.get(x, z.id)
      ok(item)
      deepStrictEqual(item, { ...z, name: "A" })
      item.name = "B"
      deepStrictEqual(editor.get(x, z.id), { ...z, name: "B" })
      verifyProviders()
      editor.remove(x, i.id)
      strictEqual(editor.get(x, i.id), undefined)
      deepStrictEqual(editor.get(w, z.id), wz)
      verifyProviders()
    })
    let current = "B"
    const c = await ctx.model.transform((editor) => {
      calls.push("C")
      checkProviders(editor)
      deepStrictEqual(editor.get(x, z.id), { ...z, name: current })
      deepStrictEqual(editor.get(x, i.id), current === "B" ? undefined : i)
      deepStrictEqual(editor.get(x, d.id), d)
      deepStrictEqual(editor.get(w, z.id), wz)
    })
    let providerCalls: number | undefined
    async function read() {
      deepStrictEqual(await ctx.model.list(), {
        location, data: [
          { ...z, name: current, package: "fixture-d73", headers },
          { ...wz, package: "fixture-d73", headers },
        ],
      })
      providerCalls ??= records.length
      strictEqual(records.length, providerCalls)
      const beforeImage = calls.length
      deepStrictEqual(await ctx.model.list({ types: ["image"] }), {
        location, data: current === "B" ? [] : [{ ...i, package: "fixture-d73", headers }],
      })
      strictEqual(records.length, providerCalls)
      strictEqual(calls.length, beforeImage)
      for (const record of records) deepStrictEqual(record, source)
    }
    async function check(order: string) {
      strictEqual(records.length, providerCalls)
      strictEqual(calls.join(""), order)
      await read()
      await read()
      strictEqual(calls.join(""), order)
      return calls.splice(0).join("")
    }
    await ctx.rpc.register(definition, {
      reload: async () => {
        if (current === "B") {
          await read()
          calls.length = 0
        }
        strictEqual(records.length, providerCalls)
        strictEqual(await ctx.model.reload(), undefined)
        return check(current === "B" ? "ABC" : "AC")
      },
      disposeB: async () => {
        current = "A"
        await b.dispose()
        return check("AC")
      },
      repeatB: async () => {
        await b.dispose()
        return check("")
      },
      disposeC: async () => {
        await c.dispose()
        return check("A")
      },
      disposeA: async () => {
        current = "z"
        await a.dispose()
        return check("")
      },
      restore: async () => {
        await provider.dispose()
        deepStrictEqual(await ctx.model.list(), baseline)
        deepStrictEqual(await ctx.model.list({ types: ["image"] }), images)
        strictEqual(calls.length, 0)
        return location
      },
    })
    return async () => {
      await appendFile(`${location.directory}/d73-marker`, "finalized\n")
    }
  },
})
