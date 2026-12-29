import { appendFileSync } from "node:fs"
import type { LanguageModelV3, LanguageModelV3CallOptions } from "@ai-sdk/provider"
import { language } from "./d97-provider"

export function trackedLanguage(modelId: string, provider: string, journal: string): LanguageModelV3 {
  const model = language(modelId, provider)
  function record(options: LanguageModelV3CallOptions) {
    const message = options.prompt.findLast((entry) => entry.role === "user")
    const part = message?.content.find((item) => item.type === "text")
    appendFileSync(journal, JSON.stringify({ modelId, prompt: part?.text }) + "\n")
  }
  return {
    ...model,
    doGenerate(options) {
      record(options)
      return model.doGenerate(options)
    },
    doStream(options) {
      record(options)
      return model.doStream(options)
    },
  }
}

export function createFixture(options: { headers: { "x-journal": string } }) {
  return { languageModel: (modelId: string) => trackedLanguage(modelId, "p", options.headers["x-journal"]) }
}
