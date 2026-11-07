import { describe, expect, test } from "bun:test"
import { classifyRestriction, runRotation, selectCandidates } from "../zen-live-policy"

function candidate(id: string, changes: Record<string, unknown> = {}) {
  return {
    id,
    type: "chat",
    cost: { text: { input: { price: 0 }, output: { price: 0 } } },
    api: { "chat-completions": { base_url: "https://opencode.ai/zen/v1" } },
    ...changes,
  }
}

describe("selectCandidates", () => {
  test("selects six unique eligible models in lexical order and normalizes one trailing slash", () => {
    const catalog = {
      object: "list",
      data: [
        candidate("zeta"),
        candidate("beta", { api: { "chat-completions": { base_url: "https://opencode.ai/inference/openai/v1/" } } }),
        candidate("alpha"),
        candidate("delta"),
        candidate("gamma"),
        candidate("epsilon"),
        candidate("eta"),
        candidate("alpha"),
      ],
    }
    expect(selectCandidates(catalog, null)).toEqual([
      { id: "alpha", endpoint: "https://opencode.ai/zen/v1" },
      { id: "beta", endpoint: "https://opencode.ai/inference/openai/v1" },
      { id: "delta", endpoint: "https://opencode.ai/zen/v1" },
      { id: "epsilon", endpoint: "https://opencode.ai/zen/v1" },
      { id: "eta", endpoint: "https://opencode.ai/zen/v1" },
      { id: "gamma", endpoint: "https://opencode.ai/zen/v1" },
    ])
  })

  test("excludes unsafe catalog entries and cache prices", () => {
    const data = [
      candidate("free"),
      candidate("wrong-type", { type: "embedding" }),
      candidate("paid-input", { cost: { text: { input: { price: 1 }, output: { price: 0 } } } }),
      candidate("paid-output", { cost: { text: { input: { price: 0 }, output: { price: 0.1 } } } }),
      candidate("paid-cache", {
        cost: { text: { input: { price: 0, cache: { read: 0, write: 0.01 } }, output: { price: 0 } } },
      }),
      candidate("bad-cache", { cost: { text: { input: { price: 0, cache: [] }, output: { price: 0 } } } }),
      candidate("legacy-endpoint", { api: { "chat-completions": { base_url: "https://elsewhere.test/v1" } } }),
      { id: "malformed", type: "chat" },
      null,
    ]
    expect(selectCandidates({ data }, null)).toEqual([{ id: "free", endpoint: "https://opencode.ai/zen/v1" }])
  })

  test("explicit mode selects only the named eligible model and never falls back", () => {
    const catalog = { data: [candidate("first"), candidate("second")] }
    expect(selectCandidates(catalog, "second")).toEqual([{ id: "second", endpoint: "https://opencode.ai/zen/v1" }])
    expect(selectCandidates(catalog, "missing")).toEqual([])
  })

  test("returns no candidates for malformed catalogs", () => {
    expect(selectCandidates(null, null)).toEqual([])
    expect(selectCandidates({ data: {} }, null)).toEqual([])
    expect(selectCandidates({ data: [candidate("x", { cost: null })] }, null)).toEqual([])
  })
})

