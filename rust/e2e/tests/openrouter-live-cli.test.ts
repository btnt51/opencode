import { expect, test } from "bun:test"

const cli = "openrouter-live-smoke.ts"

async function invoke(args: string[], apiKey?: string) {
  const env = { ...process.env }
  delete env.OPENROUTER_API_KEY
  if (apiKey !== undefined) env.OPENROUTER_API_KEY = apiKey

  const child = Bun.spawn([process.execPath, cli, ...args], {
    cwd: process.cwd(),
    env,
    stdout: "pipe",
    stderr: "pipe",
  })
  const [stdout, stderr, exitCode] = await Promise.all([
    new Response(child.stdout).text(),
    new Response(child.stderr).text(),
    child.exited,
  ])
  return { stdout, stderr, exitCode }
}

test("CLI rejects missing and combined mode flags with JSON diagnostics", async () => {
  for (const args of [[], ["--plan", "--run"]]) {
    const result = await invoke(args)
    expect(result.exitCode).toBe(1)
    expect(() => JSON.parse(result.stdout || result.stderr)).not.toThrow()
  }
})

test("CLI blocks run mode when the API key is absent", async () => {
  const result = await invoke(["--run"])
  expect(result.exitCode).toBe(1)
  expect(() => JSON.parse(result.stdout || result.stderr)).not.toThrow()
  const report = JSON.parse(result.stdout || result.stderr)
  expect(report.status).toBe("blocked")
  expect(report.requests_attempted).toBe(0)
  expect(report.rust_model_handle_support_qualified).toBe(false)
})
