import assert from 'node:assert/strict'
import { spawn } from 'node:child_process'
import { pathToFileURL } from 'node:url'

const options = Object.fromEntries(process.argv.slice(2).flatMap((value, index, all) => value.startsWith('--') ? [[value.slice(2), all[index + 1]]] : []))
let app
let child
let helper
let exited
let stage = 'start'
let failure
let requestResult
let titleVisible = false
let screenshot
let exitCode
let version = 'unknown'
let pid
let seedSummary

function progress(value) {
  process.stderr.write(`DL_STAGE ${value}\n`)
}

function withTimeout(task, ms, label) {
  let timer
  return Promise.race([
    Promise.resolve().then(task),
    new Promise((_, reject) => { timer = setTimeout(() => reject(new Error(label)), ms) }),
  ]).finally(() => clearTimeout(timer))
}

async function startup() {
  for (const key of ['electron', 'playwright', 'launch-root', 'opencode-root', 'service-helper', 'node', 'workspace', 'screenshot']) {
    assert.ok(options[key])
  }
  const { _electron } = await import(pathToFileURL(options.playwright).href)
  app = await _electron.launch({
    executablePath: options.electron,
    args: ['--no-sandbox', '--disable-dev-shm-usage', options['launch-root']],
    env: process.env,
    timeout: 90000,
  })
  progress('launched')
  child = app.process()
  pid = child.pid
  exited = new Promise((resolve) => child.once('exit', resolve))
  const page = await app.firstWindow({ timeout: 90000 })
  progress('window')

  helper = spawn(options.node, [options['service-helper'], '--owned-root', options['opencode-root'], '--workspace', options.workspace, '--mode', 'seed'], {
    stdio: ['ignore', 'pipe', 'ignore'],
    env: process.env,
  })
  let helperOutput = ''
  helper.stdout.setEncoding('utf8')
  helper.stdout.on('data', (chunk) => { helperOutput += chunk })
  const helperResult = await withTimeout(() => new Promise((resolve, reject) => {
    helper.once('error', () => reject(new Error('helper start failed')))
    helper.once('close', (code) => code === 0 ? resolve(helperOutput) : reject(new Error('helper failed')))
  }), 90000, 'helper timed out')

  let helperData
  try { helperData = JSON.parse(helperResult) } catch { throw new Error('helper response invalid') }
  assert.equal(helperData.seed?.status, 200)
  assert.equal(helperData.seed?.id, 'ses_desktop_consumer')
  assert.equal(helperData.seed?.title, 'DESKTOP_CONSUMER_SEEDED')
  assert.ok(helperData.baseUrl && helperData.authorization)
  const authorization = helperData.authorization
  const base = new URL(helperData.baseUrl)
  const expectedID = helperData.seed.id
  const expectedTitle = helperData.seed.title
  seedSummary = { status: 200, id: expectedID, title: expectedTitle }
  helperOutput = ''
  progress('seeded')
  return { page, authorization, base, expectedID, expectedTitle }
}

async function browserFlow(context) {
  const { page, authorization, base, expectedID, expectedTitle } = context
  const qualifiedRead = new Promise((resolve) => {
    page.on('requestfinished', async (request) => {
      try {
        if (request.method() !== 'GET') return
        const url = new URL(request.url())
        if (url.origin !== base.origin) return
        if (url.pathname !== '/api/session' && url.pathname !== `/api/session/${expectedID}`) return
        const response = await request.response()
        if (!response || response.status() !== 200) return
        const headers = await request.allHeaders()
        if (headers.authorization !== authorization || !authorization.startsWith('Basic ')) return
        let body
        try { body = await response.json() } catch { return }
        const data = body?.data
        const session = Array.isArray(data) ? data.find((item) => item?.id === expectedID) : data
        if (session?.id !== expectedID || session?.title !== expectedTitle) return
        resolve({ method: request.method(), path: url.pathname, status: response.status(), authorizationMatches: true, id: session.id, title: session.title })
      } catch {
        // Invalid and unrelated requests cannot satisfy this public read.
      }
    })
  })

  progress('reload')
  await page.reload({ waitUntil: 'domcontentloaded', timeout: 60000 })
  const matchingTitles = page.getByText(expectedTitle, { exact: true })
  await matchingTitles.first().waitFor({ state: 'attached', timeout: 60000 })
  let homeTitle
  for (const title of await matchingTitles.all()) {
    if (await title.isVisible()) {
      homeTitle = title
      break
    }
  }
  assert.ok(homeTitle)
  await homeTitle.click({ timeout: 60000 })
  progress('home-click')
  await page.getByRole('heading', { name: expectedTitle, exact: true }).first().waitFor({ state: 'visible', timeout: 60000 })
  titleVisible = true
  progress('heading')
  requestResult = await qualifiedRead
  progress('api-read')
  await page.screenshot({ path: options.screenshot })
  screenshot = options.screenshot
  version = await app.evaluate(({ app }) => app.getVersion())
}

try {
  stage = 'startup'
  progress('start')
  const context = await withTimeout(startup, 90000, 'startup timed out')
  stage = 'browser-flow'
  await withTimeout(() => browserFlow(context), 60000, 'browser flow timed out')
  stage = 'graceful-quit'
  progress('quit')
  app.evaluate(({ app }) => app.quit()).catch(() => {})
  exitCode = await withTimeout(() => exited, 20000, 'electron exit timed out')
  assert.equal(exitCode, 0)
  progress('closed')
} catch {
  failure = { caseID: 'DL-SESSION-READ', failedStage: stage, errorCategory: `${stage}_failed` }
} finally {
  if (helper && helper.exitCode === null) {
    const helperClosed = new Promise((resolve) => helper.once('close', resolve))
    helper.kill('SIGTERM')
    try { await withTimeout(() => helperClosed, 2000, 'helper termination timed out') } catch {}
  }
  if (app && child?.exitCode === null) {
    try { await withTimeout(() => app.close(), 2000, 'close timed out') } catch {}
  }
  if (child && child.exitCode === null) {
    child.kill('SIGTERM')
    if (exited) {
      try { await withTimeout(() => exited, 2000, 'termination timed out') } catch {}
    }
  }
}

if (failure) {
  process.stdout.write(`${JSON.stringify(failure)}\n`, () => process.exit(1))
} else {
  process.stdout.write(`${JSON.stringify({
    caseID: 'DL-SESSION-READ',
    desktop: { version, pid, exitCode },
    seed: seedSummary,
    consumer: {
      request: requestResult && { method: requestResult.method, path: requestResult.path, status: requestResult.status, authorizationPresent: requestResult.authorizationMatches, id: requestResult.id, title: requestResult.title },
      titleVisible,
      screenshot,
    },
    adapterCompletion: 'explicit-after-electron-exit',
  })}\n`, () => process.exit(0))
}
