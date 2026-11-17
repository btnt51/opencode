import { readFile, writeFile } from "node:fs/promises"
import { fileURLToPath } from "node:url"

const countersPath = fileURLToPath(new URL("./factory-counters.json", import.meta.url))
const counters = await readFile(countersPath, "utf8").then(JSON.parse)
counters.moduleEvaluations += 1
await writeFile(countersPath, JSON.stringify(counters))
export async function createOwned(options) {
  const latest = await readFile(countersPath, "utf8").then(JSON.parse)
  latest.factoryCalls += 1
  latest.receivedOptions.push(options)
  await writeFile(countersPath, JSON.stringify(latest))
  throw new Error("Owned factory failure")
}
