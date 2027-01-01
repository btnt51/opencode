export * as Generate from "./generate.js"

import { LLM, LLMClient, AIError, Decision, DecisionClient, Image, ImageClient, LanguageModel, Media } from "@opencode/ai"
import { Clock, Context, Duration, Effect, Layer, Pull, Schedule, Schema } from "effect"
import { makeLocationNode } from "@opencode/util/effect/app-node"
import { RequestExecutor } from "@opencode/ai/route"
import { Money } from "@opencode/schema/money"
import { SessionID } from "@opencode/schema/session-id"
import type { DecisionRequest, DecisionResult, ImageRequest, ImageResult } from "@opencode/schema/generate"
import { Npm } from "@opencode/util/npm"
import { Provider } from "./provider.js"
import { Integration } from "./integration.js"
import { llmClient, requestExecutor } from "./effect/app-node-platform.js"
import { ModelResolver } from "./model-resolver.js"
import { Model } from "./model.js"

export interface TextInput {
  readonly prompt: string
  readonly model?: Model.Ref
}

export class ModelSelectionError extends Schema.TaggedError<ModelSelectionError>()("Generate.ModelSelectionError", {
  message: Schema.String,
}) {
  declare readonly cause?: ModelResolver.ModelInitializationError
  declare readonly unresolved?: Model.Ref

  static missing(ref: Model.Ref) {
    const error = new ModelSelectionError({ message: `Model unavailable: ${ref.providerID}/${ref.id}` })
    return Object.defineProperty(error, "unresolved", { value: ref })
  }

  static fromResolution(cause: ModelResolver.Error) {
    // Keep the resolver failure available to plugins without changing the serialized service error.
    const error = new ModelSelectionError({ message: cause.message })
    if (cause._tag === "SessionRunnerModel.ModelInitializationError")
      Object.defineProperty(error, "cause", { value: cause })
    return error
  }
}

export class InvalidRequestError extends Schema.TaggedError<InvalidRequestError>()("Generate.InvalidRequestError", {
  message: Schema.String,
  field: Schema.optional(Schema.String),
}) {}

export class ModelNotFoundError extends Schema.TaggedError<ModelNotFoundError>()("Generate.ModelNotFoundError", {
  providerID: Schema.String,
  modelID: Schema.String,
  message: Schema.String,
}) {}

export class UnsupportedModelError extends Schema.TaggedError<UnsupportedModelError>()(
  "Generate.UnsupportedModelError",
  {
    providerID: Schema.String,
    modelID: Schema.String,
    capability: Schema.String,
    message: Schema.String,
  },
) {}

export const pluginSelectionError = Effect.fnUntraced(function* (models: Model.Interface, error: ModelSelectionError) {
  if (error.cause?._tag === "SessionRunnerModel.ModelInitializationError")
    return yield* new InvalidRequestError({ message: error.message, field: "model" })
  const ref = error.unresolved
  if (!ref) return yield* error
  return yield* missing(models, ref, "chat")
})

const missing = Effect.fnUntraced(function* (models: Model.Interface, ref: Model.Ref, capability: "chat" | "image" | "decision") {
  const other = (yield* models.available(["chat", "image", "video", "decision"])).find(
    (model) => model.providerID === ref.providerID && model.id === ref.id,
  )
  if (other)
    return yield* new UnsupportedModelError({
      providerID: ref.providerID,
      modelID: ref.id,
      capability,
      message: `${ref.providerID}/${ref.id} is a ${other.type ?? "chat"} model, not a ${capability} model`,
    })
  return yield* new ModelNotFoundError({
    providerID: ref.providerID,
    modelID: ref.id,
    message: `Model not found: ${ref.providerID}/${ref.id}`,
  })
})

export class UnavailableError extends Schema.TaggedError<UnavailableError>()("Generate.UnavailableError", {
  message: Schema.String,
  service: Schema.optional(Schema.String),
}) {}

export const ProviderFailure = Schema.Literals([
  "authentication",
  "rate_limit",
  "content_filter",
  "invalid_request",
  "overloaded",
  "provider",
])

/** The provider rejected or failed the request after it was sent. */
export class ProviderRequestError extends Schema.TaggedError<ProviderRequestError>()("Generate.ProviderRequestError", {
  providerID: Schema.String,
  reason: ProviderFailure,
  message: Schema.String,
  status: Schema.optional(Schema.Int),
  retryAfterMs: Schema.optional(Schema.Int),
}) {}