describe("classifyRestriction", () => {
  test.each([
    [
      { tag: "Authentication", message: "denied", http_status: 402 },
      { scope: "global", category: "authentication" },
    ],
    [
      { message: "request rejected", http_status: 403 },
      { scope: "global", category: "authentication" },
    ],
    [{ message: "free-tier quota for model zen-a" }, { scope: "global", category: "free-tier" }],
    [{ message: "quota for this account: zen-a model quota" }, { scope: "global", category: "quota" }],
    [{ message: "organization quota reached" }, { scope: "global", category: "quota" }],
    [{ message: "insufficient_balance" }, { scope: "global", category: "quota" }],
    [
      { tag: "QuotaExceeded", message: "limit reached" },
      { scope: "unknown", category: "quota" },
    ],
    [
      { message: "payment required", http_status: 402 },
      { scope: "unknown", category: "quota" },
    ],
    [{ message: "quota exceeded" }, { scope: "unknown", category: "quota" }],
    [
      { tag: "QuotaExceeded", message: "model-specific quota exceeded" },
      { scope: "model", category: "quota" },
    ],
    [{ message: "quota exceeded for model zen-a" }, { scope: "model", category: "quota" }],
    [
      { tag: "RateLimit", message: "too many requests" },
      { scope: "unknown", category: "rate-limit" },
    ],
    [
      { message: "model_quota rate limited", http_status: 429 },
      { scope: "model", category: "rate-limit" },
    ],
  ] as const)("classifies public restriction %#", (input, expected) => {
    expect(classifyRestriction(input, "zen-a")).toEqual(expected)
  })

  test("normalizes the selected ID and matches it as a literal whole phrase", () => {
    expect(classifyRestriction({ message: "quota exceeded for model ZEN_A" }, "zen-a")).toEqual({
      scope: "model",
      category: "quota",
    })
    expect(classifyRestriction({ message: "quota exceeded for model zen-ab" }, "zen-a")).toEqual({
      scope: "unknown",
      category: "quota",
    })
    expect(classifyRestriction({ message: "quota exceeded for model zen.a" }, "zen.a")).toEqual({
      scope: "model",
      category: "quota",
    })
  })

  test("returns null for unrelated errors", () => {
    expect(classifyRestriction({ message: "temporary service failure" }, "zen-a")).toBeNull()
  })
})

