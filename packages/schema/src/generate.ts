export * as Generate from "./generate.js"

import { PositiveInt, optional } from "./schema.js"
import { Schema } from "effect"
import { Model } from "./model.js"
import { Base64 } from "./prompt.js"

const description = (text: string) => ({ description: text })

// ---------------------------------------------------------------------------
// Shared
// ---------------------------------------------------------------------------

export interface File extends Schema.Schema.Type<typeof File> {}
export const File = Schema.Struct({
  data: Base64,
  mime: Schema.String,
  name: Schema.String.pipe(optional),
}).annotate({ identifier: "Generate.File" })

export interface Usage extends Schema.Schema.Type<typeof Usage> {}
export const Usage = Schema.Struct({
  input: Schema.Finite.pipe(optional),
  output: Schema.Finite.pipe(optional),
}).annotate({ identifier: "Generate.Usage", description: "Token counts, when the provider reports them" })

export const Native = Schema.Record(Schema.String, Schema.Unknown).annotate({
  identifier: "Generate.Native",
  description: "Provider-specific data the shared fields do not cover",
})
export type Native = typeof Native.Type

// ---------------------------------------------------------------------------
// Image
// ---------------------------------------------------------------------------

export type ImageAspect = `${number}:${number}`
// The template literal gives clients the type; the pattern also rejects signs and exponents it would allow.
export const ImageAspect: Schema.Codec<ImageAspect> = Schema.TemplateLiteral([Schema.Number, ":", Schema.Number])
  .check(Schema.isPattern(/^\d+(?:\.\d+)?:\d+(?:\.\d+)?$/))
  .annotate({ identifier: "Generate.ImageAspect", description: "Aspect ratio as width:height, for example 16:9" })

/** Open-ended: providers add size tiers beyond these. */
export type ImageResolution = "1K" | "2K" | "4K" | (string & {})
export const ImageResolution: Schema.Codec<ImageResolution> = Schema.Union([
  Schema.Literals(["1K", "2K", "4K"]),
  Schema.String,
]).annotate({
  identifier: "Generate.ImageResolution",
  description: "Size tier such as 1K, 2K or 4K; 1K is about as many pixels as 1024x1024 at the requested aspect",
})

export interface ImageRequest extends Schema.Schema.Type<typeof ImageRequest> {}
export const ImageRequest = Schema.Struct({
  model: Model.Ref,
  prompt: Schema.String,
  images: Schema.Array(File)
    .pipe(optional)
    .annotate(description("Edit sources or style and subject references, in order")),
  n: PositiveInt.pipe(optional).annotate(description("Number of images to generate; defaults to 1")),
  aspect: ImageAspect.pipe(optional),
  resolution: ImageResolution.pipe(optional),
}).annotate({ identifier: "Generate.ImageRequest" })

export interface ImageOutput extends Schema.Schema.Type<typeof ImageOutput> {}
export const ImageOutput = Schema.Struct({
  type: Schema.Literal("image"),
  ...File.fields,
}).annotate({ identifier: "Generate.ImageOutput" })

export interface ImageResult extends Schema.Schema.Type<typeof ImageResult> {}
export const ImageResult = Schema.Struct({
  images: Schema.Array(ImageOutput),
  tokens: Usage.pipe(optional),
  native: Native.pipe(optional),
}).annotate({ identifier: "Generate.ImageResult" })
