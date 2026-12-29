import type {
  LanguageModelV3,
  LanguageModelV3CallOptions,
  LanguageModelV3FinishReason,
  LanguageModelV3StreamPart,
  LanguageModelV3Usage,
} from "@ai-sdk/provider"

const finishReason: LanguageModelV3FinishReason = { unified: "stop", raw: "stop" }
const usage: LanguageModelV3Usage = {
  inputTokens: { total: 1, noCache: 1, cacheRead: 0, cacheWrite: 0 },
  outputTokens: { total: 1, text: 1, reasoning: 0 },
}

export function language(modelId: string, provider: string): LanguageModelV3 {
  function reply(options: LanguageModelV3CallOptions) {
    const message = options.prompt.findLast((entry) => entry.role === "user")
    const part = message?.content.find((item) => item.type === "text")
    return part?.text === "hello" && provider === "p" ? "world" : `${part?.text}|${provider}`
  }

  return {
    specificationVersion: "v3",
    provider,
    modelId,
    supportedUrls: {},
    async doGenerate(options) {
      return { content: [{ type: "text", text: reply(options) }], finishReason, usage, warnings: [] }
    },
    async doStream(options) {
      return {
        stream: new ReadableStream<LanguageModelV3StreamPart>({
          start(controller) {
            controller.enqueue({ type: "text-start", id: "t" })
            controller.enqueue({ type: "text-delta", id: "t", delta: reply(options) })
            controller.enqueue({ type: "text-end", id: "t" })
            controller.enqueue({ type: "finish", finishReason, usage })
            controller.close()
          },
        }),
      }
    },
  }
}

export function createFixture(_options: unknown) {
  return { languageModel: (modelId: string) => language(modelId, "p") }
}
