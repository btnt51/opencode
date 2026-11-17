import { readFileSync, writeFileSync } from "node:fs"
import { fileURLToPath } from "node:url"

const countersPath = fileURLToPath(new URL("./factory-counters.json", import.meta.url))
const counters = JSON.parse(readFileSync(countersPath, "utf8"))
counters.moduleEvaluations += 1
writeFileSync(countersPath, JSON.stringify(counters))
export function createOwned(options) {
  const latest = JSON.parse(readFileSync(countersPath, "utf8"))
  latest.factoryCalls += 1
  latest.receivedOptions.push(options)
  writeFileSync(countersPath, JSON.stringify(latest))
  throw new Error("Owned factory failure")
}
