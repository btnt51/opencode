import { deepStrictEqual, ok, strictEqual } from "node:assert"
import { appendFile } from "node:fs/promises"
import { isDeepStrictEqual } from "node:util"
import { Plugin, Rpc } from "@opencode/plugin"
import { Model } from "@opencode/schema/model"
import { Provider } from "@opencode/schema/provider"
import { Schema } from "effect"

const id = "fixture.model-context.d49"
const info = Schema.decodeUnknownSync(Provider.Info)
const definition = Rpc.define({
  id,
  methods: {
    groups: { input: {}, output: {} },
    free: { input: {}, output: {} },
    mixed: { input: {}, output: {} },
    costs: { input: {}, output: {} },
    reload: { input: {}, output: {} },
    disposeB: { input: {}, output: {} },
    repeatB: { input: {}, output: {} },
    restore: { input: {}, output: {} },
  },
  events: {},
})

const x = Provider.ID.make("zz-x")
const y = Provider.ID.make("aa-y")
const opencode = Provider.ID.make("opencode")
const headers = { "x-fixture": "provider", "x-shared": "provider" }
const visible = info({ id: x, name: "X", activation: "enabled", package: "fixture-x", headers })
const hidden = info({ id: y, name: "Y", activation: "auto", package: "", integrationID: "fixture-d49-unavailable" })
const free = info({ id: opencode, name: "Free", activation: "enabled", package: "", headers })
const settings = { apiKey: "fixture-d49" }
const pricedProvider = info({ ...free, settings })

function model(provider: typeof x, name: string, released: number, type?: string): Model.Info {
  return {
    ...Model.Info.default(provider, Model.ID.make(name)),
    name,
    time: { released },
    ...(type ? { type } : {}),
  }
}

const z = { ...model(x, "z", 10), headers: { "x-shared": "model" } }
const a = model(x, "a", 30, "chat")
const b = model(x, "b", 30, "chat")
const i = model(x, "i", 20, "image")
const j = model(x, "j", 40, "image")
const models = [
  z, a, b, i, j,
  { ...model(x, "disabled-chat", 60, "chat"), enabled: false },
  { ...model(x, "disabled-image", 60, "image"), enabled: false },
]
const priority = [
  model(opencode, "big-pickle", 1),
  model(opencode, "deepseek-v4.1-flash-free", 2),
  model(opencode, "glm-5.3-flash-free", 3),
  model(opencode, "muse-spark-1.3-contributor-free", 4),
]
const newer = model(opencode, "newer", 70)
const pickle = model(opencode, "big-pickle", 1)
const cost = Schema.decodeUnknownSync(Model.Cost)
const cache = { read: 0, write: 0 }
const outputOnly = { ...newer, cost: [cost({ input: 0, output: 1, cache })] }
const inputOnly = { ...newer, cost: [cost({ input: 1, output: 0, cache })] }
const tiered = {
  ...newer,
  cost: [
    cost({ input: 0, output: 0, cache }),
    cost({ input: 1, output: 0, cache, tier: { type: "context", size: 1000 } }),
  ],
}
const older = model(opencode, "older", 50)
const outside = model(x, "outside", 60)
const fromX = (item: Model.Info) => ({ ...item, package: "fixture-x", headers: { ...headers, ...item.headers } })
const fromFree = (item: Model.Info) => ({ ...item, package: "", headers })
const chat = [a, b, z].map(fromX)
const image = [j, i].map(fromX)

function costSummary<T extends { readonly id: string; readonly cost: readonly unknown[] }>(items: readonly T[]) {
  return items.map((item) => ({ id: item.id, cost: item.cost }))
}

function differentFields(actual: object, expected: object) {
  const left = new Map(Object.entries(actual))
  const right = new Map(Object.entries(expected))
  return [...new Set([...left.keys(), ...right.keys()])].filter((key) =>
    left.has(key) !== right.has(key) || !isDeepStrictEqual(left.get(key), right.get(key)),
  )
}

