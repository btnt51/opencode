import { describe, expect, test } from "bun:test"
import { selectCandidate, runProfile } from "../openrouter-live-policy"

const catalog = {
  data: [
    {
      id: "provider/a",
      architecture: { input_modalities: ["text"], output_modalities: ["text"] },
      pricing: { prompt: "0.000001", completion: "0.000003" },
      supported_parameters: ["tools", "tool_choice"],
    },
    {
      id: "provider/b",
      architecture: { input_modalities: ["text"], output_modalities: ["text"] },
      pricing: { prompt: "0.000002", completion: "0.000002" },
      supported_parameters: ["tools", "tool_choice"],
    },
  ],
}

const eligible = (id: string, prompt: string, completion: string) => ({
  id,
  architecture: { input_modalities: ["text"], output_modalities: ["text"] },
  pricing: { prompt, completion },
  supported_parameters: ["tools", "tool_choice"],
})

describe("OpenRouter live policy", () => {
  test("selects eligible text and tool models using the documented price ordering", () => {
    expect(selectCandidate(catalog)).toEqual({ id: "provider/b", prompt: 0.000002, completion: 0.000002 })
  })

  test("uses lexical model ID after equal price dimensions", () => {
    expect(
      selectCandidate({
        data: [eligible("z/model", "0.000001", "0.000002"), eligible("a/model", "0.000001", "0.000002")],
      }),
    ).toEqual({ id: "a/model", prompt: 0.000001, completion: 0.000002 })
  })

  test("ignores malformed, free, incapable, non-text, and non-positive entries", () => {
    expect(
      selectCandidate({
        data: [
          null,
          eligible("free/model:free", "0", "0"),
          { ...eligible("no-tools", "0.000001", "0.000001"), supported_parameters: ["tools"] },
          {
            ...eligible("image-only", "0.000001", "0.000001"),
            architecture: { input_modalities: ["image"], output_modalities: ["text"] },
          },
          eligible("zero-price", "0", "0.000001"),
          eligible("bad-price", "oops", "0.000001"),
          { ...eligible("missing-completion", "0.000001", "0.000001"), pricing: { prompt: "0.000001" } },
          { ...eligible("missing-tool-choice", "0.000001", "0.000001"), supported_parameters: ["tools"] },
        ],
      }),
    ).toBeNull()
  })

  test("plan mode reports selection and USD/token plus USD/million pricing without inference", async () => {
    let checks = 0
    const report = await runProfile({
      mode: "plan",
      fetchCatalog: async () => catalog,
      performCheck: async () => {
        checks += 1
        return { status: "pass", reason: null }
      },
    })

    expect(checks).toBe(0)
    expect(report.schema_version).toBe(1)
    expect(report.mode).toBe("plan")
    expect(report.selected_model).toEqual({ id: "provider/b", prompt: 0.000002, completion: 0.000002 })
    expect(report.catalog_url).toBe("https://openrouter.ai/api/v1/models")
    expect(report.selection_criterion.toLowerCase()).toContain("completion")
    expect(report.selection_criterion.toLowerCase()).toContain("prompt")
    expect(report.pricing_per_million).toEqual({ prompt: 2, completion: 2 })
    expect(report.requests_attempted).toBe(0)
    expect(report.rust_model_handle_support_qualified).toBe(false)
  })

  test("run mode without a key blocks before catalog or inference callbacks", async () => {
    let catalogs = 0
    let checks = 0
    const report = await runProfile({
      mode: "run",
      fetchCatalog: async () => {
        catalogs += 1
        return catalog
      },
      performCheck: async () => {
        checks += 1
        return { status: "pass", reason: null }
      },
    })

    expect(catalogs).toBe(0)
    expect(checks).toBe(0)
    expect(report.status).toBe("blocked")
    expect(report.requests_attempted).toBe(0)
    expect(report.selected_model).toBeNull()
  })

  test("catalog failure or no eligible candidate blocks without inference", async () => {
    for (const fetchCatalog of [
      async () => {
        throw new Error("catalog unavailable")
      },
      async () => ({ data: [] }),
    ]) {
      let checks = 0
      const report = await runProfile({
        mode: "run",
        apiKey: "synthetic-test-key",
        fetchCatalog,
        performCheck: async () => {
          checks += 1
          return { status: "pass", reason: null }
        },
      })
      expect(checks).toBe(0)
      expect(report.status).toBe("blocked")
      expect(report.requests_attempted).toBe(0)
    }
  })

  test("runs stream, tool, and cancel sequentially once and reports successful checks", async () => {
    const names: string[] = []
    const report = await runProfile({
      mode: "run",
      apiKey: "synthetic-test-key",
      fetchCatalog: async () => catalog,
      performCheck: async (candidate, name, options) => {
        names.push(name)
        expect(candidate.id).toBe("provider/b")
        expect(options.signal).toBeInstanceOf(AbortSignal)
        expect(options.timeoutMs).toBeGreaterThan(0)
        expect(options.timeoutMs).toBeLessThanOrEqual(45000)
        return { status: "pass", reason: null, cleanupConfirmed: true }
      },
    })

    expect(names).toEqual(["stream", "tool", "cancel"])
    expect(report.checks.map((check) => check.name)).toEqual(names)
    expect(report.checks.map((check) => check.status)).toEqual(["pass", "pass", "pass"])
    expect(report.status).toBe("pass")
    expect(report.requests_attempted).toBe(3)
    expect(report.rust_model_handle_support_qualified).toBe(false)
  })

  test("stops after a failing check and blocks when cancellation cleanup is unconfirmed", async () => {
    const afterFailure: string[] = []
    const failure = await runProfile({
      mode: "run",
      apiKey: "synthetic-test-key",
      fetchCatalog: async () => catalog,
      performCheck: async (_candidate, name) => {
        afterFailure.push(name)
        return { status: name === "tool" ? "fail" : "pass", reason: null }
      },
    })
    expect(afterFailure).toEqual(["stream", "tool"])
    expect(failure.status).toBe("fail")

    const cleanup = await runProfile({
      mode: "run",
      apiKey: "synthetic-test-key",
      fetchCatalog: async () => catalog,
      performCheck: async (_candidate, name) => ({
        status: "pass",
        reason: null,
        cleanupConfirmed: name === "cancel" ? false : true,
      }),
    })
    expect(cleanup.status).toBe("blocked")
  })

  test("does not start another check after the global deadline expires", async () => {
    let now = 0
    const names: string[] = []
    const report = await runProfile({
      mode: "run",
      apiKey: "synthetic-test-key",
      fetchCatalog: async () => catalog,
      now: () => now,
      performCheck: async (_candidate, name) => {
        names.push(name)
        now = 180000
        return { status: "pass", reason: null }
      },
    })

    expect(names).toEqual(["stream"])
    expect(report.status).toBe("blocked")
    expect(report.requests_attempted).toBe(1)
  })

  test("keeps API keys and raw callback errors out of the public report", async () => {
    const key = "synthetic-secret-value"
    const rawError = "synthetic raw provider error"
    const report = await runProfile({
      mode: "run",
      apiKey: key,
      fetchCatalog: async () => catalog,
      performCheck: async () => ({ status: "fail", reason: `${key}: ${rawError}` }),
    })
    const serialized = JSON.stringify(report)

    expect(serialized).not.toContain(key)
    expect(serialized).not.toContain(rawError)
    expect(report.checks[0]?.reason === null || typeof report.checks[0]?.reason === "string").toBe(true)
  })
})
