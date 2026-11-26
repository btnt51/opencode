import { spawnSync } from "node:child_process"
import { createRequire } from "node:module"
import { createHash } from "node:crypto"
import { access, mkdir, mkdtemp, readFile, rename, writeFile } from "node:fs/promises"
import path from "node:path"
import { pathToFileURL } from "node:url"

const [checkout, stage, output] = process.argv.slice(2)
const app = path.join(checkout, "packages/app")
const load = createRequire(path.join(app, "package.json"))
const { chromium } = load("@playwright/test")
const { build, preview } = await import(pathToFileURL(load.resolve("vite")))
const pluginFile = path.join(stage, "plugin.tsx")
const original = path.join(app, "src/runtime/plugin/builtins.ts")
const source = await readFile(original, "utf8")
const declaration = "export { builtins }"
if (!source.includes(declaration)) throw Error("Cannot find the pinned builtin list")

// The browser edition intentionally loads bundled plugins. Keep them, and add the
// test entry at that same public entrypoint while preserving the real app shell.
const inject = {
  name: "visible-shell-fixture",
  enforce: "pre",
  transform(text, id) {
    if (id.split("?")[0] !== original) return
    return text.replace(declaration, `const withFixture = [...builtins, {
      id: "pe-visible", windowEntry: () => import(${JSON.stringify(pluginFile)})
    }]; export { withFixture as builtins }`)
  },
}
const cache = path.join(checkout, "..", "epic1-pe-visible-app")
const hash = createHash("sha256").update(await readFile(pluginFile)).update(source)
  .update(await readFile(new URL(import.meta.url))).update("ec718a9f9ea590753fd6c88721eff165a9c8a7b7")
  .digest("hex")
const distribution = path.join(cache, hash)
const report = { status: "failed", pageErrors: [], browserErrors: [], apiResponses: [], requestFailures: [] }
let browser
let server
try {
  process.env.VITE_OPENCODE_SERVER_MODE = "origin"
  if (!(await access(path.join(distribution, "index.html")).then(() => true, () => false))) {
    await mkdir(cache, { recursive: true })
    const scratch = await mkdtemp(path.join(cache, "building-"))
    await build({
      root: app, configFile: path.join(app, "vite.config.ts"), plugins: [inject],
      build: { outDir: scratch, sourcemap: false, reportCompressedSize: false },
      logLevel: "warn",
    })
    await rename(scratch, distribution)
  }
  server = await preview({ root: app, configFile: false, build: { outDir: distribution },
    preview: { host: "127.0.0.1", port: 0 }, logLevel: "warn" })
  const base = server.resolvedUrls.local[0]
  process.env.PLAYWRIGHT_SERVER_HOST = "127.0.0.1"
  process.env.PLAYWRIGHT_SERVER_PORT = new URL(base).port
  report.fixtureBuild = hash
  // Stage the release's unchanged Playwright fixture setup for use from Node.
  const module = path.join(stage, "fixture.ts")
  const fixtureSrc = path.join(app, "e2e/utils/session-fixture.ts")
  const appSrc = path.join(app, "e2e/utils/app.ts")
  await writeFile(module, [
    `export { fixture, mockStressTimeline, installStressSessionTabs } from ${JSON.stringify(fixtureSrc)}`,
    `export { sessionHref } from ${JSON.stringify(appSrc)}`,
  ].join("\n"))
  const bundle = path.join(stage, "backend.mjs")
  const result = spawnSync(process.env.BUN_BIN, ["build", module, "--target=node", "--format=esm",
    "--external=@playwright/test", "--outfile=" + bundle], { cwd: app, encoding: "utf8" })
  if (result.status !== 0) throw Error("Cannot bundle public e2e setup: " + result.stderr)
  const { fixture, mockStressTimeline, installStressSessionTabs, sessionHref } = await import(pathToFileURL(bundle))
  const { run } = await import(pathToFileURL(path.join(stage, "actions.mjs")))
  browser = await chromium.launch({ executablePath: "/usr/bin/chromium", headless: true })
  report.browser = browser.version()
  const page = await browser.newPage({ viewport: { width: 1440, height: 950 }, baseURL: base })
  page.on("pageerror", error => report.pageErrors.push(error.message))
  page.on("response", response => {
    const route = new URL(response.url()).pathname
    if (route.startsWith("/api/")) {
      report.apiResponses.push([response.request().method(), route, response.status()])
      if (report.apiResponses.length > 50) report.apiResponses.shift()
    }
  })
  page.on("requestfailed", request => {
    if (report.requestFailures.length < 30)
      report.requestFailures.push([new URL(request.url()).pathname, request.failure()?.errorText])
  })
  page.on("console", message => {
    if (message.type() === "error") report.browserErrors.push(message.text().slice(0, 400))
  })
  await mockStressTimeline(page)
  await installStressSessionTabs(page)
  await page.goto(sessionHref(fixture.sourceID), { waitUntil: "domcontentloaded", timeout: 120000 })
  try {
    report.observations = await run(page, fixture)
  } finally {
    report.lastRoute = new URL(page.url()).pathname
    report.visibleText = (await page.locator("body").innerText({ timeout: 5000 }).catch(() => "")).slice(-1600)
  }
  if (report.pageErrors.length) throw Error("Uncaught browser error: " + report.pageErrors[0])
  report.status = "passed"
} catch (error) {
  report.failure = String(error)
} finally {
  // Preserve the public result even if a dev dependency hangs during teardown.
  await writeFile(output, JSON.stringify(report))
  await browser?.close()
  if (server) {
    server.httpServer.closeAllConnections()
    await new Promise(resolve => server.httpServer.close(resolve))
    report.previewClosed = true
  }
  await writeFile(output, JSON.stringify(report))
}
// Vite's dev plugins can retain watchers after close; the browser, server and
// report have all been finalized here and this runner owns its entire process.
process.exit(report.status === "passed" ? 0 : 1)
