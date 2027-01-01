import { deepStrictEqual, ok } from "node:assert"
import { readFileSync, writeFileSync } from "node:fs"
import { appendFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin"
import { Model } from "@opencode/schema/model"
import { Provider } from "@opencode/schema/provider"
import { Schema } from "effect"

const id = "fixture.model-context.d114"
const definition = Rpc.define({
  id,
  methods: {
    questions: { input: {}, output: {} },
    choices: { input: {}, output: {} },
    levels: { input: {}, output: {} },
    duplicate: { input: {}, output: {} },
    missing: { input: {}, output: {} },
    chat: { input: {}, output: {} },
    image: { input: {}, output: {} },
    video: { input: {}, output: {} },
    variant: { input: {}, output: {} },
    denied: { input: {}, output: {} },
    noRetry: { input: {}, output: {} },
    mismatch: { input: {}, output: {} },
    foreignChoice: { input: {}, output: {} },
    incomplete: { input: {}, output: {} },
    wrongType: { input: {}, output: {} },
    outOfRange: { input: {}, output: {} },
    badKey: { input: {}, output: {} },
    emptyKey: { input: {}, output: {} },
    fractionalKey: { input: {}, output: {} },
    retry: { input: {}, output: {} },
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
      writeFileSync(`${directory}/d114-stage`, name)
    }
    stage("fixture")
    const [baseURL, data] = Schema.decodeUnknownSync(Schema.Tuple([Schema.String, Schema.String]))(
      readFileSync(`${directory}/d114-input`, "utf8").split("\n"),
    )
    stage("provider")
    const info = Schema.decodeUnknownSync(Provider.Info)({
      id: providerID,
      name: "P",
      activation: "enabled",
      package: "@opencode/ai/providers/openrouter/decisions",
      settings: { baseURL, apiKey: "fixture" },
    })
    const other = Provider.ID.make("q")
    const types = ["chat", "image", "video"] as const
    await ctx.provider.transform((editor) => {
      editor.list().forEach((entry) => editor.remove(entry.provider.id))
      editor.add({
        info: structuredClone(info),
        models: [
          { ...Model.Info.default(providerID, model.id), name: "Original", type: "decision" },
          ...types.map((type) => ({ ...Model.Info.default(providerID, Model.ID.make(type)), name: type, type })),
        ],
      })
      editor.add({
        info: Schema.decodeUnknownSync(Provider.Info)({ ...info, id: other, name: "Q" }),
        models: [{ ...Model.Info.default(other, Model.ID.make("missing")), name: "Other", type: "decision" }],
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
      const list = await ctx.model.list({ types: ["decision"] })
      deepStrictEqual(list.data.map((item) => [item.providerID, item.id, item.name]).sort(), [
        ["p", "m", name], ["q", "missing", "Other"],
      ])
    }
    async function reject(
      name: string,
      input: Request | (Omit<Request, "questions"> & { questions: readonly unknown[] }),
      expected?: Record<string, string | number>,
    ) {
      stage(`${name} request`)
      // Empty arrays deliberately exercise runtime schema validation.
      const error: unknown = await ctx.experimental.generate.decisions(input as Request).then(
        () => undefined, (reason: unknown) => reason,
      )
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
        message: "message" in error ? error.message : undefined,
      }
      const summary = Object.entries(fields).map(([key, value]) => {
        if (key === "message") return value === expected?.message ? "message=matched" : "message=other"
        if (typeof value === "number" || (typeof value === "string" && /^[A-Za-z.]{1,48}$/.test(value))) {
          return `${key}=${value}`
        }
        return `${key}=${typeof value}`
      })
      stage(`${name} rejection ${summary.join(" ")} retryAfterMs=${"retryAfterMs" in error}`)
      if (expected) {
        deepStrictEqual(Object.fromEntries(Object.entries(fields).filter(([key]) => key in expected)), expected)
        if (name === "denied" || name === "noRetry") ok(!("retryAfterMs" in error))
        if (expected.reason === "provider" && name !== "mismatch") {
          ok(!("status" in error))
          ok(!("retryAfterMs" in error))
        }
        if (name === "duplicate") {
          ok(typeof fields.message === "string" && fields.message.includes("Decision question names must be unique"))
        }
      } else {
        ok(Schema.isSchemaError(error))
      }
      return { rejected: name }
    }
    type Request = Parameters<typeof ctx.experimental.generate.decisions>[0]
    function request(text: string): Request {
      return {
        model,
        input: [
          { type: "text", text },
          { type: "json", value: { id: 7 } },
          { type: "file", data, mime: "image/png", name: "a.png" },
        ],
        questions: [
          {
            name: "pick", type: "choice", instructions: "Choose",
            choices: [{ value: true, description: "yes" }, { value: "other" }],
          },
          {
            name: "rank", type: "score", instructions: "Rank",
            levels: [{ label: "low" }, { label: "high", description: "urgent" }],
          },
          { name: "ok", type: "predicate", instructions: "Allow", criteria: { true: "allowed", false: "denied" } },
          { name: "skip", type: "predicate", instructions: "Skip" },
        ],
      }
    }
    const invalid = request("invalid")
    const predicate = { name: "same", type: "predicate", instructions: "Check" } as const
    function unsupported(type: typeof types[number]) {
      return reject(type, { ...invalid, model: { providerID, id: Model.ID.make(type) } }, {
        _tag: "Generate.UnsupportedModelError", providerID: "p", modelID: type, capability: "decision",
        message: `p/${type} is a ${type} model, not a decision model`,
      })
    }
    async function decide(text: string) {
      stage(`${text} request`)
      const result = await ctx.experimental.generate.decisions(request(text))
      stage(`${text} result`)
      const expected: unknown = JSON.parse(readFileSync(`${directory}/d114-expected.json`, "utf8"))
      deepStrictEqual(result, expected)
      return result
    }
    function invalidAnswer(name: string) {
      return reject(name, request(name), {
        _tag: "Generate.ProviderRequestError", providerID: "p", reason: "provider",
        message: "Decision answers do not match the requested questions",
      })
    }
    stage("register rpc")
    await ctx.rpc.register(definition, {
      questions: async () => {
        await catalog("Renamed")
        return reject("questions", { ...invalid, questions: [] })
      },
      choices: async () => {
        stage("dispose twice")
        await registration.dispose()
        await registration.dispose()
        await catalog("Original")
        return reject("choices", { ...invalid, questions: [{ ...predicate, type: "choice", choices: [] }] })
      },
      levels: () => reject("levels", { ...invalid, questions: [{ ...predicate, type: "score", levels: [] }] }),
      duplicate: () => reject("duplicate", { ...invalid, questions: [predicate, { ...predicate }] }, {
        _tag: "Generate.InvalidRequestError",
      }),
      missing: () => reject("missing", { ...invalid, model: { providerID, id: Model.ID.make("missing") } }, {
        _tag: "Generate.ModelNotFoundError", providerID: "p", modelID: "missing", message: "Model not found: p/missing",
      }),
      chat: () => unsupported("chat"),
      image: () => unsupported("image"),
      video: () => unsupported("video"),
      variant: () => reject("variant", { ...invalid, model: { ...model, variant: "bad" } }, {
        _tag: "Generate.InvalidRequestError", field: "model.variant", message: "Variant unavailable for p/m: bad",
      }),
      denied: () => reject("denied", request("denied"), {
        _tag: "Generate.ProviderRequestError", providerID: "p", reason: "authentication", status: 401,
        message: "fixture denied",
      }),
      noRetry: () => reject("noRetry", request("noRetry"), {
        _tag: "Generate.ProviderRequestError", providerID: "p", reason: "overloaded", status: 503,
        message: "fixture busy",
      }),
      mismatch: () => reject("mismatch", request("mismatch"), {
        _tag: "Generate.ProviderRequestError", providerID: "p", reason: "provider",
        message: "System One answers do not match the requested questions",
      }),
      foreignChoice: () => invalidAnswer("foreignChoice"),
      incomplete: () => invalidAnswer("incomplete"),
      wrongType: () => invalidAnswer("wrongType"),
      outOfRange: () => invalidAnswer("outOfRange"),
      badKey: () => invalidAnswer("badKey"),
      emptyKey: () => invalidAnswer("emptyKey"),
      fractionalKey: () => invalidAnswer("fractionalKey"),
      retry: () => decide("retry"),
      recover: () => decide("recover"),
    })
    return async () => {
      await appendFile(`${directory}/d114-marker`, "finalized\n")
    }
  },
})
