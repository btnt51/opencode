import { readFileSync, writeFileSync } from "node:fs"
import { fileURLToPath } from "node:url"

const countersPath = fileURLToPath(new URL("./factory-counters.json", import.meta.url))
const counters = JSON.parse(readFileSync(countersPath, "utf8"))
counters.moduleEvaluations += 1
writeFileSync(countersPath, JSON.stringify(counters))

export function createOwned(options) {
  const current = JSON.parse(readFileSync(countersPath, "utf8"))
  current.factoryCalls += 1
  current.receivedOptions.push(options)
  writeFileSync(countersPath, JSON.stringify(current))
  return {
    languageModel(id) {
      const latest = JSON.parse(readFileSync(countersPath, "utf8"))
      latest.languageCalls += 1
      latest.modelIDs.push(id)
      writeFileSync(countersPath, JSON.stringify(latest))
      const forbidden = () => {
        const attempted = JSON.parse(readFileSync(countersPath, "utf8"))
        attempted.modelCalls += 1
        writeFileSync(countersPath, JSON.stringify(attempted))
        throw new Error("Generation or streaming is prohibited in this fixture")
      }
      return {
        provider: "owned.external",
        modelId: id,
        specificationVersion: "v3",
        doGenerate: forbidden,
        doStream: forbidden,
      }
    },
  }
}
