import { writeFile } from "node:fs/promises"
import { createRequire } from "node:module"
import path from "node:path"
import { pathToFileURL } from "node:url"

const [checkout, stage, result, suite] = process.argv.slice(2)
const key = {
  client: "__pluginGuiClientSuccessResult",
  stream: "__pluginGuiStreamResult",
  helpers: "__pluginGuiHelpersResult",
}[suite]
if (!key) throw Error("Unknown client suite")
const app = path.join(checkout, "packages/app")
const stories = path.join(checkout, "packages/stories")
const { chromium } = createRequire(path.join(app, "package.json"))("@playwright/test")
const vite = createRequire(path.join(stories, "package.json")).resolve("vite")
const { createServer } = await import(pathToFileURL(vite))
const aliases = [{ find: "@fixture/host", replacement: path.join(app, "component-tests/plugin-host.fixture.tsx") }]
if (suite === "stream") aliases.push({ find: "zod", replacement: path.join(checkout, "node_modules/.bun/zod@4.6.7/node_modules/zod/index.js") })
const server = await createServer({
  root: stories,
  configFile: path.join(stories, "vite.config.ts"),
  resolve: { alias: aliases },
  server: { host: "127.0.0.1", port: 0, fs: { allow: [checkout, stage] } },
  logLevel: "warn",
})
const report = { status: "failed", pageErrors: [] }
let browser
try {
  await server.listen()
  browser = await chromium.launch({ headless: true, executablePath: "/usr/bin/chromium" })
  report.browser = browser.version()
  const page = await browser.newPage()
  let failLoad
  const loadError = new Promise((_, reject) => { failLoad = reject })
  page.on("pageerror", (error) => {
    report.pageErrors.push(error.message)
    failLoad(error)
  })
  page.on("response", (response) => {
    if (response.status() >= 400 && response.request().resourceType() === "script")
      failLoad(Error(`Cannot load module ${new URL(response.url()).pathname}: HTTP ${response.status()}`))
  })
  const url = new URL("/@fs" + path.join(stage, "index.html"), server.resolvedUrls.local[0])
  await Promise.race([loadError, (async () => {
    await page.goto(url.href, { waitUntil: "domcontentloaded", timeout: 120_000 })
    await page.waitForFunction((name) => ["passed", "failed"].includes(window[name]?.status), key, { timeout: 180_000 })
  })()])
  report.fixture = await page.evaluate((name) => window[name], key)
  if (report.fixture.status === "passed" && report.fixture.mounted && report.fixture.cleaned &&
      !report.fixture.errors.length && !report.pageErrors.length) report.status = "passed"
} catch (error) {
  report.failure = String(error)
} finally {
  await browser?.close()
  await server.close()
  await writeFile(result, JSON.stringify(report))
}
if (report.status !== "passed") process.exitCode = 1
