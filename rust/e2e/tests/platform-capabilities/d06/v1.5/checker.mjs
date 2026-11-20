#!/usr/bin/env bun

import { resolve, join } from "node:path"
import { pathToFileURL } from "node:url"

const HTTP_TIMEOUT_MS = 15_000
const PTY_TIMEOUT_MS = 20_000
const CHECKER_TIMEOUT_MS = 90_000
const FS_BYTES = Buffer.from("D06_FS\n")
const checkerDeadline = Date.now() + CHECKER_TIMEOUT_MS

let stage = "arguments"
let ptyID
let childPID
let socket
let headers
let baseURL
let workspace
const evidence = {
  statusCodes: {},
  ptyMarkers: [],
  requestDiagnostics: [],
  evidenceLimits: ["packaged desktop lifecycle is checked by the separate desktop adapter"],
}

try {
  const args = parseArgs(process.argv.slice(2))
  workspace = resolve(args.workspace)
  const ownedRoot = resolve(args.ownedRoot)

  stage = "service-discovery"
  const module = await beforeDeadline(import(pathToFileURL(args.clientService).href))
  const endpoint = await beforeDeadline(module.Service.discover({
    file: join(ownedRoot, "state/opencode/service.json"),
    version: "2.0.16",
  }))
  if (!endpoint || typeof endpoint.url !== "string" || endpoint.auth?.type !== "basic") fail("service-unavailable")
  const serviceURL = new URL(endpoint.url)
  if (
    serviceURL.protocol !== "http:" ||
    !/^http:\/\/(?:\[[^\]]+\]|[^/:?#]+):\d+(?:[/?#]|$)/i.test(endpoint.url) ||
    serviceURL.username ||
    serviceURL.password
  ) {
    fail("service-endpoint-invalid")
  }
  if (serviceURL.hostname === "0.0.0.0") serviceURL.hostname = "127.0.0.1"
  if (!isLoopback(serviceURL.hostname)) fail("service-endpoint-not-loopback")
  baseURL = serviceURL.toString().replace(/\/$/, "")
  headers = new Headers(module.Service.headers(endpoint))
  headers.set("x-opencode-directory", workspace)

  stage = "info-before"
  const infoBefore = await getInfo()
  evidence.backendPID = infoBefore.pid
  evidence.statusCodes.infoBefore = infoBefore.status
  if (infoBefore.status !== 200 || infoBefore.version !== "2.0.16" || infoBefore.pid !== args.expectedPID) {
    fail("backend-info-before-mismatch")
  }

  stage = "fs-write"
  const writeResponse = await requestScoped("/api/experimental/fs/write?path=dc/data.txt", {
    method: "POST",
    headers: new Headers([...headers, ["content-type", "application/octet-stream"]]),
    body: FS_BYTES,
  })
  evidence.statusCodes.fsWrite = writeResponse.status
  if (writeResponse.status !== 200) fail("fs-write-status-mismatch")
  const writeJSON = await readJSON(writeResponse)
  if (writeJSON?.data?.path !== join(workspace, "dc/data.txt")) fail("fs-write-path-mismatch")

  stage = "fs-read"
  const readResponse = await requestScoped("/api/fs/read/dc/data.txt", { headers })
  evidence.statusCodes.fsRead = readResponse.status
  if (readResponse.status !== 200) fail("fs-read-status-mismatch")
  if ((readResponse.headers.get("content-type") ?? "").split(";", 1)[0].trim().toLowerCase() !== "text/plain") {
    fail("fs-read-content-type-mismatch")
  }
  const rawFSMatch = Buffer.from(await readResponse.arrayBuffer()).equals(FS_BYTES)
  evidence.fsRawBytesMatch = rawFSMatch
  if (!rawFSMatch) fail("fs-read-bytes-mismatch")

  stage = "pty-create"
  const script = "test -t 0 && test -t 1 || exit 31; printf 'D06_READY\\n'; IFS= read -r input; [ \"$input\" = D06_INPUT ] || exit 32; printf 'D06_OK\\n'"
  const ptyResponse = await requestScoped("/api/pty", {
    method: "POST",
    headers: new Headers([...headers, ["content-type", "application/json"]]),
    body: JSON.stringify({ command: "/bin/sh", args: ["-c", script], cwd: workspace }),
  })
  evidence.statusCodes.ptyCreate = ptyResponse.status
  if (ptyResponse.status !== 200) fail("pty-create-status-mismatch")
  const ptyJSON = await readJSON(ptyResponse)
  ptyID = ptyJSON?.data?.id
  childPID = ptyJSON?.data?.pid
  evidence.childPID = childPID
  evidence.ptyID = ptyID
  if (typeof ptyID !== "string" || !Number.isSafeInteger(childPID) || childPID <= 0) fail("pty-create-shape-mismatch")
  const ptyPath = `/api/pty/${encodeURIComponent(ptyID)}`

  stage = "pty-connect"
  const markers = await runPTY(ptyID)
  evidence.ptyMarkers = [markers.ready, markers.inputSent, markers.ok]
  if (markers.ready !== "D06_READY" || markers.ok !== "D06_OK") fail("pty-marker-mismatch")

  stage = "pty-exit"
  const stateJSON = await waitForPTYExit(ptyPath)
  evidence.ptyExitCode = stateJSON.data.exitCode

  stage = "pty-delete"
  const deleteResponse = await requestScoped(ptyPath, { method: "DELETE", headers })
  evidence.statusCodes.ptyDelete = deleteResponse.status
  if (deleteResponse.status !== 204) fail("pty-delete-status-mismatch")
  ptyID = undefined

  stage = "pty-gone"
  const goneResponse = await requestScoped(ptyPath, { headers })
  evidence.statusCodes.ptyAfterDelete = goneResponse.status
  if (goneResponse.status !== 404) fail("pty-gone-status-mismatch")
  const childPIDAbsent = await waitForPIDGone(childPID, 2_000)
  evidence.childPIDAbsent = childPIDAbsent
  if (!childPIDAbsent) fail("pty-child-pid-present")

  stage = "info-after"
  const infoAfter = await getInfo()
  evidence.statusCodes.infoAfter = infoAfter.status
  if (
    infoAfter.status !== 200 ||
    infoAfter.version !== infoBefore.version ||
    infoAfter.pid !== infoBefore.pid ||
    infoAfter.pid !== args.expectedPID
  ) {
    fail("backend-info-after-mismatch")
  }

  output({
    status: "passed",
    ...evidence,
  })
} catch (error) {
  const cleanup = await cleanupPTY()
  output({
    status: "failed",
    stage,
    category: error?.category ?? "operation-failed",
    ...evidence,
    cleanup,
  })
  process.exitCode = 1
}

function parseArgs(argv) {
  const result = {}
  const names = new Map([
    ["--client-service", "clientService"],
    ["--owned-root", "ownedRoot"],
    ["--workspace", "workspace"],
    ["--expected-pid", "expectedPID"],
  ])
  for (let index = 0; index < argv.length; index += 2) {
    const name = names.get(argv[index])
    const value = argv[index + 1]
    if (!name || !value || value.startsWith("--") || result[name] !== undefined) fail("invalid-arguments")
    result[name] = name === "expectedPID" ? Number(value) : value
  }
  if (Object.keys(result).length !== names.size || !Number.isSafeInteger(result.expectedPID) || result.expectedPID <= 0) {
    fail("invalid-arguments")
  }
  return result
}

async function request(path, options = {}) {
  const target = path.startsWith("http://") ? path : `${baseURL}${path}`
  const url = new URL(target)
  const method = options.method ?? "GET"
  const started = Date.now()
  const remaining = checkerDeadline - started
  if (remaining <= 0) fail("checker-deadline-expired")
  const signal = AbortSignal.timeout(Math.min(HTTP_TIMEOUT_MS, remaining))
  try {
    const response = await fetch(target, {
    ...options,
    redirect: "error",
      signal,
    })
    evidence.requestDiagnostics.push({
      phase: stage,
      method,
      pathname: url.pathname,
      elapsedMs: Date.now() - started,
      status: response.status,
      mediaType: mediaType(response.headers.get("content-type")),
    })
    return response
  } catch (error) {
    evidence.requestDiagnostics.push({
      phase: stage,
      method,
      pathname: url.pathname,
      elapsedMs: Date.now() - started,
      exceptionName: safeToken(error?.name),
      code: safeToken(error?.code),
      causeCode: safeToken(error?.cause?.code),
      aborted: signal.aborted || error?.name === "AbortError",
      timedOut: error?.name === "TimeoutError" || signal.aborted,
    })
    throw error
  }
}

async function requestScoped(path, options = {}) {
  const url = new URL(`${baseURL}${path}`)
  url.searchParams.set("location[directory]", workspace)
  return request(url.toString(), options)
}

async function getInfo() {
  const response = await request("/api/info", { headers })
  const value = await readJSON(response)
  return { status: response.status, version: value?.version, pid: value?.pid }
}

async function waitForPTYExit(path) {
  const deadline = Math.min(Date.now() + PTY_TIMEOUT_MS, checkerDeadline)
  while (Date.now() < deadline) {
    const response = await requestScoped(path, { headers })
    evidence.statusCodes.ptyGet = response.status
    if (response.status !== 200) fail("pty-get-status-mismatch")
    const value = await readJSON(response)
    if (value?.data?.status === "exited") {
      evidence.ptyExitCode = value.data.exitCode
      if (value.data.exitCode !== 0) fail("pty-exit-state-mismatch")
      return value
    }
    await new Promise((resolveDelay) => setTimeout(resolveDelay, 50))
  }
  fail("pty-exit-timeout")
}

async function readJSON(response) {
  try {
    return await response.json()
  } catch {
    fail("response-json-invalid")
  }
}

function runPTY(id) {
  return new Promise((resolveMarkers, rejectMarkers) => {
    const url = new URL(`${baseURL}/api/pty/${encodeURIComponent(id)}/connect`)
    url.searchParams.set("cursor", "0")
    url.searchParams.set("location[directory]", workspace)
    const started = Date.now()
    if (checkerDeadline <= started) return rejectMarkers(new Error("checker-deadline-expired"))
    try {
      socket = new WebSocket(url, { headers: Object.fromEntries(headers) })
    } catch (error) {
      evidence.requestDiagnostics.push({
        phase: stage,
        method: "GET",
        pathname: url.pathname,
        elapsedMs: Date.now() - started,
        exceptionName: safeToken(error?.name),
        code: safeToken(error?.code),
        causeCode: safeToken(error?.cause?.code),
        aborted: false,
        timedOut: false,
      })
      return rejectMarkers(error)
    }
    let handshakeRecorded = false
    let timeout = setTimeout(() => {
      if (!handshakeRecorded) {
        evidence.requestDiagnostics.push({
          phase: stage,
          method: "GET",
          pathname: url.pathname,
          elapsedMs: Date.now() - started,
          exceptionName: "TimeoutError",
          aborted: true,
          timedOut: true,
        })
      }
      finish(new Error("pty-timeout"))
    }, Math.min(HTTP_TIMEOUT_MS, checkerDeadline - started))
    let terminal = ""
    let sent = false
    let settled = false
    const finish = (error, value) => {
      if (settled) return
      settled = true
      clearTimeout(timeout)
      if (error) {
        try { socket.close() } catch {}
        rejectMarkers(error)
        return
      }
      resolveMarkers(value)
    }
    socket.addEventListener("open", () => {
      handshakeRecorded = true
      clearTimeout(timeout)
      timeout = setTimeout(() => finish(new Error("pty-timeout")), Math.min(PTY_TIMEOUT_MS, checkerDeadline - Date.now()))
      evidence.requestDiagnostics.push({
        phase: stage,
        method: "GET",
        pathname: url.pathname,
        elapsedMs: Date.now() - started,
        status: 101,
        mediaType: null,
      })
    })
    socket.addEventListener("message", async (event) => {
      const bytes = await messageBytes(event.data)
      if (bytes.length && bytes[0] === 0) return
      terminal += bytes.toString("utf8")
      if (!sent && terminal.replaceAll("\r\n", "\n").includes("D06_READY\n")) {
        sent = true
        evidence.ptyReady = "D06_READY"
        evidence.ptyMarkers.push("D06_READY")
        socket.send("D06_INPUT\n")
        evidence.ptyInputSent = "D06_INPUT\n"
        evidence.ptyMarkers.push("D06_INPUT\n")
      }
      const normalized = terminal.replaceAll("\r\n", "\n")
      if (sent && normalized.includes("D06_READY\n") && normalized.includes("D06_OK\n")) {
        evidence.ptyOK = "D06_OK"
        evidence.ptyMarkers.push("D06_OK")
        try { socket.close() } catch {}
        finish(undefined, { ready: "D06_READY", inputSent: "D06_INPUT\n", ok: "D06_OK" })
      }
    })
    socket.addEventListener("error", (event) => {
      if (!handshakeRecorded) evidence.requestDiagnostics.push({
        phase: stage,
        method: "GET",
        pathname: url.pathname,
        elapsedMs: Date.now() - started,
        exceptionName: safeToken(event?.error?.name ?? "WebSocketError"),
        code: safeToken(event?.error?.code),
        causeCode: safeToken(event?.error?.cause?.code),
        aborted: false,
        timedOut: false,
      })
      finish(new Error("pty-socket-error"))
    })
    socket.addEventListener("close", () => {
      if (!settled) finish(new Error("pty-socket-closed"))
    })
  })
}

async function messageBytes(data) {
  if (typeof data === "string") return Buffer.from(data)
  if (data instanceof ArrayBuffer) return Buffer.from(data)
  if (ArrayBuffer.isView(data)) return Buffer.from(data.buffer, data.byteOffset, data.byteLength)
  if (data instanceof Blob) return Buffer.from(await data.arrayBuffer())
  return Buffer.alloc(0)
}

async function cleanupPTY() {
  if (socket && socket.readyState < WebSocket.CLOSING) {
    try { socket.close() } catch {}
  }
  if (!ptyID) return { deleteAttempted: false, childPIDAbsent: childPID ? await waitForPIDGone(childPID, 1_000) : null }
  try {
    const response = await requestScoped(`/api/pty/${encodeURIComponent(ptyID)}`, { method: "DELETE", headers })
    ptyID = undefined
    return { deleteAttempted: true, deleteStatus: response.status, childPIDAbsent: childPID ? await waitForPIDGone(childPID, 1_000) : null }
  } catch {
    return { deleteAttempted: true, childPIDAbsent: childPID ? await waitForPIDGone(childPID, 1_000) : null }
  }
}

async function waitForPIDGone(pid, timeout) {
  const deadline = Math.min(Date.now() + timeout, checkerDeadline)
  while (pid && Date.now() < deadline) {
    try {
      process.kill(pid, 0)
    } catch (error) {
      if (error?.code === "ESRCH") return true
    }
    await new Promise((resolveDelay) => setTimeout(resolveDelay, 40))
  }
  return false
}

function beforeDeadline(promise) {
  const remaining = checkerDeadline - Date.now()
  if (remaining <= 0) return Promise.reject(new Error("checker-deadline-expired"))
  return new Promise((resolvePromise, rejectPromise) => {
    const timer = setTimeout(() => rejectPromise(new Error("checker-deadline-expired")), remaining)
    Promise.resolve(promise).then(
      (value) => {
        clearTimeout(timer)
        resolvePromise(value)
      },
      (error) => {
        clearTimeout(timer)
        rejectPromise(error)
      },
    )
  })
}

function isLoopback(hostname) {
  const host = hostname.replace(/^\[|\]$/g, "").toLowerCase()
  return host === "localhost" || host === "::1" || host.startsWith("127.")
}

function fail(category) {
  const error = new Error(category)
  error.category = category
  throw error
}

function mediaType(value) {
  return value?.split(";", 1)[0].trim().toLowerCase() ?? null
}

function safeToken(value) {
  if (typeof value !== "string") return undefined
  return /^[A-Za-z0-9_.-]{1,40}$/.test(value) ? value : undefined
}

function output(value) {
  process.stdout.write(`${JSON.stringify(value)}\n`)
}
