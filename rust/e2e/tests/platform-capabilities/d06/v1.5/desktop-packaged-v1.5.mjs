#!/usr/bin/env node

import { execFileSync, spawnSync } from "node:child_process"
import { statSync, writeFileSync } from "node:fs"
import { dirname, join } from "node:path"
import { fileURLToPath, pathToFileURL } from "node:url"

const TOTAL_TIMEOUT_MS = 260_000
const LAUNCH_TIMEOUT_MS = 65_000
const HELPER_TIMEOUT_MS = 95_000
const INFO_TIMEOUT_MS = 55_000
const QUIT_TIMEOUT_MS = 25_000

class StageFailure extends Error {
  constructor(category) {
    super(category)
    this.category = category
  }
}

const deadline = Date.now() + TOTAL_TIMEOUT_MS
const launchDeadline = Date.now() + LAUNCH_TIMEOUT_MS
let args
let electronApp
let child
let processStatus = { exitCode: null, signal: null, reaped: false }
let capabilities
let exited
let stage = "setup"

try {
  setStage("setup")
  args = parseArgs(process.argv.slice(2))
  requireFile(args.electron, "packaged-executable-missing")
  requireFile(args.playwright, "playwright-helper-missing")
  requireFile(args.serviceHelper, "service-helper-missing")
  requireFile(args.clientService, "client-service-missing")
  requireDirectory(args.workspace, "workspace-missing")
  requireDirectory(args.ownedRoot, "owned-root-missing")

  setStage("playwright-load")
  const playwright = await bounded(
    import(pathToFileURL(args.playwright).href),
    remaining(TOTAL_TIMEOUT_MS),
    "playwright-load-timeout",
  )
  if (typeof playwright._electron?.launch !== "function") fail("playwright-electron-unavailable")

  setStage("electron-launch")
  electronApp = await bounded(
    playwright._electron.launch({
      executablePath: args.electron,
      args: ["--no-sandbox", "--disable-dev-shm-usage"],
      cwd: args.workspace,
      env: process.env,
      timeout: remainingUntil(launchDeadline),
      dumpio: false,
    }),
    LAUNCH_TIMEOUT_MS,
    "electron-launch-timeout",
  )
  child = electronApp.process()
  exited = observeProcess(child)

  setStage("first-window")
  const window = await bounded(electronApp.firstWindow(), remainingUntil(launchDeadline), "first-window-timeout")
  if (!window) fail("window-not-observed")
  const desktop = await bounded(
    electronApp.evaluate(({ app }) => ({
      packaged: app.isPackaged,
      version: app.getVersion(),
      electronVersion: process.versions.electron,
    })),
    remaining(LAUNCH_TIMEOUT_MS),
    "desktop-evaluation-timeout",
  )
  if (desktop.packaged !== true) fail("app-not-packaged")
  if (desktop.version !== "2.0.16") fail("app-version-mismatch")
  if (desktop.electronVersion !== "44.4.3") fail("electron-version-mismatch")

  setStage("backend-info")
  const backend = readBackendInfo(args.serviceHelper, args.ownedRoot)
  if (backend.status !== 200) fail("backend-status-mismatch")
  if (backend.version !== "2.0.16") fail("backend-version-mismatch")
  if (!Number.isSafeInteger(backend.pid) || backend.pid <= 0) fail("backend-pid-invalid")
  if (backend.bundledCLIMatches !== true) fail("bundled-cli-mismatch")

  setStage("capabilities")
  capabilities = runCapabilities(args, backend.pid)

  setStage("natural-quit")
  try {
    await bounded(electronApp.evaluate(({ app }) => app.quit()), remaining(QUIT_TIMEOUT_MS), "app-quit-timeout")
  } catch (error) {
    if (error instanceof StageFailure && error.category === "app-quit-timeout") throw error
  }
  setStage("child-exit")
  const status = await bounded(exited, remaining(QUIT_TIMEOUT_MS), "natural-exit-timeout")
  processStatus = status
  if (status.exitCode !== 0 || status.signal !== null) fail("natural-exit-not-clean")
  setStage("child-pid-absence")
  if (!(await bounded(waitForPidGone(child.pid), Math.min(5_000, remaining(QUIT_TIMEOUT_MS)), "pid-absence-timeout"))) {
    fail("electron-pid-still-present")
  }
  status.reaped = true

  await writeJSON({
    status: "passed",
    tupleId: "D06",
    desktop: {
      packaged: desktop.packaged,
      version: desktop.version,
      electronVersion: desktop.electronVersion,
      windowObserved: true,
      pid: child.pid,
      exitCode: status.exitCode,
      signal: status.signal,
      reaped: status.reaped,
      naturalExit: status.exitCode === 0 && status.signal === null,
    },
    backend,
    capabilities,
  })
  process.exit(0)
} catch (error) {
  const category = error instanceof StageFailure ? error.category : "operation-failed"
  if (child) {
    if (exited) {
      if (electronApp && child.exitCode === null && child.signalCode === null) {
        try {
          await bounded(electronApp.evaluate(({ app }) => app.quit()), 5_000, "cleanup-quit-timeout")
        } catch {}
      }
      try {
        processStatus = await bounded(exited, 10_000, "cleanup-exit-timeout")
      } catch {
        if (child.exitCode === null && child.signalCode === null) {
          child.kill()
          try {
            processStatus = await bounded(exited, 5_000, "cleanup-exit-timeout")
          } catch {}
        }
      }
      if (processStatus.exitCode !== null || processStatus.signal !== null) {
        try {
          processStatus.reaped = await bounded(waitForPidGone(child.pid), 5_000, "cleanup-pid-timeout")
        } catch {}
      }
    }
    processStatus = {
      exitCode: processStatus.exitCode ?? child.exitCode,
      signal: processStatus.signal ?? child.signalCode,
      reaped: processStatus.reaped,
    }
  }
  await writeJSON({ status: "failed", tupleId: "D06", stage, category, process: processStatus })
  process.exit(1)
}

