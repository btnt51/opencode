import { deepStrictEqual, ok } from "node:assert"
import { readFileSync, writeFileSync } from "node:fs"
import { appendFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin"
import { Model } from "@opencode/schema/model"
import { Provider } from "@opencode/schema/provider"
import { Schema } from "effect"

const id = "fixture.model-context.d106-http"
const definition = Rpc.define({
  id,
  methods: {
    variant: { input: {}, output: {} },
    denied: { input: {}, output: {} },
    busy: { input: {}, output: {} },
    recover: { input: {}, output: {} },
    retry: { input: {}, output: {} },
  },
  events: {},
})
const providerID = Provider.ID.make("p")
const model = { providerID, id: Model.ID.make("c") }

export default Plugin.define({
  id,
  async setup(ctx) {
    const directory = ctx.location.directory
    function stage(name: string) {
      writeFileSync(`${directory}/d106-http-stage`, name)
    }
    stage("catalog")
    const baseURL = readFileSync(`${directory}/d106-http-url`, "utf8")
    const profile = readFileSync(`${directory}/d106-http-profile`, "utf8")
    const canonical = profile === "openai-store" ? "openai" : profile
    const info = Schema.decodeUnknownSync(Provider.Info)({
      id: providerID, name: "P", activation: "enabled", package: "@opencode/ai/providers/openai-compatible",
      ...(profile === "default" ? {} : { canonical: Provider.ID.make(canonical) }),
      settings: { baseURL, apiKey: "fixture", ...(profile === "openai-store" ? { store: true } : {}) },
    })
    await ctx.provider.transform((editor) => {
      editor.list().forEach((entry) => editor.remove(entry.provider.id))
      editor.add({
        info: structuredClone(info),
        models: [{ ...Model.Info.default(providerID, model.id), name: "Chat", type: "chat" }],
      })
    })
    async function reject(prompt: "variant" | "denied" | "busy") {
      stage(`${prompt} request`)
      const error: unknown = await ctx.experimental.generate.text({
        prompt,
        model: prompt === "variant" ? { ...model, variant: "bad" } : model,
      }).then(() => undefined, (reason: unknown) => reason)
      stage(`${prompt} rejection`)
      ok(error && typeof error === "object")
      const fields = {
        _tag: "_tag" in error ? error._tag : undefined,
        message: "message" in error ? error.message : undefined,
        ...(prompt === "variant" ? {
          field: "field" in error ? error.field : undefined,
        } : {
          providerID: "providerID" in error ? error.providerID : undefined,
          reason: "reason" in error ? error.reason : undefined,
          status: "status" in error ? error.status : undefined,
        }),
      }
      const expected = prompt === "variant" ? {
        _tag: "Generate.InvalidRequestError", field: "model.variant", message: "Variant unavailable for p/c: bad",
      } : {
        _tag: "Generate.ProviderRequestError", providerID: "p",
        reason: prompt === "denied" ? "authentication" : "overloaded",
        status: prompt === "denied" ? 401 : 503,
        message: `fixture ${prompt}`,
      }
      const actual = new Map<string, unknown>(Object.entries(fields))
      const mismatches = Object.entries(expected).filter(([key, value]) => actual.get(key) !== value).map(([key]) => key)
      stage(`${prompt} fields ${mismatches.join(",")}`)
      deepStrictEqual(fields, expected)
      return { rejected: prompt }
    }
    async function generate(prompt: string) {
      stage(`${prompt} request`)
      const result = await ctx.experimental.generate.text({ model, prompt })
      stage(`${prompt} result`)
      deepStrictEqual(result, { text: "ok" })
      return result
    }
    stage("register rpc")
    await ctx.rpc.register(definition, {
      variant: () => reject("variant"),
      denied: () => reject("denied"),
      busy: () => reject("busy"),
      recover: () => generate("recover"),
      retry: () => generate("retry"),
    })
    return async () => {
      await appendFile(`${directory}/d106-http-marker`, "finalized\n")
    }
  },
})
