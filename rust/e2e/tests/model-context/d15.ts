import { deepStrictEqual, ok, strictEqual } from "node:assert"
import { existsSync, readFileSync } from "node:fs"
import { appendFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin/effect"
import { Location } from "@opencode/schema/location"
import { Provider } from "@opencode/schema/provider"
import { Effect, Schema } from "effect"

const id = "fixture.model-context.d15"
const catalog = Location.response(Schema.Array(Provider.Info))
const journal = Schema.Array(Schema.String)
const reading = Schema.Struct({
  before: journal,
  list: catalog,
  get: Location.response(Provider.Info),
  after: journal,
})
const replay = Schema.Struct({ before: journal, isUndefined: Schema.Boolean, after: journal })
const definition = Rpc.define({
  id,
  methods: {
    baseline: { input: Schema.Unknown, output: catalog },
    read: { input: Schema.Unknown, output: reading },
    scope: {
      input: Schema.Unknown,
      output: Schema.Struct({
        before: journal,
        first: reading,
        second: reading,
        reload: replay,
        inside: reading,
        after: journal,
        restored: reading,
      }),
    },
    reload: { input: Schema.Unknown, output: replay },
  },
  events: {},
})

export default Plugin.define({
  id,
  effect: (ctx) => Effect.gen(function* () {
    const marker = `${ctx.location.directory}/d15-marker`
    const scoped = `${ctx.location.directory}/d15-scope-marker`
    yield* Effect.addFinalizer(() => Effect.promise(() => appendFile(marker, "finalized\n")))
    const initial = yield* ctx.provider.list()
    deepStrictEqual(initial, { location: ctx.location, data: initial.data })
    ok(Array.isArray(initial.data))
    const baseline = structuredClone(initial)
    const calls: string[] = []
    const x = Schema.decodeUnknownSync(Provider.Info)({
      id: "d15-x", name: "A", activation: "enabled", package: "",
    })
    yield* ctx.provider.transform((editor) => {
      calls.push("A")
      editor.add({ info: { ...x }, models: [] })
      deepStrictEqual(editor.get(x.id)?.provider, x)
    })

    const byID = (a: { id: string }, b: { id: string }) => a.id.localeCompare(b.id)
    const read = (name: string) => Effect.gen(function* () {
      const before = [...calls]
      const list = yield* ctx.provider.list()
      deepStrictEqual(list, { location: ctx.location, data: list.data })
      ok(Array.isArray(list.data))
      const expected = { ...x, name }
      deepStrictEqual([...list.data].sort(byID), [...baseline.data, expected].sort(byID))
      deepStrictEqual(calls, before)
      const get = yield* ctx.provider.get({ providerID: x.id })
      deepStrictEqual(get, { location: ctx.location, data: expected })
      return { before, list, get, after: [...calls] }
    }).pipe(Effect.orDie)
    const reload = () => Effect.gen(function* () {
      const before = [...calls]
      const result = yield* ctx.provider.reload()
      return { before, isUndefined: result === undefined, after: [...calls] }
    }).pipe(Effect.orDie)
    yield* ctx.rpc.register(definition, {
      baseline: () => Effect.succeed(baseline),
      read: () => read("A"),
      reload,
      scope: () => Effect.gen(function* () {
        const before = [...calls]
        const snapshots = yield* Effect.scoped(Effect.gen(function* () {
          yield* Effect.addFinalizer(() => Effect.promise(() => appendFile(scoped, "finalized\n")))
          yield* ctx.provider.transform((editor) => {
            calls.push("B")
            deepStrictEqual(editor.get(x.id)?.provider, x)
            const result = editor.update(x.id, (provider) => {
              deepStrictEqual({ ...provider }, x)
              provider.name += "B"
            })
            strictEqual(result, undefined)
            deepStrictEqual(editor.get(x.id)?.provider, { ...x, name: "AB" })
          })
          const first = yield* read("AB")
          const second = yield* read("AB")
          const replay = yield* reload()
          const inside = yield* read("AB")
          strictEqual(existsSync(scoped), false)
          return { first, second, reload: replay, inside }
        }))
        const after = [...calls]
        strictEqual(readFileSync(scoped, "utf8"), "finalized\n")
        return { before, ...snapshots, after, restored: yield* read("A") }
      }).pipe(Effect.orDie),
    })
  }).pipe(Effect.orDie),
})
