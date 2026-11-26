import { expect, test } from "bun:test"
import { join } from "node:path"
import { createAppFixture } from "../../../target/v2-base-upgrade/packages/tui/test/fixture/app"

test("loaded plugin invokes all 167 HTTP methods", async () => {
  const casesFile = (await Bun.file(new URL("./plugin/public-cases.json", import.meta.url)).json()) as {
    cases: Array<{
      sdkPath: string
      verb: string
      path: string
      query: Array<[string, string]>
      headers: Record<string, string>
      bodyKind: string
      body: unknown
      status: number
      response: unknown
      responseMedia?: string
      expectedResult: string
    }>
  }
  const projectionsFile = (await Bun.file(new URL("./plugin/sdk-projections.json", import.meta.url)).json()) as {
    unwrapData: string[]
  }
  const requests: Array<{
    id: string
    method: string
    path: string
    query: Array<[string, string]>
    headers: Headers
    body: string | number[]
  }> = []

  await using app = await createAppFixture({
    config: {
      animations: false,
      plugins: [new URL("./plugin/", import.meta.url).pathname],
    },
    fetch: async (url, request) => {
      const id = request.headers.get("x-positive-case")
      if (!id) return undefined

      const parsed = new URL(url)
      const contentType = request.headers.get("content-type")
      const body = await request.arrayBuffer()
      const testCase = casesFile.cases.find((item) => item.sdkPath === id)
      requests.push({
        id,
        method: request.method,
        path: parsed.pathname,
        query: [...parsed.searchParams.entries()],
        headers: new Headers(request.headers),
        body:
          contentType === "application/octet-stream"
            ? [...new Uint8Array(body)]
            : new TextDecoder().decode(body),
      })

      if (!testCase) return new Response(null, { status: 404 })
      if (testCase.status === 204) return new Response(null, { status: 204 })
      if (testCase.responseMedia) {
        return new Response(Uint8Array.from(testCase.response as number[]), {
          status: testCase.status,
          headers: { "content-type": testCase.responseMedia },
        })
      }
      return Response.json(testCase.response, { status: testCase.status })
    },
  })

  await app.ready
  const root = process.env.OPENCODE_TEST_ROOT
  const resultsPath = root ? join(root, "http-complete-results.json") : ""
  const requestsPath = root ? join(root, "http-complete-requests.json") : ""
  const resultsDeadline = Date.now() + 30_000
  while (root && !(await Bun.file(resultsPath).exists()) && Date.now() < resultsDeadline) {
    await Bun.sleep(100)
  }
  const resultsExist = root ? await Bun.file(resultsPath).exists() : false
  if (root) {
    const requestEvidence = requests.map((item) => {
      const itemCase = casesFile.cases.find((entry) => entry.sdkPath === item.id)
      const headers = Object.fromEntries(
        Object.keys(itemCase?.headers ?? {}).map((key) => [key, item.headers.get(key)]),
      )
      return {
        id: item.id,
        verb: item.method,
        path: item.path,
        query: item.query,
        body: item.body,
        headers,
      }
    })
    await Bun.write(requestsPath, JSON.stringify(requestEvidence))
  }
  let frame = ""
  await app.waitForFrame((next) => {
    frame = next
    return next.includes("HTTP DONE 167") || next.includes("HTTP FAIL ")
  }, { maxPasses: 500 })
  const failures: string[] = []
  if (!root) failures.push("OPENCODE_TEST_ROOT must point to the isolated test root")
  if (!resultsExist) failures.push("http-complete-results.json did not appear before the bounded wait expired")
  if (!frame.includes("HTTP DONE 167")) {
    failures.push(`plugin completion marker: ${frame}; captured ${requests.length} tagged request(s)`)
  }
  if (casesFile.cases.length !== 167) {
    failures.push(`manifest case count ${casesFile.cases.length}; expected 167`)
  }
  let actualResults: Record<string, unknown> = {}
  if (root) {
    try {
      const parsed: unknown = await Bun.file(resultsPath).json()
      if (parsed !== null && typeof parsed === "object" && !Array.isArray(parsed)) {
        actualResults = parsed as Record<string, unknown>
      } else {
        failures.push("http-complete-results.json must contain a JSON object")
      }
    } catch {
      failures.push("missing or unreadable http-complete-results.json")
    }
  }

  for (const testCase of casesFile.cases) {
    const expectedResponse = projectionsFile.unwrapData.includes(testCase.sdkPath)
      ? (testCase.response as { data: unknown }).data
      : testCase.response
    const expected =
      testCase.expectedResult === "undefined"
        ? { type: "undefined" }
        : testCase.expectedResult === "bytes"
          ? { type: "bytes", value: testCase.response }
          : serializeExpected(expectedResponse)
    try {
      expect(actualResults[testCase.sdkPath], `${testCase.sdkPath}: result`).toEqual(expected)
    } catch (error) {
      failures.push(
        `${testCase.sdkPath}: result mismatch: ${error instanceof Error ? error.message : String(error)}`,
      )
    }

    const seen = requests.filter((request) => request.id === testCase.sdkPath)
    if (seen.length !== 1) {
      failures.push(`${testCase.sdkPath}: expected one tagged request, received ${seen.length}`)
      continue
    }

    const request = seen[0]
    if (request.method !== testCase.verb) {
      failures.push(`${testCase.sdkPath}: method ${request.method}; expected ${testCase.verb}`)
    }
    if (request.path !== testCase.path) {
      failures.push(`${testCase.sdkPath}: path ${request.path}; expected ${testCase.path}`)
    }
    const actualQuery = [...request.query].sort(([leftKey, leftValue], [rightKey, rightValue]) =>
      leftKey.localeCompare(rightKey) || leftValue.localeCompare(rightValue),
    )
    const expectedQuery = [...testCase.query].sort(([leftKey, leftValue], [rightKey, rightValue]) =>
      leftKey.localeCompare(rightKey) || leftValue.localeCompare(rightValue),
    )
    if (!Bun.deepEquals(actualQuery, expectedQuery)) {
      failures.push(
        `${testCase.sdkPath}: query ${JSON.stringify(request.query)}; expected ${JSON.stringify(testCase.query)}`,
      )
    }
    for (const [key, value] of Object.entries(testCase.headers)) {
      if (request.headers.get(key) !== value) {
        failures.push(`${testCase.sdkPath}: header ${key}=${request.headers.get(key)}; expected ${value}`)
      }
    }
    if (request.headers.get("x-positive-case") !== testCase.sdkPath) {
      failures.push(`${testCase.sdkPath}: missing case tag header`)
    }

    if (testCase.bodyKind === "none" && request.body.length !== 0) {
      failures.push(`${testCase.sdkPath}: expected no request body; received ${JSON.stringify(request.body)}`)
    }
    if (testCase.bodyKind === "json") {
      const body =
        typeof request.body === "string" && request.body.length
          ? JSON.parse(request.body)
          : undefined
      if (!Bun.deepEquals(body, testCase.body)) {
        failures.push(`${testCase.sdkPath}: body ${request.body}; expected ${JSON.stringify(testCase.body)}`)
      }
    }
    if (testCase.bodyKind === "binary" && !Bun.deepEquals(request.body, testCase.body)) {
      failures.push(
        `${testCase.sdkPath}: binary body ${JSON.stringify(request.body)}; expected ${JSON.stringify(testCase.body)}`,
      )
    }
  }

  const expectedIds = casesFile.cases.map((item) => item.sdkPath).sort()
  const actualResultIds = Object.keys(actualResults).sort()
  if (!Bun.deepEquals(actualResultIds, expectedIds)) {
    failures.push(
      `result IDs (${actualResultIds.length}): ${JSON.stringify(actualResultIds)}; expected (${expectedIds.length}): ${JSON.stringify(expectedIds)}`,
    )
  }
  const actualRequestIds = requests.map((request) => request.id).sort()
  if (!Bun.deepEquals(actualRequestIds, expectedIds)) {
    failures.push(
      `request IDs (${actualRequestIds.length}): ${JSON.stringify(actualRequestIds)}; expected (${expectedIds.length}): ${JSON.stringify(expectedIds)}`,
    )
  }
  expect(failures, failures.join("\n")).toEqual([])
}, 90_000)

function serializeExpected(value: unknown): unknown {
  if (Array.isArray(value)) return value.map(serializeExpected)
  if (value !== null && typeof value === "object") {
    return Object.fromEntries(
      Object.keys(value)
        .sort()
        .map((key) => [key, serializeExpected((value as Record<string, unknown>)[key])]),
    )
  }
  return value
}
