import assert from "node:assert/strict"
import { lstat, readFile, readdir, realpath } from "node:fs/promises"
import path from "node:path"
import net from "node:net"

const load = (specifier: string) => import(Bun.resolveSync(specifier, process.cwd()))
const [Effect, Sandbox, Location, Config, AppNodeBuilder, LayerNode, ConfigSchema, ChildProcess, AppProcess, fixture] =
  await Promise.all([
    load("effect"),
    load("@opencode/core/sandbox"),
    load("@opencode/core/location"),
    load("@opencode/core/config"),
    load("@opencode/core/effect/app-node-builder"),
    load("@opencode/util/effect/layer-node"),
    load("@opencode/schema/config"),
    load("effect/unstable/process"),
    load("@opencode/util/process"),
    import(`${process.cwd()}/test/fixture/location.ts`),
  ])

const host = "10.77.0.1"
const relayHost = "127.0.0.1"
const relayPort = 18080
const probeMarker = "PB_OWNED_RELAY_CANCEL_PROBE_V1"
const requestMarker = "PB_TUNNEL_REQUEST_V1\n"
const echoMarker = "PB_TUNNEL_ECHO_V1\n"
const ackMarker = "PB_TUNNEL_ACK_V1\n"
const counts = { allowed: 0, denied: 0 }
const listeners: net.Server[] = []
const sockets = new Set<net.Socket>()
const outcomes = {
  deniedConnectRefused: false,
  allowedConnectEstablished: false,
  tunnelMarkersExchanged: false,
  cancellationRequested: false,
  cancellationObserved: false,
  upstreamClosed: false,
  processIdentitiesAbsent: false,
  capturedIdentities: [] as { pid: number; starttime: string; ppid: number; state: string }[],
  capturedProcessCount: 0,
  absentIdentityCount: 0,
  brokerSocketRemoved: false,
  brokerRootRemoved: false,
  workspaceRemoved: false,
  listenersClosed: false,
  relayClosed: false,
}
let failureStage = "fixture-setup"
let resolveAllowedRequest!: () => void
let resolveAllowedAck!: () => void
let resolveAllowedClosed!: () => void
const allowedRequest = new Promise<void>((resolve) => { resolveAllowedRequest = resolve })
const allowedAck = new Promise<void>((resolve) => { resolveAllowedAck = resolve })
const allowedClosed = new Promise<void>((resolve) => { resolveAllowedClosed = resolve })

function listener(kind: "allowed" | "denied") {
  const server = net.createServer((socket) => {
    sockets.add(socket)
    socket.once("close", () => {
      sockets.delete(socket)
      if (kind === "allowed") resolveAllowedClosed()
    })
    if (kind === "denied") {
      counts.denied++
      return
    }

    counts.allowed++
    let received = ""
    let echoSent = false
    let ackObserved = false
    socket.on("data", (chunk) => {
      received += chunk.toString("utf8")
      if (!echoSent && received.includes(requestMarker)) {
        echoSent = true
        resolveAllowedRequest()
        socket.write(echoMarker)
      }
      if (!ackObserved && received.includes(ackMarker)) {
        ackObserved = true
        resolveAllowedAck()
      }
    })
  })
  listeners.push(server)
  return server
}

async function listen(server: net.Server) {
  await new Promise<void>((resolve, reject) => {
    server.once("error", reject)
    server.listen(0, host, () => resolve())
  })
  const address = server.address()
  assert(address && typeof address === "object", "owned listener must have a TCP address")
  return address.port
}

async function waitFor(condition: () => Promise<boolean>, message: string, timeoutMs = 5_000) {
  const deadline = Date.now() + timeoutMs
  while (Date.now() < deadline) {
    if (await condition()) return
    await new Promise((resolve) => setTimeout(resolve, 25))
  }
  assert.equal(await condition(), true, message)
}

async function processRecords() {
  const entries = await readdir("/proc")
  return Promise.all(entries.filter((entry) => /^\d+$/.test(entry)).map(async (entry) => {
    try {
      const stat = await readFile(`/proc/${entry}/stat`, "utf8")
      const close = stat.lastIndexOf(")")
      const fields = stat.slice(close + 2).trim().split(/\s+/)
      return { pid: Number(entry), ppid: Number(fields[1]), starttime: fields[19], state: fields[0] }
    } catch (error) {
      if ((error as NodeJS.ErrnoException).code === "ENOENT") return undefined
      throw error
    }
  }))
}

