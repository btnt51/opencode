import { readFile, writeFile } from "node:fs/promises"
import { fileURLToPath } from "node:url"
const countersPath = fileURLToPath(new URL("./factory-counters.json", import.meta.url))
const counters = await readFile(countersPath, "utf8").then(JSON.parse)
counters.moduleEvaluations += 1
await writeFile(countersPath, JSON.stringify(counters))
export const ordinaryValue = "not a factory"