describe("runRotation", () => {
  const candidates = [
    { id: "a", endpoint: "https://opencode.ai/zen/v1" },
    { id: "b", endpoint: "https://opencode.ai/zen/v1" },
  ]
  const pass = async () => ({ status: "pass" as const, reason: null })

  test("plain QuotaExceeded advances from A and qualifies only complete passing B", async () => {
    const calls: string[] = []
    const report = await runRotation(
      candidates,
      async (candidate, name) => {
        calls.push(`${candidate.id}:${name}`)
        if (candidate.id === "a" && name === "stream")
          return { status: "blocked", reason: "quota", error: { tag: "QuotaExceeded", message: "quota reached" } }
        return pass()
      },
      { now: () => 100, startedAt: 100 },
    )
    expect(calls).toEqual(["a:stream", "b:stream", "b:tool", "b:cancel"])
    expect(report.qualified_model).toBe("b")
    expect(report.status).toBe("pass")
    expect(report.results[0].checks.map((check) => check.status)).toEqual(["blocked", "blocked", "blocked"])
    expect(report.results[1].checks.map((check) => check.status)).toEqual(["pass", "pass", "pass"])
  })

  test("plain HTTP 402 advances with unknown quota scope", async () => {
    const calls: string[] = []
    const report = await runRotation(
      candidates,
      async (candidate) => {
        calls.push(candidate.id)
        if (candidate.id === "a")
          return { status: "fail", reason: "quota", error: { message: "payment required", http_status: 402 } }
        return pass()
      },
      { now: () => 100, startedAt: 100 },
    )
    expect(calls).toEqual(["a", "b", "b", "b"])
    expect(report.qualified_model).toBe("b")
  })

  test("unconfirmed iterator cleanup overrides quota and prevents rotation", async () => {
    const calls: string[] = []
    const report = await runRotation(
      candidates,
      async (candidate, name) => {
        calls.push(`${candidate.id}:${name}`)
        return {
          status: "blocked",
          reason: "quota",
          error: { tag: "QuotaExceeded", message: "quota exceeded" },
          cleanupConfirmed: false,
        }
      },
      { now: () => 10, startedAt: 10 },
    )
    expect(calls).toEqual(["a:stream"])
    expect(report.status).toBe("blocked")
    expect(report.stop_reason).toBe("iterator cleanup unconfirmed")
    expect(report.results[0].checks[0].error).toBeNull()
  })

  test("confirmed iterator cleanup allows quota rotation", async () => {
    const calls: string[] = []
    const report = await runRotation(
      candidates,
      async (candidate, name) => {
        calls.push(`${candidate.id}:${name}`)
        if (candidate.id === "a")
          return {
            status: "blocked",
            reason: "quota",
            error: { tag: "QuotaExceeded", message: "quota exceeded" },
            cleanupConfirmed: true,
          }
        return pass()
      },
      { now: () => 10, startedAt: 10 },
    )
    expect(calls).toEqual(["a:stream", "b:stream", "b:tool", "b:cancel"])
    expect(report.qualified_model).toBe("b")
  })

  test.each([
    { message: "quota for this account: model quota", category: "quota" },
    { message: "free tier quota", category: "free-tier" },
  ])("stops on global $category restriction", async (evidence) => {
    let calls = 0
    const report = await runRotation(
      candidates,
      async () => {
        calls++
        return { status: "blocked", reason: "restricted", error: { message: evidence.message } }
      },
      { now: () => 100, startedAt: 100 },
    )
    expect(calls).toBe(1)
    expect(report.status).toBe("blocked")
    expect(report.qualified_model).toBeNull()
  })

  test("stops on unknown-scope rate limit", async () => {
    let calls = 0
    const report = await runRotation(
      candidates,
      async () => {
        calls++
        return { status: "blocked", reason: "rate limit", error: { tag: "RateLimit", message: "too many requests" } }
      },
      { now: () => 100, startedAt: 100 },
    )
    expect(calls).toBe(1)
    expect(report.stop_reason).toBe("unknown rate-limit restriction")
  })

  test("caps at six unique candidates and eight sequential callbacks", async () => {
    const list = Array.from({ length: 8 }, (_, index) => ({ id: `m${index}`, endpoint: "https://opencode.ai/zen/v1" }))
    list.splice(1, 0, list[0])
    const calls: string[] = []
    const report = await runRotation(
      list,
      async (candidate, name) => {
        calls.push(`${candidate.id}:${name}`)
        return { status: "blocked", reason: "model quota", error: { tag: "QuotaExceeded", message: "model quota" } }
      },
      { now: () => 100, startedAt: 100 },
    )
    expect(report.candidate_order).toEqual(["m0", "m1", "m2", "m3", "m4", "m5"])
    expect(calls).toHaveLength(6)
    expect(calls).toEqual(["m0:stream", "m1:stream", "m2:stream", "m3:stream", "m4:stream", "m5:stream"])
    expect(report.requests_attempted).toBeLessThanOrEqual(8)
  })

  test("enforces the eight-call budget without launching a ninth callback", async () => {
    const calls: string[] = []
    const list = Array.from({ length: 6 }, (_, index) => ({ id: `m${index}`, endpoint: "https://opencode.ai/zen/v1" }))
    const report = await runRotation(
      list,
      async (candidate, name) => {
        calls.push(`${candidate.id}:${name}`)
        if (name === "stream") return pass()
        return { status: "blocked", reason: "model quota", error: { tag: "QuotaExceeded", message: "model quota" } }
      },
      { now: () => 100, startedAt: 100 },
    )
    expect(calls).toHaveLength(8)
    expect(report.requests_attempted).toBe(8)
    expect(calls).toHaveLength(8)
    expect(report.results).toHaveLength(4)
  })

  test("model mode considers only the first distinct candidate", async () => {
    const calls: string[] = []
    const report = await runRotation(
      candidates,
      async (candidate, name) => {
        calls.push(`${candidate.id}:${name}`)
        return { status: "blocked", reason: "quota", error: { tag: "QuotaExceeded", message: "model quota" } }
      },
      { now: () => 100, startedAt: 100, mode: "model" },
    )
    expect(report.candidate_order).toEqual(["a"])
    expect(calls).toEqual(["a:stream"])
  })

  test("empty and expired runs do not invoke callbacks", async () => {
    let calls = 0
    const perform = async () => {
      calls++
      return pass()
    }
    expect((await runRotation([], perform, { now: () => 500, startedAt: 500 })).status).toBe("fail")
    const expired = await runRotation(candidates, perform, { now: () => 360_500, startedAt: 500 })
    expect(expired.status).toBe("blocked")
    expect(calls).toBe(0)
  })

  test("keeps a partial model blocked when the global deadline expires", async () => {
    const times = [0, 0, 360_000]
    const report = await runRotation(candidates, pass, { now: () => times.shift() ?? 360_000, startedAt: 0 })
    expect(report.status).toBe("blocked")
    expect(report.results[0].status).toBe("blocked")
    expect(report.results[0].checks.map((check) => check.status)).toEqual(["pass", "blocked", "blocked"])
  })

  test("passes a bounded timeout and actively aborts at the global deadline", async () => {
    let context: { signal: AbortSignal; timeoutMs: number } | undefined
    const report = await runRotation(
      candidates,
      async (_candidate, _name, supplied) => {
        context = supplied
        return new Promise((resolve) =>
          supplied.signal.addEventListener("abort", () => resolve({ status: "blocked", reason: "aborted" }), {
            once: true,
          }),
        )
      },
      { now: () => 359_990, startedAt: 100 },
    )
    expect(context?.timeoutMs).toBe(110)
    expect(context?.signal.aborted).toBe(true)
    expect(report.status).toBe("blocked")
    expect(report.stop_reason).toBe("global deadline exceeded")
  })

  test("blocks at the global deadline when the request timeout is exactly 45 seconds", async () => {
    const calls: string[] = []
    const report = await runRotation(
      candidates,
      async (candidate, name, context) => {
        calls.push(`${candidate.id}:${name}`)
        expect(context.timeoutMs).toBe(45_000)
        return new Promise((resolve) =>
          context.signal.addEventListener("abort", () => resolve({ status: "blocked", reason: "deadline" }), {
            once: true,
          }),
        )
      },
      { now: () => 315_100, startedAt: 100 },
    )
    expect(report.status).toBe("blocked")
    expect(report.stop_reason).toBe("global deadline exceeded")
    expect(calls).toEqual(["a:stream"])
    expect(report.results[0].checks[0].status).toBe("blocked")
  }, 50_000)

  test("never combines partial passes from different models", async () => {
    const report = await runRotation(
      candidates,
      async (_candidate, name) => {
        if (name === "stream") return pass()
        return { status: "blocked", reason: "model quota", error: { tag: "QuotaExceeded", message: "model quota" } }
      },
      { now: () => 10, startedAt: 10 },
    )
    expect(report.status).toBe("blocked")
    expect(report.qualified_model).toBeNull()
    expect(report.results.map((result) => result.checks.map((check) => check.status))).toEqual([
      ["pass", "blocked", "blocked"],
      ["pass", "blocked", "blocked"],
    ])
  })

  test("sanitizes callback rejections and ignores late completion", async () => {
    const secret = "private provider stack"
    let late = false
    const report = await runRotation(
      candidates,
      async () => {
        await new Promise((resolve) => setTimeout(resolve, 30))
        late = true
        throw new Error(secret)
      },
      { now: () => 360_010, startedAt: 20 },
    )
    expect(report.status).toBe("blocked")
    expect(JSON.stringify(report)).not.toContain(secret)
    await new Promise((resolve) => setTimeout(resolve, 40))
    expect(late).toBe(true)
    expect(report.results[0].checks[0].status).toBe("blocked")
    expect(report.requests_attempted).toBe(1)
  })

  test("returns schema-v2 report fields and sanitized restriction evidence", async () => {
    const report = await runRotation(
      candidates,
      async () => ({
        status: "blocked",
        reason: "provider said no",
        error: {
          tag: "QuotaExceeded",
          message: "quota exceeded at model A",
          body: "sensitive response",
          http_status: 402,
        },
      }),
      { now: () => 1, startedAt: 1 },
    )
    expect(report.schema_version).toBe(2)
    expect(report.budget).toEqual({ max_models: 6, max_sdk_inference_attempts: 8, max_elapsed_seconds: 360 })
    expect(report.rust_model_handle_support_qualified).toBe(false)
    expect(report.results[0].checks[0].error).toEqual({
      tag: "QuotaExceeded",
      http_status: 402,
      scope: "unknown",
      category: "quota",
    })
    expect(JSON.stringify(report)).not.toContain("sensitive response")
  })
})

describe("zen-live-smoke CLI", () => {
  test("invalid arguments fail with schema-v2 preflight output without making calls", async () => {
    const runner = Bun.spawn([process.execPath, new URL("../zen-live-smoke.ts", import.meta.url).pathname], {
      cwd: process.cwd(),
      stdout: "pipe",
      stderr: "pipe",
    })
    const [exitCode, output] = await Promise.all([runner.exited, new Response(runner.stdout).text()])
    const report = JSON.parse(output)
    expect(exitCode).toBe(1)
    expect(report.schema_version).toBe(2)
    expect(report.mode).toBe("rotate")
    expect(report.status).toBe("fail")
    expect(report.stop_reason).toBe("invalid arguments")
    expect(report.requests_attempted).toBe(0)
  })
})
