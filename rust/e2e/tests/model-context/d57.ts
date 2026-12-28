import { appendFile } from "node:fs/promises"
import { isDeepStrictEqual } from "node:util"
import { Plugin, Rpc } from "@opencode/plugin"
import { Model } from "@opencode/schema/model"
import { Provider } from "@opencode/schema/provider"
import { Schema } from "effect"

const id = "fixture.model-context.d57"
const definition = Rpc.define({
  id,
  methods: {
    matrix: { input: {}, output: {} },
    reload: { input: {}, output: {} },
    disposeB: { input: {}, output: {} },
    repeatB: { input: {}, output: {} },
    disposeC: { input: {}, output: {} },
    disposeA: { input: {}, output: {} },
    restore: { input: {}, output: {} },
  },
  events: {},
})

const info = Schema.decodeUnknownSync(Provider.Info)
const x = Provider.ID.make("fixture-d57")
const y = Provider.ID.make("fixture-d57-hidden")
const free = Provider.ID.make("opencode")
const headers = { "x-fixture": "d57", "x-shared": "provider" }
const provider = (id: typeof x) => info({ id, name: id, activation: "enabled", package: "fixture-d57", headers })
const hidden = info({ id: y, name: "Y", activation: "auto", package: "", integrationID: "fixture-d57-unavailable" })

function chat(name: string, released: number, input: string[], output: string[], providerID = x): Model.Info {
  const base = Model.Info.default(providerID, Model.ID.make(name))
  return {
    ...base, name, type: "chat", time: { released },
    capabilities: { ...base.capabilities, input, output },
  }
}

const badInput = chat("bad-input", 60, ["image"], ["text"])
const badOutput = chat("bad-output", 50, ["text"], ["image"])
const text = { ...chat("text", 40, ["image", "text/plain"], ["image", "text/plain"]), headers: { "x-shared": "model" } }
const empty = chat("empty", 30, [], [])
const old = chat("old", 20, ["text"], ["text"])
const emptyInputImage = chat("empty-input-image", 30, [], ["image"])
const emptyOutputImage = chat("empty-output-image", 30, ["image"], [])
const emptyInputText = chat("empty-input-text", 30, [], ["text/plain"])
const emptyOutputText = chat("empty-output-text", 30, ["text/plain"], [])
const opaque = chat("opaque", 10, ["image"], ["image"])
const disabled = { ...chat("disabled", 80, [], []), enabled: false }
const image = { ...chat("image", 90, [], []), type: "image" }
const unavailable = chat("hidden", 100, [], [], y)
const priority = chat("big-pickle", 1, [], [], free)
const newer = chat("newer", 2, [], [], free)
const normal = [badInput, badOutput, text, empty, old, opaque]
const expected = (item: Model.Info) => ({
  ...item, package: "fixture-d57", headers: { ...headers, ...item.headers },
})

export default Plugin.define({
  id,
  async setup(ctx) {
    const location = { directory: ctx.location.directory }
    const original = structuredClone(await ctx.model.list())
    const originalDefault = structuredClone(await ctx.model.default())
    let catalog = "empty"
    let candidate = emptyInputImage
    const providers = await ctx.provider.transform((editor) => {
      editor.list().forEach((record) => editor.remove(record.provider.id))
      if (catalog === "empty") return
      if (catalog === "pair") {
        editor.add({ info: provider(x), models: structuredClone([old, candidate]) })
        return
      }
      if (catalog === "free") {
        editor.add({ info: provider(free), models: structuredClone([newer, priority]) })
        return
      }
      const models = catalog === "none" ? [badOutput, badInput]
        : catalog === "arrays" ? [empty] : [old, disabled, opaque, image, empty, text, badInput, badOutput]
      editor.add({ info: provider(x), models: structuredClone(models) })
      editor.add({ info: structuredClone(hidden), models: structuredClone([unavailable]) })
    })
    async function read(items: Model.Info[], chosen: Model.Info | null) {
      const result = await ctx.model.default()
      const list = await ctx.model.list()
      return {
        ids: list.data.map((item) => item.id),
        chosen: result.data?.id ?? null,
        hasData: Object.hasOwn(result, "data"),
        listMatches: isDeepStrictEqual(list, { location, data: items.map(expected) }),
        defaultMatches: isDeepStrictEqual(result, { location, data: chosen ? expected(chosen) : null }),
      }
    }
    const calls: string[] = []
    let selectionsMatch = true
    let current = opaque.id
    async function register() {
      const a = await ctx.model.transform((editor) => {
        calls.push("A")
        const result = editor.default.set(x, old.id)
        selectionsMatch &&= result === undefined
      })
      const b = await ctx.model.transform((editor) => {
        calls.push("B")
        selectionsMatch &&= isDeepStrictEqual(editor.default.get(), { providerID: x, modelID: old.id })
        const result = editor.default.set(x, opaque.id)
        selectionsMatch &&= result === undefined
      })
      const c = await ctx.model.transform((editor) => {
        calls.push("C")
        selectionsMatch &&= isDeepStrictEqual(editor.default.get(), { providerID: x, modelID: current })
      })
      return { a, b, c }
    }
    let transforms: Awaited<ReturnType<typeof register>>
    async function check(chosen: Model.Info) {
      const journal = calls.join("")
      const reads = [await read(normal, chosen), await read(normal, chosen)]
      const stable = calls.join("") === journal
      calls.length = 0
      return { journal, reads, selectionsMatch, stable }
    }
    await ctx.rpc.register(definition, {
      matrix: async () => {
        const rows = [await read([], null)]
        catalog = "none"
        await ctx.provider.reload()
        rows.push(await read([badInput, badOutput], null))
        catalog = "arrays"
        await ctx.provider.reload()
        rows.push(await read([empty], empty))
        catalog = "pair"
        for (const [model, chosen] of [
          [emptyInputImage, old],
          [emptyOutputImage, old],
          [emptyInputText, emptyInputText],
          [emptyOutputText, emptyOutputText],
        ] as const) {
          candidate = model
          await ctx.provider.reload()
          rows.push(await read([model, old], chosen))
        }
        catalog = "free"
        await ctx.provider.reload()
        rows.push(await read([priority, newer], priority))
        catalog = "normal"
        await ctx.provider.reload()
        rows.push(await read(normal, text))
        for (const [providerID, modelID] of [
          [x, Model.ID.make("missing")], [x, disabled.id], [y, unavailable.id], [x, image.id],
        ] as const) {
          let applied = false
          const invalid = await ctx.model.transform((editor) => {
            applied = editor.default.set(providerID, modelID) === undefined
          })
          const row = { ...await read(normal, text), applied }
          rows.push(row)
          await invalid.dispose()
        }
        return rows
      },
      reload: async () => {
        transforms = await register()
        calls.length = 0
        const result = await ctx.model.reload()
        return { ...await check(opaque), isUndefined: result === undefined }
      },
      disposeB: async () => {
        current = old.id
        await transforms.b.dispose()
        return check(old)
      },
      repeatB: async () => {
        await transforms.b.dispose()
        return check(old)
      },
      disposeC: async () => {
        await transforms.c.dispose()
        return check(old)
      },
      disposeA: async () => {
        await transforms.a.dispose()
        return check(text)
      },
      restore: async () => {
        await providers.dispose()
        const restored = await ctx.model.list()
        const chosen = await ctx.model.default()
        return isDeepStrictEqual(restored, original) && isDeepStrictEqual(chosen, originalDefault) && calls.length === 0
      },
    })
    return async () => {
      await appendFile(`${location.directory}/d57-marker`, "finalized\n")
    }
  },
})