export type MediaError =
  | ModelNotFoundError
  | UnsupportedModelError
  | InvalidRequestError
  | ProviderRequestError
  | UnavailableError

export type ImageError = MediaError

export type Error = ModelSelectionError | UnavailableError

export interface Interface {
  readonly pluginText?: (input: TextInput) => Effect.Effect<string, MediaError>
  readonly decisions?: (input: DecisionRequest) => Effect.Effect<DecisionResult, MediaError>
  readonly image?: (input: ImageRequest) => Effect.Effect<ImageResult, ImageError>
  readonly text: (input: TextInput) => Effect.Effect<string, Error>
}

export class Service extends Context.Service<Service, Interface>()("@opencode/Generate") {}

export const layer = Layer.effect(
  Service,
  Effect.gen(function* () {
    const llm = yield* LLMClient.Service
    const resolver = yield* ModelResolver.Service

    const runText = Effect.fn("Generate.text")(function* (input: TextInput) {
      const resolved = yield* resolver.resolve(input.model).pipe(
        Effect.catchTag(
          [
            "SessionRunnerModel.VariantUnavailableError",
            "SessionRunnerModel.UnsupportedPackageError",
            "SessionRunnerModel.ModelConfigurationError",
            "SessionRunnerModel.ModelInitializationError",
            "SessionRunnerModel.UnresolvedProviderVariablesError",
            "SessionRunnerModel.UnsupportedCompactionError",
          ],
          (error) => {
            const mapped: Error = input.model
              ? ModelSelectionError.fromResolution(error)
              : new UnavailableError({ message: error.message, service: error.providerID })
            return Effect.fail(mapped)
          },
        ),
      )
      if (!resolved && input.model) return yield* ModelSelectionError.missing(input.model)
      if (!resolved)
        return yield* new ModelSelectionError({
          message: "No model specified and no supported model is available",
        })
      const response = yield* llm.generate(LLM.request({ model: resolved.model, prompt: input.prompt })).pipe(
        Effect.mapError(
          (error: AIError) =>
            new UnavailableError({
              message: error.message,
              service: resolved.ref.providerID,
            }),
        ),
      )
      return response.text
    })

    const text: Interface["text"] = (input) =>
      runText(input).pipe(
        Effect.catchTag(
          "Integration.Authorization",
          () =>
            new UnavailableError({
              message: "Generation credentials are unavailable",
            }),
        ),
      )

    return Service.of({ text })
  }),
)

