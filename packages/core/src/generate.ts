export * as Generate from "./generate.js"

import { LLM, LLMClient, AIError, Image, ImageClient, Media } from "@opencode/ai"
import { Context, Effect, Layer, Schema } from "effect"
import { makeLocationNode } from "@opencode/util/effect/app-node"
import { RequestExecutor } from "@opencode/ai/route"
import type { ImageRequest, ImageResult } from "@opencode/schema/generate"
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

const missing = Effect.fnUntraced(function* (models: Model.Interface, ref: Model.Ref, capability: "chat" | "image") {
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

export type Error = ModelSelectionError | UnavailableError

export interface Interface {
  readonly image?: (input: ImageRequest) => Effect.Effect<ImageResult, unknown>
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
const withImages = Layer.effect(
  Service,
  Effect.gen(function* () {
    const text = yield* Service
    const models = yield* Model.Service
    const resolveImage = yield* ModelResolver.makeImageResolver
    const images = yield* ImageClient.Service
    const executor = yield* RequestExecutor.Service
    const image = Effect.fn("Generate.image")(function* (input: ImageRequest) {
      const model = yield* resolveImage(input.model).pipe(
        Effect.mapError((error) => {
          if (error._tag === "Integration.Authorization") return error
          if (error._tag === "SessionRunnerModel.UnsupportedPackageError")
            return new UnsupportedModelError({
              providerID: input.model.providerID,
              modelID: input.model.id,
              capability: "image",
              message: `${input.model.providerID}/${input.model.id} has no image API opencode can call (package ${error.package})`,
            })
          return new InvalidRequestError({
            message: error.message,
            field: error._tag === "SessionRunnerModel.VariantUnavailableError" ? "model.variant" : "model",
          })
        }),
      )
      if (!model) return yield* missing(models, input.model, "image")
      const response = yield* Image.generate({
        model,
        prompt: input.prompt,
        images: input.images?.map((file) => Media.base64(file.data, file.mime)),
        n: input.n,
        aspectRatio: input.aspect,
        providerOptions: imageOptions(model.provider, input.resolution),
      }).pipe(Effect.provideService(ImageClient.Service, images))
      const outputs = yield* Effect.forEach(response.images, (asset) =>
        asset.materialize().pipe(
          Effect.flatMap((image) =>
            image.base64().pipe(Effect.map((data) => ({ type: "image" as const, data, mime: image.mediaType }))),
          ),
          Effect.provideService(RequestExecutor.Service, executor),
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
    return Service.of({ text: text.text, image })
  }),
).pipe(Layer.provide(layer), Layer.provide(ImageClient.layer))

function imageOptions(provider: string, resolution: string | undefined) {
  if (resolution === undefined) return undefined
  if (provider !== "xai") return { resolution }
  const tier = /^(\d+(?:\.\d+)?)k$/i.exec(resolution)
  return { resolution: Number(tier?.[1] ?? 1) < 1.5 ? "1k" : "2k" }
}

export const node = makeLocationNode({
  service: Service,
  layer: withImages,
  deps: [ModelResolver.node, Model.node, Provider.node, Integration.node, Npm.node, llmClient, requestExecutor],
})
