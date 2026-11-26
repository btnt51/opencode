import { createRequire } from "node:module"
import { pathToFileURL } from "node:url"
import path from "node:path"
import fs from "node:fs/promises"

const [checkout, fixture, result] = process.argv.slice(2)
const stories = path.join(checkout, "packages/stories")
const app = path.join(checkout, "packages/app")
const fromStories = createRequire(path.join(stories, "package.json"))
const { createServer } = await import(pathToFileURL(fromStories.resolve("vite")))
const fromApp = createRequire(path.join(app, "package.json"))
const { chromium } = fromApp("@playwright/test")
const host = path.join(app, "component-tests/plugin-host.fixture.tsx")
const server = await createServer({
  root: stories,
  configFile: path.join(stories, "vite.config.ts"),
  resolve: { alias: [{ find: "@fixture/host", replacement: host }] },
  server: { host: "127.0.0.1", port: 0, fs: { allow: [checkout, fixture] } },
  logLevel: "warn",
})
const report = { status: "failed", pageErrors: [], browser: null }
let browser
try {
  await server.listen()
  browser = await chromium.launch({ headless: true, executablePath: "/usr/bin/chromium" })
  report.browser = browser.version()
  const context = await browser.newContext({ permissions: ["clipboard-read", "clipboard-write"], viewport: {width: 1280, height: 720}, colorScheme: "light", locale: "en" })
  const page = await context.newPage()
  const downloads = []
  page.on("download", download => downloads.push(download))
  page.on("pageerror", (error) => report.pageErrors.push(error.message))
  const url = new URL("/@fs" + path.join(fixture, "index.html"), server.resolvedUrls.local[0])
  await page.goto(url.href, { waitUntil: "domcontentloaded", timeout: 120000 })
  await page.waitForFunction(() => ["passed", "failed"].includes(window.__pluginGuiWindowResult?.status), undefined, { timeout: 180000 })
  report.fixture = await page.evaluate(() => window.__pluginGuiWindowResult)
  report.downloads = []
  for (const download of downloads) {
    const filename = await download.path()
    report.downloads.push({name:download.suggestedFilename(), text:await fs.readFile(filename, "utf8")})
  }
  if (report.downloads.length !== 1 || report.downloads[0].name !== "gw.txt" || report.downloads[0].text !== "GW bytes") throw Error("Expected owned gw.txt download with GW bytes")
  if (report.fixture.status === "passed" && !report.pageErrors.length && report.fixture.cleaned && report.fixture.mounted) report.status = "passed"
} catch (error) {
  report.failure = String(error)
} finally {
  if (browser) await browser.close()
  await server.close()
  await fs.writeFile(result, JSON.stringify(report))
}
if (report.status !== "passed") process.exitCode = 1
