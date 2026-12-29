import { deepStrictEqual, notStrictEqual, ok, strictEqual } from "node:assert"
import { existsSync, readFileSync } from "node:fs"
import { appendFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin/effect"
import { Model } from "@opencode/schema/model"
import { Provider } from "@opencode/schema/provider"
import { Effect, Schema, Scope } from "effect"

const id = "fixture.model-context.d75"
const definition = Rpc.define({
  id,
  methods: {
    scope: {
      input: Schema.Unknown,
      output: Schema.Array(Schema.Struct({ journal: Schema.String, name: Schema.String })),
    },
  },
  events: {},
})

export default Plugin.define({
  id,
  effect: (ctx) => Effect.gen(function* () {
    const location = ctx.location
    const marker = `${location.directory}/d75-marker`
    const scoped = `${location.directory}/d75-scope-marker`
    yield* Effect.addFinalizer(() => Effect.promise(() => appendFile(marker, "finalized\n")))
    const outer = yield* Effect.scope
    const initial = yield* ctx.model.list()
    const images = yield* ctx.model.list({ types: ["image"] })
    deepStrictEqual(initial, { location, data: initial.data })
    deepStrictEqual(images, { location, data: images.data })
    const original = structuredClone(initial.data)
    const originalImages = structuredClone(images.data)
    const calls: string[] = []
    const x = Provider.ID.make("zz-x")
    const headers = { "x-fixture": "d75" }
    const info = Schema.decodeUnknownSync(Provider.Info)({
      id: x, name: "X", activation: "enabled", package: "fixture-d75", headers,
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
    const inputs: (typeof source)[] = []
    const providers = yield* ctx.provider.transform((editor) => {
      calls.push("provider")
      editor.list().forEach((record) => editor.remove(record.provider.id))
      const record = structuredClone(source)
      inputs.push(record)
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
        for (const record of inputs) deepStrictEqual(record, source)
      }
      verify()
      return verify
    }
    const a = yield* ctx.model.transform((editor) => {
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
    const inherited = { package: "fixture-d75", headers, compatibility: undefined, settings: undefined, body: undefined }
    const read = (name: string) => Effect.gen(function* () {
      const chat = yield* ctx.model.list()
      deepStrictEqual(chat, { location, data: [{ ...z, name, ...inherited }, { ...wz, ...inherited }] })
      const image = yield* ctx.model.list({ types: ["image"] })
      deepStrictEqual(image, { location, data: name === "B" ? [] : [{ ...i, ...inherited }] })
      for (const input of inputs) deepStrictEqual(input, source)
      const current = chat.data[0]
      ok(current)
      return current.name
    })
    yield* ctx.rpc.register(definition, {
      scope: () => Effect.gen(function* () {
        const records: { journal: string, name: string }[] = []
        const check = (expected: string, name: string) => Effect.gen(function* () {
          deepStrictEqual(calls, [...expected])
          yield* read(name)
          const actual = yield* read(name)
          deepStrictEqual(calls, [...expected])
          records.push({ journal: calls.join(""), name: actual })
          calls.length = 0
        })
        const reload = (expected: string, name: string) => Effect.gen(function* () {
          strictEqual(yield* ctx.model.reload(), undefined)
          yield* check(expected, name)
        })
        const observer = yield* Effect.scoped(Effect.gen(function* () {
          yield* Effect.addFinalizer(() => Effect.promise(() => appendFile(scoped, "finalized\n")))
          yield* ctx.model.transform((editor) => {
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
          const c = yield* ctx.model.transform((editor) => {
            calls.push("C")
            checkProviders(editor)
            deepStrictEqual(editor.get(x, z.id), { ...z, name: current })
            deepStrictEqual(editor.get(x, i.id), current === "B" ? undefined : i)
            deepStrictEqual(editor.get(x, d.id), d)
            deepStrictEqual(editor.get(w, z.id), wz)
          }).pipe(Effect.provideService(Scope.Scope, outer))
          yield* read("B")
          ok(calls.includes("provider"))
          calls.length = 0
          yield* check("", "B")
          yield* reload("ABC", "B")
          strictEqual(existsSync(marker), false)
          strictEqual(existsSync(scoped), false)
          current = "A"
          return c
        }))
        strictEqual(readFileSync(scoped, "utf8"), "finalized\n")
        strictEqual(existsSync(marker), false)
        yield* check("AC", "A")
        yield* reload("AC", "A")
        yield* observer.dispose
        yield* check("A", "A")
        yield* a.dispose
        yield* check("", "z")
        yield* providers.dispose
        deepStrictEqual(yield* ctx.model.list(), { location, data: original })
        deepStrictEqual(yield* ctx.model.list({ types: ["image"] }), { location, data: originalImages })
        deepStrictEqual(calls, [])
        return records
      }).pipe(Effect.orDie),
    })
  }).pipe(Effect.orDie),
})