export default Plugin.define({
  id,
  async setup(ctx) {
    const location = { directory: ctx.location.directory }
    const baseline = structuredClone(await ctx.model.list())
    deepStrictEqual(baseline, { location, data: baseline.data })
    ok(Array.isArray(baseline.data))
    let catalog = "groups"
    let priced = outputOnly
    const providers = await ctx.provider.transform((editor) => {
      editor.list().forEach((record) => editor.remove(record.provider.id))
      if (catalog === "costs") {
        editor.add({ info: structuredClone(pricedProvider), models: structuredClone([priced, pickle]) })
        return
      }
      editor.add({ info: structuredClone(hidden), models: [model(y, "hidden", 100)] })
      ok(editor.get(y)?.models.has("hidden"))
      if (catalog === "groups") {
        editor.add({ info: structuredClone(visible), models: structuredClone(models) })
        return
      }
      editor.add({ info: structuredClone(free), models: structuredClone([older, ...priority].reverse().concat(newer)) })
      if (catalog === "mixed") editor.add({ info: structuredClone(visible), models: [structuredClone(outside)] })
    })
    async function list(expected: Model.Info[], types?: string[]) {
      const result = types ? await ctx.model.list({ types }) : await ctx.model.list()
      deepStrictEqual(result, { location, data: expected })
      return result.data.map((item) => item.id)
    }
    const calls: string[] = []
    let current = "B"
    async function register() {
      const first = await ctx.model.transform((editor) => {
        calls.push("A")
        editor.update(x, z.id, (item) => {
          strictEqual(item.name, "z")
          item.name = "A"
        })
      })
      const second = await ctx.model.transform((editor) => {
        calls.push("B")
        editor.update(x, z.id, (item) => {
          strictEqual(item.name, "A")
          item.name = "B"
        })
      })
      const third = await ctx.model.transform((editor) => {
        calls.push("C")
        strictEqual(editor.get(x, z.id)?.name, current)
      })
      return { first, second, third }
    }
    let transforms: Awaited<ReturnType<typeof register>>
    async function check(expected: string) {
      strictEqual(calls.join(""), expected)
      const data = [a, b, { ...z, name: current }].map(fromX)
      await list(data)
      await list(data)
      strictEqual(calls.join(""), expected)
      return calls.join("")
    }
    await ctx.rpc.register(definition, {
      groups: async () => [
        await list(chat),
        await list(chat, []),
        await list(chat, ["chat"]),
        await list([...image, ...chat], ["image", "unknown", "chat", "image"]),
        await list([...chat, ...image], ["chat", "image"]),
        await list([], ["unknown"]),
      ],
      free: async () => {
        catalog = "free"
        await ctx.provider.reload()
        return list([...priority, newer, older].map(fromFree))
      },
      mixed: async () => {
        catalog = "mixed"
        await ctx.provider.reload()
        return list([fromFree(newer), fromX(outside), fromFree(older), ...priority.slice().reverse().map(fromFree)])
      },
      costs: async () => {
        catalog = "costs"
        const rows = []
        for (const [candidate, expected] of [
          [outputOnly, [pickle, outputOnly]],
          [inputOnly, [inputOnly, pickle]],
          [tiered, [tiered, pickle]],
        ] as const) {
          priced = candidate
          const data = expected.map((item) => ({ ...fromFree(item), settings }))
          let stage = "provider.reload"
          try {
            await ctx.provider.reload()
            stage = "model.list"
            const result = await ctx.model.list()
            stage = "compare"
            const target = { location, data }
            if (!isDeepStrictEqual(result, target)) {
              rows.push({
                stage,
                expected: costSummary(data),
                actual: costSummary(result.data),
                fields: differentFields(result, target),
                models: data.map((item) => {
                  const actual = result.data.find((entry) => entry.id === item.id)
                  return { id: item.id, fields: actual ? differentFields(actual, item) : ["missing"] }
                }),
              })
              continue
            }
            rows.push(result.data.map((item) => item.id))
          } catch {
            rows.push({ stage, expected: costSummary(data) })
          }
        }
        return rows
      },
      reload: async () => {
        catalog = "groups"
        await ctx.provider.reload()
        transforms = await register()
        await list([a, b, { ...z, name: "B" }].map(fromX))
        calls.length = 0
        strictEqual(await ctx.model.reload(), undefined)
        return check("ABC")
      },
      disposeB: async () => {
        current = "A"
        calls.length = 0
        await transforms.second.dispose()
        return check("AC")
      },
      repeatB: async () => {
        calls.length = 0
        await transforms.second.dispose()
        return check("")
      },
      restore: async () => {
        calls.length = 0
        await transforms.third.dispose()
        await check("A")
        calls.length = 0
        current = "z"
        await transforms.first.dispose()
        await check("")
        await providers.dispose()
        const restored = await ctx.model.list()
        deepStrictEqual(restored, baseline)
        strictEqual(calls.length, 0)
        return restored.location
      },
    })
    return async () => {
      await appendFile(`${location.directory}/d49-marker`, "finalized\n")
    }
  },
})