// Keep the text-only layer available to consumers without a media transport.
const withMedia = Layer.effect(
  Service,
  Effect.gen(function* () {
    const text = yield* Service
    const models = yield* Model.Service
    const resolver = yield* ModelResolver.Service
    const llm = yield* LLMClient.Service
    const pluginText = Effect.fn("Generate.pluginText")(function* (input: TextInput) {
      const resolved = yield* resolver.resolve(input.model).pipe(
        Effect.mapError((error) => {
          if (error._tag === "Integration.Authorization") return error
          return input.model
            ? resolutionError(input.model, "chat", error)
            : new UnavailableError({ message: error.message, service: error.providerID })
        }),
        Effect.catchTag(
          "Integration.Authorization",
          () => new UnavailableError({ message: "Generation credentials are unavailable" }),
        ),
      )
      if (!resolved && input.model) return yield* missing(models, input.model, "chat")
      if (!resolved)
        return yield* new UnavailableError({ message: "No model specified and no supported model is available" })
      const request = LLM.request({
        model: pluginTextModel(resolved.model),
        prompt: input.prompt,
        http: { headers: { "x-opencode-session": SessionID.create() } },
      })
      const response = yield* llm.generate(request).pipe(
        retryOneShot,
        Effect.mapError((error) => providerError(resolved.ref, error)),
      )
      return response.text
    })
    const resolveImage = yield* ModelResolver.makeImageResolver
    const resolveDecision = yield* ModelResolver.makeDecisionResolver
    const decisionClient = yield* DecisionClient.Service
    const images = yield* ImageClient.Service
    const executor = yield* RequestExecutor.Service
    const image = Effect.fn("Generate.image")(function* (input: ImageRequest) {
      const model = yield* resolveImage(input.model).pipe(
        Effect.mapError((error) => resolutionError(input.model, "image", error)),
        Effect.catchTag(
          "Integration.Authorization",
          () => new UnavailableError({ message: "Generation credentials are unavailable" }),
        ),
      )
      if (!model) return yield* missing(models, input.model, "image")
      const response = yield* Image.generate({
        model,
        prompt: input.prompt,
        images: input.images?.map((file) => Media.base64(file.data, file.mime)),
        n: input.n,
        aspectRatio: input.aspect,
        providerOptions: imageOptions(model.provider, input.resolution),
      }).pipe(
        Effect.provideService(ImageClient.Service, images),
        retryOneShot,
        Effect.mapError((error) => providerError(input.model, error)),
      )
      const outputs = yield* Effect.forEach(response.images, (asset) =>
        asset.materialize().pipe(
          Effect.flatMap((image) =>
            image.base64().pipe(Effect.map((data) => ({ type: "image" as const, data, mime: image.mediaType }))),
          ),
          Effect.provideService(RequestExecutor.Service, executor),
          Effect.mapError((error) => providerError(input.model, error)),
        ),
      )
      const usage = response.usage?.type === "tokens" ? response.usage : undefined
      return {
        images: outputs,
        ...(usage?.input === undefined && usage?.output === undefined
          ? {}
          : { tokens: { input: usage.input, output: usage.output } }),
        ...(response.providerMetadata ? { native: response.providerMetadata } : {}),
      } satisfies ImageResult
    })

    const decisions = Effect.fn("Generate.decisions")(function* (input: DecisionRequest) {
      const model = yield* resolveDecision(input.model).pipe(
        Effect.mapError((error) => resolutionError(input.model, "decision", error)),
        Effect.catchTag(
          "Integration.Authorization",
          () => new UnavailableError({ message: "Generation credentials are unavailable" }),
        ),
      )
      if (!model) return yield* missing(models, input.model, "decision")
      const response = yield* Decision.generate({
        model,
        input: input.input.map((part) =>
          part.type === "file"
            ? { type: "media" as const, media: Media.base64(part.data, part.mime), filename: part.name }
            : part,
        ),
        questions: input.questions,
      }).pipe(
        Effect.provideService(DecisionClient.Service, decisionClient),
        retryOneShot,
        Effect.mapError((error) => providerError(input.model, error)),
      )
      const usage = response.usage
      return {
        answers: response.answers,
        ...(usage?.cost === undefined ? {} : { cost: Money.USD.make(usage.cost) }),
        ...(usage?.inputTokens === undefined && usage?.outputTokens === undefined
          ? {}
          : { tokens: { input: usage.inputTokens, output: usage.outputTokens } }),
        ...(response.providerMetadata ? { native: response.providerMetadata } : {}),
      } satisfies DecisionResult
    })

    return Service.of({ text: text.text, pluginText, image, decisions })
  }),
).pipe(Layer.provide(layer), Layer.provide([ImageClient.layer, DecisionClient.layer]))

function pluginTextModel(model: LanguageModel) {
  // OpenAI-compatible routes share the chat protocol, but strict hosts reject the store field.
  if (model.route.protocol !== "openai-chat" || model.compatibility?.supportsStore !== undefined) return model
  const provider = model.provider.toLowerCase()
  const url = (model.route.endpoint.baseURL ?? "").toLowerCase()
  const supportsStore =
    provider === "openai" ||
    provider === "azure" ||
    url.includes("api.openai.com") ||
    url.includes(".openai.azure.com") ||
    url.includes(".cognitiveservices.azure.com") ||
    url.includes(".services.ai.azure.com")
  return LanguageModel.update(model, { compatibility: { ...model.compatibility, supportsStore } })
}

function imageOptions(provider: string, resolution: string | undefined) {
  if (resolution === undefined) return undefined
  if (provider !== "xai") return { resolution }
  const tier = /^(\d+(?:\.\d+)?)k$/i.exec(resolution)
  return { resolution: Number(tier?.[1] ?? 1) < 1.5 ? "1k" : "2k" }
}

// A generation can be billed per attempt. Only retry failures known to precede execution.
const NOT_SENT_CODES = new Set(["ECONNREFUSED", "ENOTFOUND", "EAI_AGAIN"])

const notRun = (error: AIError) => {
  const override = error.reason.http?.headers["x-should-retry"]
  if (override === "true") return true
  if (override === "false") return false
  const reason = error.reason
  if (reason._tag === "RateLimit") return true
  if (reason._tag === "ProviderInternal") return reason.http?.status === 503 || reason.http?.status === 529
  if (reason._tag === "Transport")
    return reason.delivery === "not-sent" || (reason.code !== undefined && NOT_SENT_CODES.has(reason.code))
  return false
}

