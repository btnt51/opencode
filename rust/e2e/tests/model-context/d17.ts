import { deepStrictEqual, notStrictEqual, ok, rejects, strictEqual } from "node:assert"
import { appendFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin"
import { Model } from "@opencode/schema/model"
import { Provider } from "@opencode/schema/provider"
import { Schema } from "effect"

const id = "fixture.model-context.d17"
const info = Schema.decodeUnknownSync(Provider.Info)
const definition = Rpc.define({
  id,
  methods: {
    baseline: { input: {}, output: {} },
    calls: { input: {}, output: {} },
    read: { input: {}, output: {} },
    reload: { input: {}, output: {} },
    disposeB: { input: {}, output: {} },
    disposeC: { input: {}, output: {} },
    disposeA: { input: {}, output: {} },
  },
  events: {},
})

function checkLists<T extends { provider: { id: string } }>(
  entries: readonly T[],
  again: readonly T[],
  get: (id: string) => T | undefined,
) {
  notStrictEqual(again, entries)
  strictEqual(again.length, entries.length)
  entries.forEach((entry, index) => {
    strictEqual(again[index], entry)
    strictEqual(get(entry.provider.id), entry)
  })
  return entries
}

export default Plugin.define({
  id,
  async setup(ctx) {
    const location = { directory: ctx.location.directory }
    const initial = await ctx.provider.list()
    deepStrictEqual(initial, { location, data: initial.data })
    ok(Array.isArray(initial.data))
    const baseline = structuredClone(initial)
    const calls: string[] = []
    const x = Provider.ID.make("d17-zz-x")
    const y = Provider.ID.make("d17-aa-y")
    const env = { type: "env", name: "TEST_UNUSED" } as const
    const credential = { type: "credential", id: "cred_test", label: "test", method: "key" } as const
    const first = info({
      id: x, name: "X", body: { legacy: true }, activation: "enabled", package: "", headers: { "x-fixture": "before" },
    })
    const other = info({ id: y, name: "Y", activation: "enabled", package: "" })
    const replacement = info({
      id: x, name: "X replaced", activation: "enabled", package: "", headers: { "x-fixture": "before" },
    })
    const model = (key: string, name: string) => ({ ...Model.Info.default(y, Model.ID.make(key)), name })
    const original = model("old", "original")
    const duplicate = model("zz", "first")
    const middle = model("aa", "middle")
    const last = model("zz", "last")
    const originalModels = [[original.id, { ...original, providerID: x }]]
    const replacementModels = [
      [last.id, { ...last, providerID: x }],
      [middle.id, { ...middle, providerID: x }],
    ]
    const a = await ctx.provider.transform((editor) => {
      calls.push("A")
      const before = checkLists(editor.list(), editor.list(), (id) => editor.get(id))
      const headers = { "x-fixture": "before" }
      const input = { ...structuredClone(first), headers }
      const models = [structuredClone(original)]
      strictEqual(editor.add({ info: input, models, sourceConnection: { ...env } }), undefined)
      headers["x-fixture"] = "after"
      deepStrictEqual(models, [original])
      const early = checkLists(editor.list(), editor.list(), (id) => editor.get(id))
      const added = editor.get(x)
      ok(added)
      notStrictEqual(added.provider, input)
      deepStrictEqual(added.provider, first)
      deepStrictEqual(added.sourceConnection, env)
      deepStrictEqual([...added.models], [[original.id, { ...original, providerID: x }]])
      deepStrictEqual(early, [...before, added])
      strictEqual(editor.add({ info: { ...other }, models: [] }), undefined)
      const entries = checkLists(editor.list(), editor.list(), (id) => editor.get(id))
      const second = editor.get(y)
      ok(second)
      deepStrictEqual(second.provider, other)
      strictEqual(second.sourceConnection, undefined)
      strictEqual(second.models.size, 0)
      deepStrictEqual(entries, [...before, added, second])
      deepStrictEqual(early, [...before, added])
      strictEqual(entries.at(-2), added)
    })
    const b = await ctx.provider.transform((editor) => {
      calls.push("B")
      const before = checkLists(editor.list(), editor.list(), (id) => editor.get(id))
      const old = editor.get(x)
      const second = editor.get(y)
      ok(old && second)
      strictEqual(before.at(-2), old)
      strictEqual(before.at(-1), second)
      const snapshot = [...before]
      const records = (entries: typeof before) => entries.map((entry) => ({
        provider: entry.provider,
        models: Array.from(entry.models.entries()),
        sourceConnection: entry.sourceConnection,
      }))
      const early = structuredClone(records(before))
      const headers = { "x-fixture": "before" }
      const input = { ...replacement, headers }
      const models = structuredClone([duplicate, middle, last])
      const originals = [duplicate, middle, last]
      strictEqual(editor.add({ info: input, models, sourceConnection: { ...credential } }), undefined)
      headers["x-fixture"] = "after"
      deepStrictEqual(models, originals)
      const entries = checkLists(editor.list(), editor.list(), (id) => editor.get(id))
      const current = editor.get(x)
      ok(current)
      notStrictEqual(current, old)
      notStrictEqual(current.provider, input)
      deepStrictEqual(current.provider, replacement)
      deepStrictEqual(current.sourceConnection, credential)
      strictEqual("body" in current.provider, false)
      deepStrictEqual([...current.models], replacementModels)
      strictEqual(current.models.get(duplicate.id)?.name, "last")
      deepStrictEqual(entries, [...snapshot.slice(0, -2), current, second])
      strictEqual(entries.at(-1), second)
      deepStrictEqual(before, snapshot)
      deepStrictEqual(records(before), early)
      deepStrictEqual(records(snapshot), early)
      before.forEach((entry, index) => strictEqual(entry, snapshot[index]))
      strictEqual(before.at(-2), old)
      deepStrictEqual(old.provider, first)
      deepStrictEqual(old.sourceConnection, env)
      deepStrictEqual([...old.models], [[original.id, { ...original, providerID: x }]])
    })

    let active = "ABC"
    const c = await ctx.provider.transform((editor) => {
      calls.push("C")
      const entries = checkLists(editor.list(), editor.list(), (id) => editor.get(id))
      const current = editor.get(x)
      const second = editor.get(y)
      ok(current && second)
      strictEqual(entries.at(-2), current)
      strictEqual(entries.at(-1), second)
      const replaced = active === "ABC"
      deepStrictEqual(current.provider, replaced ? replacement : first)
      strictEqual("body" in current.provider, !replaced)
      deepStrictEqual([...current.models], replaced ? replacementModels : originalModels)
      deepStrictEqual(current.sourceConnection, replaced ? credential : env)
      deepStrictEqual(second.provider, other)
      strictEqual(second.models.size, 0)
      strictEqual(second.sourceConnection, undefined)
    })
    const byID = (a: { id: string }, b: { id: string }) => a.id.localeCompare(b.id)
    await ctx.rpc.register(definition, {
      baseline: async () => baseline,
      calls: async () => [...calls],
      read: async () => {
        const before = [...calls]
        const list = await ctx.provider.list()
        deepStrictEqual(list, { location, data: list.data })
        ok(Array.isArray(list.data))
        const available = active ? [...baseline.data, other] : [...baseline.data]
        deepStrictEqual([...list.data].sort(byID), available.sort(byID))
        deepStrictEqual(calls, before)
        if (!active) {
          for (const providerID of [x, y]) {
            await rejects(ctx.provider.get({ providerID }), { message: `Provider not found: ${providerID}` })
          }
          return { list, before, x: null, y: null, after: [...calls] }
        }
        const bound = await ctx.provider.get({ providerID: x })
        deepStrictEqual(bound, { location, data: active === "ABC" ? replacement : first })
        const unbound = await ctx.provider.get({ providerID: y })
        deepStrictEqual(unbound, { location, data: other })
        return { list, before, x: bound, y: unbound, after: [...calls] }
      },
      reload: async () => {
        const before = [...calls]
        const result = await ctx.provider.reload()
        return { before, isUndefined: result === undefined, after: [...calls] }
      },
      disposeB: async () => {
        const before = [...calls]
        active = "AC"
        await b.dispose()
        return { before, after: [...calls] }
      },
      disposeC: async () => {
        const before = [...calls]
        active = "A"
        await c.dispose()
        return { before, after: [...calls] }
      },
      disposeA: async () => {
        const before = [...calls]
        await a.dispose()
        active = ""
        return { before, after: [...calls] }
      },
    })
    return async () => {
      await appendFile(`${location.directory}/d17-marker`, "finalized\n")
    }
  },
})
