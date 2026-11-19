import { pathToFileURL } from "node:url"

const CASE_ID = "WC-SESSION-READ"
const SESSION_ID = "ses_web_consumer"
const TITLE = "WEB_CONSUMER_SEEDED"
const TIMEOUT_MS = 60_000

function argument(name) {
  const index = process.argv.indexOf(name)
  if (index < 0 || !process.argv[index + 1]) throw new Error(`Missing ${name}`)
  return process.argv[index + 1]
}

function fail(message) {
  process.stderr.write(`${CASE_ID} failed: ${message}\n`)
  process.exitCode = 1
}

let browser
let context

try {
  const appOrigin = new URL(argument("--app-origin"))
  const apiOrigin = new URL(argument("--api-origin"))
  const chromiumPath = argument("--chromium")
  const playwrightPath = argument("--playwright")
  const screenshotPath = argument("--screenshot")
  const password = process.env.OPENCODE_PASSWORD
  if (!password) throw new Error("OPENCODE_PASSWORD is unavailable")
  if (appOrigin.hostname !== "127.0.0.1" || apiOrigin.hostname !== "127.0.0.1") {
    throw new Error("Both origins must use host 127.0.0.1")
  }
  if (appOrigin.protocol !== "http:" || apiOrigin.protocol !== "http:") {
    throw new Error("Both origins must use HTTP")
  }

  const { chromium } = await import(pathToFileURL(playwrightPath).href)
  browser = await chromium.launch({
    executablePath: chromiumPath,
    headless: true,
    args: ["--disable-dev-shm-usage"],
  })
  context = await browser.newContext({ locale: "en-US", viewport: { width: 1280, height: 900 } })
  const page = await context.newPage()
  page.setDefaultTimeout(TIMEOUT_MS)

  const apiBase = apiOrigin.toString().replace(/\/$/, "")
  const encodedApi = Buffer.from(apiBase).toString("base64url")
  const token = Buffer.from(`opencode:${password}`).toString("base64")
  const target = new URL(`${appOrigin.toString().replace(/\/$/, "")}/server/${encodedApi}/session/${SESSION_ID}`)
  target.searchParams.set("auth_token", token)

  let resolveApiRead
  const matchingRead = new Promise((resolve) => { resolveApiRead = resolve })
  page.on("response", async (response) => {
    try {
      if (response.status() !== 200) return
      const responseUrl = new URL(response.url())
      if (responseUrl.origin !== apiBase) return
      const isList = responseUrl.pathname === "/api/session"
      const isItem = responseUrl.pathname === `/api/session/${SESSION_ID}`
      if (!isList && !isItem) return
      const request = response.request()
      if (request.method() !== "GET") return
      const headers = await request.allHeaders()
      if (headers.authorization !== `Basic ${token}`) return
      const body = await response.json()
      const data = body?.data
      const records = Array.isArray(data) ? data : [data]
      const session = records.find((record) => record?.id === SESSION_ID && record?.title === TITLE)
      if (!session) return
      resolveApiRead({
        method: request.method(),
        path: responseUrl.pathname,
        status: response.status(),
        authorizationPresent: true,
        id: session.id,
        title: session.title,
      })
    } catch {
      // Ignore unrelated or non-JSON public responses.
    }
  })

  let timeoutHandle
  const timeout = new Promise((_, reject) => {
    timeoutHandle = setTimeout(() => reject(new Error("Browser flow exceeded 60 seconds")), TIMEOUT_MS)
  })
  const runFlow = async () => {
    await page.goto(target.toString(), { waitUntil: "domcontentloaded" })
    await page.waitForFunction(() => !new URL(window.location.href).searchParams.has("auth_token"))
    const titleLocator = page.getByText(TITLE, { exact: true }).filter({ visible: true }).first()
    await titleLocator.waitFor({ state: "visible" })
    const visible = await titleLocator.evaluate((node) => {
      const style = window.getComputedStyle(node)
      const rect = node.getBoundingClientRect()
      return style.visibility !== "hidden" && style.display !== "none" && rect.width > 0 && rect.height > 0
    })
    if (!visible) throw new Error("Expected session title is not visible")
    await page.screenshot({ path: screenshotPath, fullPage: true })
    const apiRead = await matchingRead
    const finalUrl = new URL(page.url())
    if (finalUrl.searchParams.has("auth_token")) throw new Error("Final browser URL still contains auth_token")
    process.stdout.write(`${JSON.stringify({
      caseID: CASE_ID,
      browserVersion: browser.version(),
      finalUrl: page.url(),
      titleVisible: true,
      screenshot: screenshotPath,
      apiRead,
    })}\n`)
  }
  try {
    await Promise.race([runFlow(), timeout])
  } finally {
    clearTimeout(timeoutHandle)
  }
} catch (error) {
  const message = error instanceof Error ? error.message : "Unknown failure"
  fail(message.replace(/https?:\/\/\S+/g, "[url]").replace(/opencode:[^\s]+/g, "[credential]"))
} finally {
  await context?.close().catch(() => {})
  await browser?.close().catch(() => {})
}
