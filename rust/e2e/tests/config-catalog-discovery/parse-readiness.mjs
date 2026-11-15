const suite = "/home/btnt51/ai/opencode/rust/e2e/tests/config-catalog-discovery"
const files = [
  `${suite}/config-catalog.test.ts`,
  `${suite}/offline-c1.test.ts`,
  `${suite}/public-contract.ts`,
]
const results = []
const transpiler = new Bun.Transpiler({ loader: "ts" })

for (const path of files) {
  const source = await Bun.file(path).text()
  const digest = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(source))
  const sha256 = Array.from(new Uint8Array(digest), (byte) => byte.toString(16).padStart(2, "0")).join("")
  try {
    transpiler.transformSync(source)
    results.push({ path, sha256, parsed: true })
  } catch {
    results.push({ path, sha256, parsed: false, error_category: "typescript_parse_failure" })
  }
}

const report = { parse_pass: results.every((result) => result.parsed), files: results }
await Bun.write(`${suite}/attempt5-parse-artifacts/parse-result.json`, JSON.stringify(report, null, 2))
console.log(JSON.stringify({ parse_pass: report.parse_pass, files: results.map(({ path, sha256, parsed, error_category }) => ({ path, sha256, parsed, error_category })) }))
if (!report.parse_pass) process.exitCode = 1
