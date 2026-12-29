import { deepStrictEqual, ok, strictEqual } from "node:assert"
import { existsSync, readFileSync } from "node:fs"
import { appendFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin/effect"
import { Model } from "@opencode/schema/model"
import { Provider } from "@opencode/schema/provider"
import { Effect, Schema, Scope } from "effect"

const id = "fixture.model-context.d63"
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
    const marker = `${location.directory}/d63-marker`
    const scoped = `${location.directory}/d63-scope-marker`
    yield* Effect.addFinalizer(() => Effect.promise(() => appendFile(marker, "finalized\n")))
    const outer = yield* Effect.scope
    const initial = yield* ctx.model.list()
    const images = yield* ctx.model.list({ types: ["image"] })
    deepStrictEqual(initial, { location, data: initial.data })
    deepStrictEqual(images, { location, data: images.data })
    const original = structuredClone(initial.data)
    const originalImages = structuredClone(images.data)
    const providerID = Provider.ID.make("fixture-d63")
    const headers = { "x-fixture": "d63" }
    const provider = Schema.decodeUnknownSync(Provider.Info)({
      id: providerID, name: "D63", activation: "enabled", package: "fixture-d63", headers,
    })
    const z = { ...Model.Info.default(providerID, Model.ID.make("z")), name: "z", type: "chat" }
    const i = { ...Model.Info.default(providerID, Model.ID.make("i")), name: "i", type: "image" }
    const inherited = { package: "fixture-d63", headers, compatibility: undefined, settings: undefined, body: undefined }
    const calls: string[] = []
    const source = { info: provider, models: [z, i] }
    const inputs: (typeof source)[] = []
    const providers = yield* ctx.provider.transform((editor) => {
      calls.push("provider")
      editor.list().forEach((record) => editor.remove(record.provider.id))
      const input = structuredClone(source)
      inputs.push(input)
      editor.add(input)
    })
    const a = yield* ctx.model.transform((editor) => {
      calls.push("A")
      editor.update(providerID, z.id, (item) => {
        strictEqual(item.name, "z")
        item.name = "A"
      })
    })
    const read = (name: string) => Effect.gen(function* () {
      const chat = yield* ctx.model.list()
      deepStrictEqual(chat, { location, data: [{ ...z, name, ...inherited }] })
      const image = yield* ctx.model.list({ types: ["image"] })
      deepStrictEqual(image, { location, data: [{ ...i, ...inherited }] })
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
            editor.update(providerID, z.id, (item) => {
              strictEqual(item.name, "A")
              item.name = "B"
            })
          })
          let current = "B"
          const c = yield* ctx.model.transform((editor) => {
            calls.push("C")
            strictEqual(editor.get(providerID, z.id)?.name, current)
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