function parseArgs(argv) {
  const result = {}
  for (let index = 0; index < argv.length; index += 2) {
    const key = argv[index]
    const value = argv[index + 1]
    if (!key?.startsWith("--") || !value || value.startsWith("--")) fail("invalid-arguments")
    const name = {
      "--electron": "electron",
      "--playwright": "playwright",
      "--service-helper": "serviceHelper",
      "--client-service": "clientService",
      "--workspace": "workspace",
      "--owned-root": "ownedRoot",
    }[key]
    if (!name || result[name]) fail("invalid-arguments")
    result[name] = value
  }
  if (Object.keys(result).length !== 6) fail("required-argument-missing")
  return result
}

function requireFile(file, category) {
  try {
    if (!file || !statSync(file).isFile() || statSync(file).size === 0) fail(category)
  } catch {
    fail(category)
  }
}

function requireDirectory(directory, category) {
  try {
    if (!directory || !statSync(directory).isDirectory()) fail(category)
  } catch {
    fail(category)
  }
}

function readBackendInfo(helper, ownedRoot) {
  let output
  try {
    output = execFileSync(helper, ["info", ownedRoot], {
      encoding: "utf8",
      timeout: remaining(INFO_TIMEOUT_MS),
      env: process.env,
      stdio: ["ignore", "pipe", "ignore"],
      maxBuffer: 16 * 1024,
    })
  } catch {
    fail("backend-info-failed")
  }
  let value
  try {
    value = JSON.parse(output)
  } catch {
    fail("backend-info-invalid-json")
  }
  if (
    !value ||
    typeof value !== "object" ||
    Object.keys(value).sort().join(",") !== "bundledCLIMatches,pid,status,version"
  ) {
    fail("backend-info-invalid-shape")
  }
  return {
    status: value.status,
    version: value.version,
    pid: value.pid,
    bundledCLIMatches: value.bundledCLIMatches,
  }
}

function runCapabilities(args, expectedPID) {
  const testFile = join(dirname(fileURLToPath(import.meta.url)), "checker.mjs")
  requireFile(testFile, "capability-checker-missing")
  const result = spawnSync(
    "bun",
    [
      testFile,
      "--client-service",
      args.clientService,
      "--owned-root",
      args.ownedRoot,
      "--workspace",
      args.workspace,
      "--expected-pid",
      String(expectedPID),
    ],
    {
      encoding: "utf8",
      timeout: remaining(HELPER_TIMEOUT_MS),
      env: process.env,
      stdio: ["ignore", "pipe", "ignore"],
      maxBuffer: 128 * 1024,
    },
  )
  const artifact = join(args.ownedRoot, "d06-capabilities.json")
  writeFileSync(artifact, result.stdout ?? "")
  let value
  try {
    value = JSON.parse(result.stdout)
  } catch {
    fail("capability-result-invalid")
  }
  if (result.error || result.status !== 0 || value?.status !== "passed") fail("capability-check-failed")
  return { ...value, artifact }
}

function observeProcess(process) {
  return new Promise((resolve) => {
    process.once("exit", (code, signal) => resolve({ exitCode: code, signal, reaped: false }))
  })
}

async function waitForPidGone(pid) {
  const until = Date.now() + 5_000
  while (pid && Date.now() < until) {
    try {
      process.kill(pid, 0)
    } catch (error) {
      if (error?.code === "ESRCH") return true
    }
    await new Promise((resolve) => setTimeout(resolve, 50))
  }
  return false
}

function bounded(promise, timeout, category) {
  return new Promise((resolve, reject) => {
    const timer = setTimeout(() => reject(new StageFailure(category)), timeout)
    Promise.resolve(promise).then(
      (value) => {
        clearTimeout(timer)
        resolve(value)
      },
      (error) => {
        clearTimeout(timer)
        reject(error)
      },
    )
  })
}

function remaining(limit) {
  return Math.max(1, Math.min(limit, deadline - Date.now()))
}

function remainingUntil(limit) {
  return Math.max(1, Math.min(deadline, limit) - Date.now())
}

function fail(category) {
  throw new StageFailure(category)
}

function writeJSON(value) {
  return new Promise((resolve) => process.stdout.write(`${JSON.stringify(value)}\n`, resolve))
}

function setStage(value) {
  stage = value
  process.stderr.write(`D06_STAGE:${value}\n`)
}