async function ownedProbeIdentities() {
  const records = (await processRecords()).filter((record): record is NonNullable<typeof record> => record !== undefined)
  const descendants = new Set<number>([process.pid])
  let added = true
  while (added) {
    added = false
    for (const record of records) {
      if (descendants.has(record.ppid) && !descendants.has(record.pid)) {
        descendants.add(record.pid)
        added = true
      }
    }
  }
  const candidates = records.filter((record) => descendants.has(record.pid))
  return Promise.all(candidates.map(async (record) => {
    try {
      const commandLine = (await readFile(`/proc/${record.pid}/cmdline`)).toString("utf8").replaceAll("\0", " ")
      if (!commandLine.includes(probeMarker)) return undefined
      return { pid: record.pid, starttime: record.starttime, ppid: record.ppid, state: record.state }
    } catch (error) {
      if ((error as NodeJS.ErrnoException).code === "ENOENT") return undefined
      throw error
    }
  })).then((items) => items.filter((item): item is NonNullable<typeof item> => item !== undefined))
}

async function processIdentityGone(identity: { pid: number; starttime: string; ppid: number; state: string }) {
  try {
    const stat = await readFile(`/proc/${identity.pid}/stat`, "utf8")
    const close = stat.lastIndexOf(")")
    const fields = stat.slice(close + 2).trim().split(/\s+/)
    return fields[19] !== identity.starttime
  } catch (error) {
    if ((error as NodeJS.ErrnoException).code === "ENOENT") return true
    throw error
  }
}

async function closeListeners() {
  await Promise.all(listeners.map((server) => new Promise<void>((resolve) => {
    for (const socket of sockets) socket.destroy()
    if (!server.listening) return resolve()
    server.close(() => resolve())
  })))
}

async function exists(pathname: string) {
  try {
    await lstat(pathname)
    return true
  } catch (error) {
    if ((error as NodeJS.ErrnoException).code === "ENOENT") return false
    throw error
  }
}

function check(stage: string, actual: unknown, expected: unknown, message: string) {
  failureStage = stage
  assert.deepEqual(actual, expected, message)
}

