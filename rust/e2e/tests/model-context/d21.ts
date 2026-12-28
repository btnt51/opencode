import { deepStrictEqual, notStrictEqual, ok, rejects, strictEqual } from "node:assert"
import { writeFileSync } from "node:fs"
import { appendFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin"
import { Model } from "@opencode/schema/model"
import { Provider } from "@opencode/schema/provider"
import { Schema } from "effect"

const id = "fixture.model-context.d21"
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
    let completed = "none"
    const progress = (stage: string) =>
      writeFileSync(`${location.directory}/d21-progress`, `started=${stage} completed=${completed}`)
    function finish(stage: string) {
      completed = stage
      progress(stage)
    }
    function step(stage: string, run: () => void) {
      progress(stage)
      run()
      finish(stage)
    }
    progress("baseline")
    const initial = await ctx.provider.list()
    deepStrictEqual(initial, { location, data: initial.data })
    ok(Array.isArray(initial.data))
    const baseline = structuredClone(initial)
    const calls: string[] = []
    const x = Provider.ID.make("d21-zz-x")
    const y = Provider.ID.make("d21-aa-y")
    const env = { type: "env", name: "TEST_UNUSED" } as const
    const first = info({
      id: x, name: "X", activation: "enabled", package: "", headers: { "x-fixture": "before" },
    })
    const updated = { ...first, name: "updated" }
    const other = info({ id: y, name: "Y", activation: "enabled", package: "" })
    const models = ["a", "b", "c"].map((key) => ({ ...Model.Info.default(x, Model.ID.make(key)), name: key }))
    const [one, two, three] = models
    const changed = { ...one, name: "updated" }
    const final = [changed, three]
    let original: unknown[] | undefined
    function check<T extends {
      provider: Provider.Info
      models: ReadonlyMap<string, Model.Info>
      sourceConnection?: unknown
    }>(
      get: (id: string) => T | undefined,
      list: () => readonly T[],
      expected?: Provider.Info,
      expectedModels: Model.Info[] = [],
      state: "missing" | "added" | "present" = "present",
    ) {
      const addedY = state === "added"
      const hasY = state !== "missing"
      const target = get(addedY ? y : x)
      const current = addedY ? get(x) : target
      if (expected) {
        ok(current)
        deepStrictEqual(current.provider, expected)
        deepStrictEqual([...current.models], expectedModels.map((model) => [model.id, model]))
        strictEqual(current.sourceConnection, undefined)
        for (const model of models) {
          deepStrictEqual(current.models.get(model.id), expectedModels.find((item) => item.id === model.id))
        }
      } else {
        strictEqual(current, undefined)
        strictEqual(get(x), undefined)
      }
      const second = addedY ? target : get(y)
      if (hasY) {
        ok(second)
        deepStrictEqual(second.provider, other)
        deepStrictEqual([...second.models], [])
        deepStrictEqual(second.sourceConnection, env)
      } else {
        strictEqual(second, undefined)
      }
      const entries = checkLists(list(), list(), get)
      const records = entries.map((entry) => ({
        provider: entry.provider, models: [...entry.models], sourceConnection: entry.sourceConnection,
      }))
      original ??= structuredClone(records)
      if (expected) strictEqual(current, entries[original.length])
      if (hasY) strictEqual(second, entries.at(-1))
      deepStrictEqual(records, [
        ...original,
        ...(expected ? [{
          provider: expected, models: expectedModels.map((model) => [model.id, model]), sourceConnection: undefined,
        }] : []),
        ...(hasY ? [{ provider: other, models: [], sourceConnection: env }] : []),
      ])
    }
    finish("baseline")
    const a = await ctx.provider.transform((editor) => {
      calls.push("A")
      const get = (id: string) => editor.get(id)
      const inspect = (provider?: Provider.Info, expected?: Model.Info[], hasY = false) =>
        check(get, () => editor.list(), provider, expected, hasY ? "added" : "missing")
      step("A.missing", () => {
        inspect()
        inspect()
      })
      step("A.add", () => {
        editor.add({ info: structuredClone(first), models: [structuredClone(one)] })
        inspect(first, [one])
      })
      step("A.models.set", () => {
        editor.models.set(x, structuredClone(models))
        inspect(first, models)
      })
      step("A.models.update", () => {
        editor.models.update(x, one.id, (model) => {
          model.name = "updated"
        })
        inspect(first, [changed, two, three])
      })
      step("A.models.remove", () => {
        editor.models.remove(x, two.id)
        inspect(first, final)
      })
      step("A.update", () => {
        editor.update(x, (provider) => {
          provider.name = "updated"
        })
        inspect(updated, final)
      })
      step("A.addY", () => {
        editor.add({ info: { ...other }, models: [], sourceConnection: { ...env } })
        inspect(updated, final, true)
      })
    })
    const b = await ctx.provider.transform((editor) => {
      calls.push("B")
      const get = (id: string) => editor.get(id)
      step("B.remove", () => {
        check(get, () => editor.list(), updated, final)
        editor.remove(x)
        check(get, () => editor.list())
      })
    })
    let active = "ABC"
    const c = await ctx.provider.transform((editor) => {
      calls.push("C")
      const get = (id: string) => editor.get(id)
      step("C.observe", () => {
        check(get, () => editor.list(), active === "ABC" ? undefined : updated, final)
      })
    })
    const byID = (a: { id: string }, b: { id: string }) => a.id.localeCompare(b.id)
    const read = async () => {
      const before = [...calls]
      const visible = active === "AC" || active === "A"
      const list = await ctx.provider.list()
      deepStrictEqual(list, { location, data: list.data })
      ok(Array.isArray(list.data))
      const available = visible ? [...baseline.data, updated] : [...baseline.data]
      deepStrictEqual([...list.data].sort(byID), available.sort(byID))
      const lookup = async (providerID: typeof x, expected?: Provider.Info) => {
        if (!expected) {
          await rejects(ctx.provider.get({ providerID }), { message: `Provider not found: ${providerID}` })
          return null
        }
        const result = await ctx.provider.get({ providerID })
        deepStrictEqual(result, { location, data: expected })
        return result
      }
      const first = await lookup(x, visible ? updated : undefined)
      const second = await lookup(y, active ? other : undefined)
      return { list, before, x: first, y: second, after: [...calls] }
    }
    progress("setup.read")
    await read()
    finish("setup.read")
    progress("rpc.register")
    await ctx.rpc.register(definition, {
      baseline: async () => baseline,
      calls: async () => [...calls],
      read,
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
    finish("rpc.register")
    return async () => {
      await appendFile(`${location.directory}/d21-marker`, "finalized\n")
    }
  },
})
