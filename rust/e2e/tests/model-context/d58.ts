import { deepStrictEqual, ok, rejects, strictEqual } from "node:assert"
import { appendFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin"
import { Model } from "@opencode/schema/model"
import { Provider } from "@opencode/schema/provider"
import { Schema, SchemaIssue } from "effect"

const id = "fixture.model-context.d58"
const definition = Rpc.define({
  id,
  methods: {
    baseline: { input: {}, output: {} },
    invalidDirectory: { input: {}, output: {} },
    nullLocation: { input: {}, output: {} },
    empty: { input: {}, output: {} },
    restore: { input: {}, output: {} },
  },
  events: {},
})

export default Plugin.define({
  id,
  async setup(ctx) {
    const location = { directory: ctx.location.directory }
    const originalDefault = structuredClone(await ctx.model.default())
    const original = structuredClone(await ctx.model.list())
    deepStrictEqual(original, { location, data: original.data })
    ok(Array.isArray(original.data))

    const providerID = Provider.ID.make("fixture-d58")
    const headers = { "x-fixture": "d58" }
    const provider = Schema.decodeUnknownSync(Provider.Info)({
      id: providerID, name: "D58", activation: "enabled", package: "fixture-d58", headers,
    })
    const model = (name: string, released: number) => {
      const base = Model.Info.default(providerID, Model.ID.make(name))
      return {
        ...base, name, type: "chat", time: { released },
        capabilities: { ...base.capabilities, input: ["text"], output: ["text"] },
      }
    }
    const old = model("old", 10)
    const newer = model("newer", 20)
    const expected = (item: Model.Info) => ({ ...item, package: "fixture-d58", headers })
    const calls: string[] = []
    let empty = false
    const providers = await ctx.provider.transform((editor) => {
      calls.push("provider")
      editor.list().forEach((record) => editor.remove(record.provider.id))
      if (!empty) editor.add({ info: structuredClone(provider), models: structuredClone([old, newer]) })
    })
    const models = await ctx.model.transform((editor) => {
      calls.push("model")
      if (!empty) editor.default.set(providerID, old.id)
    })
    let initial: string[]
    async function read() {
      const result = await ctx.model.default()
      deepStrictEqual(result, { location, data: empty ? null : expected(old) })
      deepStrictEqual(calls, initial)
      return result.location
    }
    const format = SchemaIssue.makeFormatterStandardSchemaV1()
    async function invalid(input: { location: unknown }, path: string[]) {
      let rejection: unknown
      try {
        await rejects(ctx.model.default(input as Parameters<typeof ctx.model.default>[0]), (error: unknown) => {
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
        deepStrictEqual(await ctx.model.list(), { location, data: [expected(newer), expected(old)] })
        deepStrictEqual(await ctx.model.default(), { location, data: expected(old) })
        ok(calls.includes("provider"))
        ok(calls.includes("model"))
        initial = [...calls]
        return read()
      },
      invalidDirectory: async () => invalid({ location: { directory: 42 } }, ["location", "directory"]),
      nullLocation: async () => invalid({ location: null }, ["location"]),
      empty: async () => {
        deepStrictEqual(calls, initial)
        empty = true
        await ctx.provider.reload()
        deepStrictEqual(await ctx.model.list(), { location, data: [] })
        deepStrictEqual(await ctx.model.default(), { location, data: null })
        initial = [...calls]
        return read()
      },
      restore: async () => {
        deepStrictEqual(calls, initial)
        await models.dispose()
        await providers.dispose()
        const restored = await ctx.model.list()
        deepStrictEqual(restored, original)
        deepStrictEqual(await ctx.model.default(), originalDefault)
        return restored.location
      },
    })
    return async () => {
      await appendFile(`${location.directory}/d58-marker`, "finalized\n")
    }
  },
})