async function execute() {
  failureStage = "owned-listener-setup"
  const allowedPort = await listen(listener("allowed"))
  const deniedPort = await listen(listener("denied"))
  failureStage = "fixture-layer-setup"
  const configDocument = new ConfigSchema.Document({
    type: "document",
    info: new ConfigSchema.Info({
      sandbox: {
        environment: "all",
        network: { tools: { mode: "restricted", allow: [{ host, ports: [allowedPort], private: true }] } },
      },
    }),
  })
  const layer = AppNodeBuilder.AppNodeBuilder.build(
    LayerNode.LayerNode.group([Sandbox.Sandbox.node, Location.Location.node, AppProcess.AppProcess.node]),
    [
      Location.Location.node.replace(fixture.tempLocationLayer),
      Config.Config.node.replace(Config.Config.testLayer([configDocument])),
    ],
  )

  failureStage = "scoped-fixture-run"
  const observation = await Effect.Effect.runPromise(
    Effect.Effect.scoped(
      Effect.Effect.provide(
        Effect.Effect.gen(function* () {
          const location = yield* Location.Location.Service
          const sandbox = yield* Sandbox.Sandbox.Service
          const appProcess = yield* AppProcess.AppProcess.Service
          check("sandbox-policy", sandbox.policy.enabled, true, "sandbox network policy must be enabled")

          const probe = `import socket, sys
marker=${JSON.stringify(probeMarker)}
def connect(port):
 sock=socket.create_connection((${JSON.stringify(relayHost)}, ${relayPort}), timeout=5)
 request=('CONNECT ${host}:'+str(port)+' HTTP/1.1\\r\\nHost: ${host}:'+str(port)+'\\r\\n\\r\\n').encode()
 sock.sendall(request)
 response=b''
 while b'\\r\\n\\r\\n' not in response and len(response)<4096:
  part=sock.recv(1)
  if not part: break
  response+=part
 return sock,response
denied,response=connect(${deniedPort})
if response.startswith(b'HTTP/1.1 200 '): sys.exit(41)
denied.close()
allowed,response=connect(${allowedPort})
if response != b'HTTP/1.1 200 Connection Established\\r\\n\\r\\n': sys.exit(42)
allowed.sendall(${JSON.stringify(requestMarker)}.encode())
echo=b''
while len(echo)<len(${JSON.stringify(echoMarker)}.encode()):
 part=allowed.recv(1)
 if not part: break
 echo+=part
if echo != ${JSON.stringify(echoMarker)}.encode(): sys.exit(43)
allowed.sendall(${JSON.stringify(ackMarker)}.encode())
print(marker, flush=True)
while allowed.recv(1024): pass
`
          const python = yield* Effect.Effect.promise(() => realpath("/usr/bin/python3"))
          const command = yield* sandbox.command(
            ChildProcess.ChildProcess.make(python, ["-c", probe], {
              cwd: location.directory,
              env: { PATH: "/usr/bin:/bin" },
              extendEnv: true,
            }),
          )
          const environment = command.options.env
          check("wrapped-command", command.command, "bwrap", "sandbox must wrap the probe with bwrap")
          check("wrapped-environment", command.options.extendEnv, false, "wrapped probe must not inherit the parent environment")
          check("broker-socket-environment", environment.OPENCODE_BROKER_SOCKET, "/run/opencode-network/broker.sock", "wrapped command must name the broker socket")
          const brokerBind = command.args.findIndex((argument, index) =>
            argument === "--ro-bind" && command.args[index + 2] === "/run/opencode-network",
          )
          check("broker-root-bind", brokerBind >= 0, true, "wrapped command must bind the owned broker root")
          const brokerRoot = command.args[brokerBind + 1]
          const brokerSocket = path.join(brokerRoot, "broker.sock")
          failureStage = "broker-socket-live"
          const brokerSocketInfo = yield* Effect.Effect.promise(() => lstat(brokerSocket))
          check("broker-socket-live", brokerSocketInfo.isSocket(), true, "owned broker socket must exist before cancellation")
          const workspace = location.directory
          const controller = new AbortController()
          const processRun = Effect.Effect.runPromise(Effect.Effect.exit(appProcess.run(command, {
            signal: controller.signal,
            timeout: "20 seconds",
          }))).then((exit) => exit._tag === "Failure" ? "failed" as const : "succeeded" as const)

          let abortSent = false
          try {
            failureStage = "denied-connect-and-allowed-tunnel"
            yield* Effect.Effect.promise(() => Promise.race([
              Promise.all([allowedRequest, allowedAck]),
              processRun.then(() => { throw new Error("probe-finished-before-owned-tunnel-ready") }),
            ]))
            check("denied-connect-refused", counts.denied, 0, "denied endpoint must not receive a connection")
            check("allowed-tunnel-connected", counts.allowed, 1, "allowed endpoint must receive exactly one connection")
            outcomes.deniedConnectRefused = true
            outcomes.allowedConnectEstablished = true
            outcomes.tunnelMarkersExchanged = true
            failureStage = "process-snapshot-before-abort"
            const identities = yield* Effect.Effect.promise(() => ownedProbeIdentities())
            check("process-snapshot-before-abort", identities.length > 0 && identities.length <= 16, true, "bounded owned wrapped child identities must be observable before cancellation")
            outcomes.capturedIdentities = identities
            outcomes.capturedProcessCount = identities.length
            controller.abort(new Error("owned fixture cancellation"))
            abortSent = true
            outcomes.cancellationRequested = controller.signal.aborted
            failureStage = "cancel-completion-and-upstream-close"
            const [completion, upstreamClose] = yield* Effect.Effect.promise(() => Promise.all([
              Promise.race([
                processRun,
                new Promise<"timeout">((resolve) => setTimeout(() => resolve("timeout"), 5_000)),
              ]),
              Promise.race([
                allowedClosed.then(() => "closed" as const),
                new Promise<"timeout">((resolve) => setTimeout(() => resolve("timeout"), 5_000)),
              ]),
            ]))
            outcomes.cancellationObserved = completion === "failed" && controller.signal.aborted
            check("public-process-cancellation", completion, "failed", "aborted process effect must fail")
            outcomes.upstreamClosed = upstreamClose === "closed"
            check("owned-upstream-close", upstreamClose, "closed", "owned upstream socket must close after cancellation")
            failureStage = "process-identity-absence"
            yield* Effect.Effect.promise(() => waitFor(async () => {
              const gone = await Promise.all(identities.map((identity) => processIdentityGone(identity)))
              outcomes.absentIdentityCount = gone.filter(Boolean).length
              return gone.every(Boolean)
            }, "owned wrapped child identities must be absent after cancellation"))
            outcomes.processIdentitiesAbsent = outcomes.absentIdentityCount === outcomes.capturedProcessCount
            return {
              workspace,
              brokerRoot,
              brokerSocket,
              deniedConnectRefused: outcomes.deniedConnectRefused,
              allowedConnectEstablished: outcomes.allowedConnectEstablished,
              tunnelMarkersExchanged: outcomes.tunnelMarkersExchanged,
              cancellationObserved: outcomes.cancellationObserved,
              upstreamClosed: outcomes.upstreamClosed,
              processIdentitiesAbsent: outcomes.processIdentitiesAbsent,
              capturedIdentities: outcomes.capturedIdentities,
              capturedProcessCount: outcomes.capturedProcessCount,
              absentIdentityCount: outcomes.absentIdentityCount,
              counts: { ...counts },
            }
          } finally {
            if (!abortSent) controller.abort()
            yield* Effect.Effect.promise(() => processRun)
          }
        }),
        layer,
      ),
    ),
  )

  failureStage = "scope-cleanup"
  await closeListeners()
  outcomes.listenersClosed = listeners.every((server) => !server.listening)
  const workspaceAbsent = !(await exists(observation.workspace))
  const brokerSocketAbsent = !(await exists(observation.brokerSocket))
  const brokerRootAbsent = !(await exists(observation.brokerRoot))
  outcomes.workspaceRemoved = workspaceAbsent
  outcomes.brokerSocketRemoved = brokerSocketAbsent
  outcomes.brokerRootRemoved = brokerRootAbsent
  failureStage = "relay-cleanup"
  const relayClosed = await new Promise<boolean>((resolve) => {
    const socket = net.createConnection({ host: relayHost, port: relayPort })
    socket.once("connect", () => {
      socket.destroy()
      resolve(false)
    })
    socket.once("error", () => resolve(true))
    setTimeout(() => {
      socket.destroy()
      resolve(false)
    }, 1_000)
  })
  outcomes.relayClosed = relayClosed
  failureStage = "final-acceptance"
  const result = {
    requirementIds: ["CA01", "CA02", "CA03", "CA04"],
    deniedConnectRefused: observation.deniedConnectRefused,
    allowedConnectEstablished: observation.allowedConnectEstablished,
    tunnelMarkersExchanged: observation.tunnelMarkersExchanged,
    cancellationObserved: observation.cancellationObserved,
    upstreamClosed: observation.upstreamClosed,
    processIdentitiesAbsent: observation.processIdentitiesAbsent,
    capturedIdentities: observation.capturedIdentities,
    capturedProcessCount: observation.capturedProcessCount,
    absentIdentityCount: observation.absentIdentityCount,
    counts: observation.counts,
    brokerSocketAbsent,
    brokerRootAbsent,
    workspaceAbsent,
    listenersClosed: outcomes.listenersClosed,
    relayClosed,
  }
  check("final-denied-connect", result.deniedConnectRefused, true, "denied CONNECT must be refused")
  check("final-allowed-tunnel", result.allowedConnectEstablished, true, "allowed CONNECT must establish a tunnel")
  check("final-marker-exchange", result.tunnelMarkersExchanged, true, "owned tunnel markers must be exchanged")
  check("final-cancellation-request", outcomes.cancellationRequested, true, "public abort signal must be sent")
  check("final-cancellation", result.cancellationObserved, true, "public abort must cancel the process effect")
  check("final-upstream-close", result.upstreamClosed, true, "owned upstream socket must close after cancellation")
  check("final-process-identities-absent", result.processIdentitiesAbsent, true, "owned wrapped probe identities must be absent")
  check("final-denied-count", result.counts.denied, 0, "denied listener must receive no connections")
  check("final-allowed-count", result.counts.allowed, 1, "allowed listener must receive one connection")
  check("final-broker-socket", result.brokerSocketAbsent, true, "broker socket must be removed after scope cleanup")
  check("final-broker-root", result.brokerRootAbsent, true, "broker root must be removed after scope cleanup")
  check("final-workspace", result.workspaceAbsent, true, "fixture workspace must be removed after scope cleanup")
  check("final-listeners", result.listenersClosed, true, "owned listeners must close after scope cleanup")
  check("final-relay", result.relayClosed, true, "owned relay listener must close after scope cleanup")
  failureStage = "complete"
  return result
}

try {
  process.stdout.write(`${JSON.stringify(await execute())}\n`)
} catch {
  process.stdout.write(`${JSON.stringify({
    ok: false,
    requirementIds: ["CA01", "CA02", "CA03", "CA04"],
    failureStage,
    ...outcomes,
    counts: { ...counts },
  })}\n`)
  process.exitCode = 1
} finally {
  await closeListeners()
}
