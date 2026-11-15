import { test } from "bun:test"
import { writeFileSync } from "node:fs"
import { readFile, writeFile } from "node:fs/promises"
import path from "node:path"
import { assertCatalogCase, type PublicIndex } from "./public-contract"
import type { PublicDiagnostic } from "./public-contract"

const artifacts = process.env.CG_TEST_ARTIFACTS!

test("offline C1 replay uses the runtime public projection assertions", async () => {
  const index = JSON.parse(await readFile(process.env.CG_EXPECTED_INDEX!, "utf8")) as PublicIndex
  const phases = JSON.parse(await readFile(process.env.CG_RETAINED_C1!, "utf8")) as Array<{ case: string; status: number | null; body: string }>
  const c1 = phases.find((phase) => phase.case === "C1")
  if (!c1) throw new Error("retained public C1 response is missing")
  let lastCheck: PublicDiagnostic | undefined
  const summary = assertCatalogCase({
    caseId: "C1",
    status: c1.status,
    rawBody: c1.body,
    index,
    bindings: {},
    directory: path.join(process.env.CG_ATTEMPT3_HOME!, "project"),
    record: (diagnostic) => {
      lastCheck = diagnostic
      writeFileSync(path.join(artifacts, "last-check.json"), JSON.stringify(diagnostic, null, 2))
      if (diagnostic.stage === "failed") writeFileSync(path.join(artifacts, "first-failure.json"), JSON.stringify(diagnostic, null, 2))
    },
  })
  await writeFile(path.join(artifacts, "offline-summary.json"), JSON.stringify({ summary, lastCheck }, null, 2))
})
