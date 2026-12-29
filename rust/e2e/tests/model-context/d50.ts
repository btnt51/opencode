import { deepStrictEqual, ok, rejects, strictEqual } from "node:assert"
import { appendFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin"
import { Model } from "@opencode/schema/model"
import { Provider } from "@opencode/schema/provider"
import { Schema, SchemaIssue } from "effect"

const id = "fixture.model-context.d50"
const definition = Rpc.define({
  id,
  methods: {
    baseline: { input: {}, output: {} },
    invalidItem: { input: {}, output: {} },
    nullTypes: { input: {}, output: {} },
    restore: { input: {}, output: {} },
  },
  events: {},
})

export default Plugin.define({
  id,
  async setup(ctx) {
    const location = { directory: ctx.location.directory }
    const original = structuredClone(await ctx.model.list())
    deepStrictEqual(original, { location, data: original.data })
    ok(Array.isArray(original.data))

    const providerID = Provider.ID.make("fixture-d50")
    const headers = { "x-fixture": "d50" }
    const provider = Schema.decodeUnknownSync(Provider.Info)({
      id: providerID, name: "D50", activation: "enabled", package: "fixture-d50", headers,
    })
    const model = (type: string) => ({
      ...Model.Info.default(providerID, Model.ID.make(type)), type, name: type,
    })
    const chat = model("chat")
    const image = model("image")
    const calls: string[] = []
    const providers = await ctx.provider.transform((editor) => {
      calls.push("provider")
      editor.list().forEach((record) => editor.remove(record.provider.id))
      editor.add({ info: structuredClone(provider), models: structuredClone([chat, image]) })
    })
    const models = await ctx.model.transform((editor) => {
      calls.push("model")
      editor.update(providerID, chat.id, (item) => {
        item.name = "renamed"
      })
    })
    const expected = { ...chat, name: "renamed", package: "fixture-d50", headers }
    let initial: string[]
    async function read() {
      const result = await ctx.model.list()
      deepStrictEqual(result, { location, data: [expected] })
      deepStrictEqual(calls, initial)
      deepStrictEqual(await ctx.model.list({ types: ["image"] }), {
        location, data: [{ ...image, package: "fixture-d50", headers }],
      })
      deepStrictEqual(calls, initial)
      deepStrictEqual(await ctx.model.list({ types: ["unknown"] }), { location, data: [] })
      deepStrictEqual(calls, initial)
      return result.location
    }
    const format = SchemaIssue.makeFormatterStandardSchemaV1()
    async function invalid(types: unknown, path: (string | number)[]) {
      let rejection: unknown
      try {
        await rejects(ctx.model.list({ types } as Parameters<typeof ctx.model.list>[0]), (error: unknown) => {
          rejection = error
          ok(Schema.isSchemaError(error))
          strictEqual(error._tag, "SchemaError")
          ok(error.message.trim().length > 0)
          const issues = format(error.issue).issues
          ok(issues.some((issue) => issue.message.trim().length > 0 && Bun.deepEquals(issue.path, path, true)))
          return true
        })
      } catch {
        const error = rejection
        const tag = error && typeof error === "object" && "_tag" in error ? error._tag : null
        const message = error && typeof error === "object" && "message" in error ? error.message : null
        return {
          tag: typeof tag === "string" ? tag : null,
          message: typeof message === "string" ? message.slice(0, 250).split(/\r?\n/, 1)[0] : null,
          paths: Schema.isSchemaError(error) ? format(error.issue).issues.map((issue) => issue.path) : [],
        }
      }
      deepStrictEqual(calls, initial)
      return read()
    }
    await ctx.rpc.register(definition, {
      baseline: async () => {
        deepStrictEqual(await ctx.model.list(), { location, data: [expected] })
        ok(calls.includes("provider"))
        ok(calls.includes("model"))
        initial = [...calls]
        return read()
      },
      invalidItem: async () => invalid(["chat", 42], ["types", 1]),
      nullTypes: async () => invalid(null, ["types"]),
      restore: async () => {
        await models.dispose()
        deepStrictEqual(await ctx.model.list(), { location, data: [{ ...chat, package: "fixture-d50", headers }] })
        await providers.dispose()
        const restored = await ctx.model.list()
        deepStrictEqual(restored, original)
        return restored.location
      },
    })
    return async () => {
      await appendFile(`${location.directory}/d50-marker`, "finalized\n")
    }
  },
})
