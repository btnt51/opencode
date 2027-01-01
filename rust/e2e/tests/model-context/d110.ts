import { deepStrictEqual, ok } from "node:assert"
import { readFileSync, writeFileSync } from "node:fs"
import { appendFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin"
import { Model } from "@opencode/schema/model"
import { Provider } from "@opencode/schema/provider"
import { Schema } from "effect"

const id = "fixture.model-context.d110"
const definition = Rpc.define({
  id,
  methods: {
    zero: { input: {}, output: {} },
    fraction: { input: {}, output: {} },
    invalidData: { input: {}, output: {} },
    aspect: { input: {}, output: {} },
    variant: { input: {}, output: {} },
    missing: { input: {}, output: {} },
    chat: { input: {}, output: {} },
    video: { input: {}, output: {} },
    decision: { input: {}, output: {} },
    denied: { input: {}, output: {} },
    retry: { input: {}, output: {} },
    noRetry: { input: {}, output: {} },
    persistent: { input: {}, output: {} },
    seconds: { input: {}, output: {} },
    milliseconds: { input: {}, output: {} },
    recover: { input: {}, output: {} },
  },
  events: {},
})
const providerID = Provider.ID.make("p")
const model = { providerID, id: Model.ID.make("m") }

export default Plugin.define({
  id,
  async setup(ctx) {
    const directory = ctx.location.directory
    function stage(name: string) {
      writeFileSync(`${directory}/d110-stage`, name)
    }
    stage("fixture")
    const [baseURL, blue] = Schema.decodeUnknownSync(Schema.Tuple([Schema.String, Schema.String]))(
      readFileSync(`${directory}/d110-input`, "utf8").split("\n"),
    )
    const mime = "image/png"
    stage("provider")
    const info = Schema.decodeUnknownSync(Provider.Info)({
      id: providerID,
      name: "P",
      activation: "enabled",
      package: "@opencode/ai/providers/xai/images",
      settings: { baseURL, apiKey: "fixture" },
    })
    const other = Provider.ID.make("q")
    const types = ["chat", "video", "decision"] as const
    await ctx.provider.transform((editor) => {
      editor.list().forEach((entry) => editor.remove(entry.provider.id))
      editor.add({
        info: structuredClone(info),
        models: [
          { ...Model.Info.default(providerID, model.id), name: "Original", type: "image" },
          ...types.map((type) => ({ ...Model.Info.default(providerID, Model.ID.make(type)), name: type, type })),
        ],
      })
      editor.add({
        info: Schema.decodeUnknownSync(Provider.Info)({ ...info, id: other, name: "Q" }),
        models: [{ ...Model.Info.default(other, Model.ID.make("missing")), name: "Other", type: "image" }],
      })
    })
    stage("transform")
    const registration = await ctx.model.transform((editor) => {
      editor.update(providerID, model.id, (item) => {
        item.name = "Renamed"
        item.modelID = Model.ID.make("mapped")
      })
    })
    async function catalog(name: string) {
      stage(`catalog ${name}`)
      const list = await ctx.model.list({ types: ["image"] })
      deepStrictEqual(list.data.map((item) => [item.providerID, item.id, item.name]).sort(), [
        ["p", "m", name], ["q", "missing", "Other"],
      ])
    }
    async function reject(
      name: string,
      input: Parameters<typeof ctx.experimental.generate.image>[0],
      expected?: Record<string, string | number>,
    ) {
      stage(`${name} request`)
      const error: unknown = await ctx.experimental.generate.image(input).then(() => undefined, (reason: unknown) => reason)
      stage(`${name} rejection`)
      ok(error && typeof error === "object")
      const fields = {
        _tag: "_tag" in error ? error._tag : undefined,
        field: "field" in error ? error.field : undefined,
        providerID: "providerID" in error ? error.providerID : undefined,
        modelID: "modelID" in error ? error.modelID : undefined,
        capability: "capability" in error ? error.capability : undefined,
        reason: "reason" in error ? error.reason : undefined,
        status: "status" in error ? error.status : undefined,
        retryAfterMs: "retryAfterMs" in error ? error.retryAfterMs : undefined,
        message: "message" in error ? error.message : undefined,
      }
      const summary = Object.entries(fields).map(([key, value]) => {
        if (key === "message") return value === expected?.message ? "message=matched" : "message=other"
        if (typeof value === "number" || (typeof value === "string" && /^[A-Za-z.]{1,48}$/.test(value))) {
          return `${key}=${value}`
        }
        return `${key}=${typeof value}`
      })
      stage(`${name} rejection ${summary.join(" ")}`)
      if (expected) {
        deepStrictEqual(Object.fromEntries(Object.entries(fields).filter(([key]) => key in expected)), expected)
        if (name === "denied" || name === "noRetry") ok(!("retryAfterMs" in error))
      } else {
        ok(Schema.isSchemaError(error))
      }
    }
    async function generate(prompt: string) {
      stage(`${prompt} request`)
      const result = await ctx.experimental.generate.image({ model, prompt })
      stage(`${prompt} result`)
      deepStrictEqual(result, { images: [{ type: "image", data: blue, mime }] })
      return result
    }
    async function check(...args: Parameters<typeof reject>) {
      await reject(...args)
      return generate(`after-${args[0]}`)
    }
    const request = { model, prompt: "invalid" }
    function unsupported(type: typeof types[number]) {
      return check(type, { ...request, model: { providerID, id: Model.ID.make(type) } }, {
        _tag: "Generate.UnsupportedModelError", providerID: "p", modelID: type, capability: "image",
        message: `p/${type} is a ${type} model, not a image model`,
      })
    }
    async function overloaded(prompt: string, message: string, retryAfterMs?: number) {
      await reject(prompt, { model, prompt }, {
        _tag: "Generate.ProviderRequestError", providerID: "p", reason: "overloaded", status: 503,
        message, ...(retryAfterMs === undefined ? {} : { retryAfterMs }),
      })
      return { rejected: true }
    }
    stage("register rpc")
    await ctx.rpc.register(definition, {
      zero: async () => {
        await catalog("Renamed")
        return check("zero", { ...request, n: 0 })
      },
      fraction: async () => {
        stage("dispose twice")
        await registration.dispose()
        await registration.dispose()
        await catalog("Original")
        return check("fraction", { ...request, n: 1.5 })
      },
      invalidData: () => check("invalidData", { ...request, images: [{ mime, data: "!!!!" }] }),
      aspect: () => check("aspect", { ...request, aspect: "-1:2" }),
      variant: () => check("variant", { ...request, model: { ...model, variant: "bad" } }, {
        _tag: "Generate.InvalidRequestError", field: "model.variant", message: "Variant unavailable for p/m: bad",
      }),
      missing: () => check("missing", { ...request, model: { providerID, id: Model.ID.make("missing") } }, {
        _tag: "Generate.ModelNotFoundError", providerID: "p", modelID: "missing", message: "Model not found: p/missing",
      }),
      chat: () => unsupported("chat"),
      video: () => unsupported("video"),
      decision: () => unsupported("decision"),
      denied: () => check("denied", { model, prompt: "denied" }, {
        _tag: "Generate.ProviderRequestError", providerID: "p", reason: "authentication", status: 401,
        message: "fixture denied",
      }),
      retry: () => generate("retry"),
      noRetry: () => overloaded("noRetry", "fixture busy"),
      persistent: () => overloaded("persistent", "fixture busy 4"),
      seconds: () => overloaded("seconds", "fixture busy", 2000),
      milliseconds: () => overloaded("milliseconds", "fixture busy", 13),
      recover: () => generate("after-noRetry"),
    })
    return async () => {
      await appendFile(`${directory}/d110-marker`, "finalized\n")
    }
  },
})