const UNREACHABLE_CODES = new Set(["ENOTFOUND", "EAI_AGAIN", "ENETUNREACH", "EHOSTUNREACH", "ENETDOWN"])

const oneShotSchedule: Schedule.Schedule<unknown, AIError> = Schedule.min([
  Schedule.exponential("2 seconds"),
  Schedule.spaced("10 seconds"),
]).pipe(
  Schedule.jittered,
  Schedule.setInputType<AIError>(),
  Schedule.modifyDelay(({ input, duration }) => {
    const reason = input.reason
    const minimum =
      reason._tag === "RateLimit" || reason._tag === "ProviderInternal"
        ? Math.min(reason.retryAfterMs ?? 0, Duration.toMillis("15 minutes"))
        : 0
    return Effect.succeed(Duration.millis(Math.ceil(Math.max(minimum, Duration.toMillis(duration)))))
  }),
)

const unreachableSchedule: Schedule.Schedule<unknown, AIError> = Schedule.max([
  Schedule.min([Schedule.exponential("2 seconds"), Schedule.spaced("30 seconds")]),
  Schedule.during("1 hour"),
]).pipe(
  Schedule.jittered,
  Schedule.setInputType<AIError>(),
  Schedule.modifyDelay(({ duration }) =>
    Effect.succeed(Duration.millis(Math.min(Math.ceil(Duration.toMillis(duration)), 30_000))),
  ),
)

const retryOneShot = <A, R>(effect: Effect.Effect<A, AIError, R>) =>
  Effect.gen(function* () {
    // Keep independent backoffs for network outages and provider failures, with one shared retry limit.
    const general = yield* Schedule.toStep(oneShotSchedule)
    const unreachable = yield* Schedule.toStep(unreachableSchedule)
    for (let retries = 0; ; retries++) {
      const result = yield* Effect.result(effect)
      if (result._tag === "Success") return result.success
      if (retries >= 3 || !notRun(result.failure)) return yield* result.failure
      const reason = result.failure.reason
      const offline = reason._tag === "Transport" && reason.code !== undefined && UNREACHABLE_CODES.has(reason.code)
      const now = yield* Clock.currentTimeMillis
      const next = yield* (offline ? unreachable : general)(now, result.failure).pipe(
        Pull.catchDone(() => Effect.succeed(undefined)),
      )
      if (!next) return yield* result.failure
      yield* Effect.sleep(next[1])
    }
  })

function resolutionError(ref: Model.Ref, type: string, error: ModelResolver.Error) {
  if (error._tag === "Integration.Authorization") return error
  if (error._tag === "SessionRunnerModel.VariantUnavailableError")
    return new InvalidRequestError({ message: error.message, field: "model.variant" })
  if (error._tag === "SessionRunnerModel.UnsupportedPackageError")
    return new UnsupportedModelError({
      providerID: ref.providerID,
      modelID: ref.id,
      capability: type,
      message: `${ref.providerID}/${ref.id} has no ${type} API opencode can call (package ${error.package})`,
    })
  return new InvalidRequestError({ message: error.message, field: "model" })
}

function providerError(ref: Model.Ref, error: AIError) {
  const reason = error.reason
  if (reason._tag === "InvalidRequest" && reason.http === undefined)
    return new InvalidRequestError({ message: reason.message })
  if (reason._tag === "UnsupportedOperation") return new InvalidRequestError({ message: reason.message })
  const status = "http" in reason ? reason.http?.status : undefined
  const retryAfterMs = "retryAfterMs" in reason ? reason.retryAfterMs : undefined
  return new ProviderRequestError({
    providerID: ref.providerID,
    reason: failureReason(reason._tag, status),
    message: reason.message,
    ...(status === undefined ? {} : { status }),
    ...(retryAfterMs === undefined ? {} : { retryAfterMs }),
  })
}

function failureReason(tag: AIError["reason"]["_tag"], status: number | undefined): typeof ProviderFailure.Type {
  if (tag === "Authentication") return "authentication"
  if (tag === "RateLimit" || tag === "QuotaExceeded") return "rate_limit"
  if (tag === "ContentPolicy") return "content_filter"
  if (tag === "InvalidRequest") return "invalid_request"
  if (tag === "ProviderInternal" && (status === 503 || status === 529)) return "overloaded"
  return "provider"
}

export const node = makeLocationNode({
  service: Service,
  layer: withMedia,
  deps: [ModelResolver.node, Model.node, Provider.node, Integration.node, Npm.node, llmClient, requestExecutor],
})
