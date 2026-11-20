import assert from "node:assert/strict"
import { lstat, realpath } from "node:fs/promises"
import path from "node:path"
import { createServer } from "node:http"

const load = (specifier: string) => import(Bun.resolveSync(specifier, process.cwd()))
const [Effect, Sandbox, Location, Config, AppNodeBuilder, LayerNode, ConfigSchema, ChildProcess, fixture] =
  await Promise.all([
    load("effect"),
    load("@opencode/core/sandbox"),
    load("@opencode/core/location"),
    load("@opencode/core/config"),
    load("@opencode/core/effect/app-node-builder"),
    load("@opencode/util/effect/layer-node"),
    load("@opencode/schema/config"),
    load("effect/unstable/process"),
    import(`${process.cwd()}/test/fixture/location.ts`),
  ])

const host = "10.77.0.1"
const relay = "http://127.0.0.1:18080"
const counts = { allowed: 0, blocked: 0, fakeProxy: 0 }
const servers: ReturnType<typeof createServer>[] = []

function server(counter: keyof typeof counts, response?: string) {
  const value = createServer((_request, reply) => {
    counts[counter]++
    if (response !== undefined) {
      reply.writeHead(200, { "content-type": "text/plain" })
      reply.end(response)
      return
    }
    reply.writeHead(502)
    reply.end()
  })
  servers.push(value)
  return value
}

async function listen(value: ReturnType<typeof createServer>) {
  await new Promise<void>((resolve, reject) => {
    value.once("error", reject)
    value.listen(0, host, () => resolve())
  })
  const address = value.address()
  assert(address && typeof address === "object", "owned fixture listener must have a TCP address")
  return address.port
}

async function closeServers() {
  await Promise.all(servers.map((value) => new Promise<void>((resolve) => {
    if (!value.listening) return resolve()
    value.close(() => resolve())
  })))
}

async function execute() {
const allowedPort = await listen(server("allowed", "PB_ALLOWED\n"))
const blockedPort = await listen(server("blocked"))
const fakeProxyPort = await listen(server("fakeProxy"))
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
  LayerNode.LayerNode.group([Sandbox.Sandbox.node, Location.Location.node]),
  [
    Location.Location.node.replace(fixture.tempLocationLayer),
    Config.Config.node.replace(Config.Config.testLayer([configDocument])),
  ],
)

const observation = await Effect.Effect.runPromise(
  Effect.Effect.scoped(
    Effect.Effect.provide(
      Effect.Effect.gen(function* () {
        const location = yield* Location.Location.Service
        const sandbox = yield* Sandbox.Sandbox.Service
        assert.equal(sandbox.policy.enabled, true, "sandbox network policy must be enabled")

        const probe = `import json, os, socket, urllib.request
expected=${JSON.stringify(relay)}
proxy_ok=all(os.environ.get(k)==expected for k in ('http_proxy','HTTP_PROXY','https_proxy','HTTPS_PROXY'))
no_proxy_ok=all(os.environ.get(k, '')=='' for k in ('NO_PROXY','no_proxy'))
all_proxy_ok=all(k not in os.environ for k in ('ALL_PROXY','all_proxy'))
secret_ok=all('synthetic-secret' not in os.environ.get(k, '') for k in ('http_proxy','HTTP_PROXY','https_proxy','HTTPS_PROXY','ALL_PROXY','all_proxy'))
allowed_ok=False
blocked_ok=False
direct_ok=False
try:
 response=urllib.request.urlopen('http://${host}:${allowedPort}/', timeout=3)
 allowed_ok=response.read()==b'PB_ALLOWED\\n'
except Exception:
 pass
try:
 urllib.request.urlopen('http://${host}:${blockedPort}/', timeout=3)
except Exception:
 blocked_ok=True
try:
 connection=socket.create_connection(('${host}', ${blockedPort}), timeout=2)
 connection.close()
except Exception:
 direct_ok=True
print(json.dumps({'proxyEnv':proxy_ok and no_proxy_ok and all_proxy_ok and secret_ok,'allowed':allowed_ok,'blocked':blocked_ok,'directDenied':direct_ok}, sort_keys=True))
`
        const canonicalPython = yield* Effect.Effect.promise(() => realpath("/usr/bin/python3"))
        const command = yield* sandbox.command(
          ChildProcess.ChildProcess.make(canonicalPython, ["-c", probe], {
            cwd: location.directory,
            env: {
              PATH: "/usr/bin:/bin",
              HTTP_PROXY: `http://synthetic-user:synthetic-secret@${host}:${fakeProxyPort}`,
              HTTPS_PROXY: `http://synthetic-user:synthetic-secret@${host}:${fakeProxyPort}`,
              ALL_PROXY: `http://synthetic-user:synthetic-secret@${host}:${fakeProxyPort}`,
              NO_PROXY: host,
              http_proxy: `http://synthetic-user:synthetic-secret@${host}:${fakeProxyPort}`,
              https_proxy: `http://synthetic-user:synthetic-secret@${host}:${fakeProxyPort}`,
              all_proxy: `http://synthetic-user:synthetic-secret@${host}:${fakeProxyPort}`,
              no_proxy: host,
            },
            extendEnv: true,
          }),
        )

        const environment = command.options.env
        assert.equal(command.command, "bwrap", "sandbox must wrap the child with bwrap")
        assert.equal(command.args.includes("/run/opencode-network/relay.py"), true, "wrapped command must use the network relay")
        assert.equal(command.args.includes("--share-net"), false, "wrapped command must not share the host network")
        assert.equal(environment.http_proxy, relay, "lowercase HTTP proxy must target the relay")
        assert.equal(environment.HTTP_PROXY, relay, "uppercase HTTP proxy must target the relay")
        assert.equal(environment.https_proxy, relay, "lowercase HTTPS proxy must target the relay")
        assert.equal(environment.HTTPS_PROXY, relay, "uppercase HTTPS proxy must target the relay")
        assert.equal(environment.NO_PROXY, "", "uppercase bypass list must be cleared")
        assert.equal(environment.no_proxy, "", "lowercase bypass list must be cleared")
        assert.equal(Object.hasOwn(environment, "ALL_PROXY"), false, "uppercase catch-all proxy must be absent")
        assert.equal(Object.hasOwn(environment, "all_proxy"), false, "lowercase catch-all proxy must be absent")
        assert.equal(JSON.stringify(environment).includes("synthetic-secret"), false, "synthetic credentials must be removed")
        assert.equal(command.options.extendEnv, false, "wrapped command must not inherit the parent environment")

        let child: ReturnType<typeof Bun.spawn> | undefined
        try {
          child = Bun.spawn([command.command, ...command.args], {
            env: command.options.env,
            stdout: "pipe",
            stderr: "ignore",
          })
          const timeout = new Promise<"timeout">((resolve) => setTimeout(() => resolve("timeout"), 15_000))
          const completed = child.exited.then(() => "exit" as const)
          const outcome = yield* Effect.Effect.promise(() => Promise.race([completed, timeout]))
          if (outcome === "timeout") {
            child.kill("SIGKILL")
            yield* Effect.Effect.promise(() => child!.exited)
          }
          assert.equal(outcome, "exit", "wrapped child must complete within the bound")
          const stdout = yield* Effect.Effect.promise(() => new Response(child!.stdout).text())
          assert.equal(child.exitCode, 0, "wrapped child must exit successfully")
          assert.deepEqual(JSON.parse(stdout), {
            allowed: true,
            blocked: true,
            directDenied: true,
            proxyEnv: true,
          }, "child must report the expected proxy-boundary outcomes")
          assert.equal(counts.allowed, 1, "the allowed owned endpoint must receive one request")
          assert.equal(counts.blocked, 0, "the blocked owned endpoint must receive no request")
          assert.equal(counts.fakeProxy, 0, "the injected fake proxy must receive no request")
          return {
            workspace: location.directory,
            commandIsBwrap: true,
            relayUsed: true,
            hostNetworkNotShared: true,
            proxyEnvironmentClean: true,
            childCompleted: true,
            allowed: true,
            blocked: true,
            directDenied: true,
            counts: { ...counts },
          }
        } finally {
          if (child && child.exitCode === null) {
            child.kill("SIGKILL")
            yield* Effect.Effect.promise(() => child!.exited)
          }
        }
      }),
      layer,
    ),
  ),
)

let workspaceAbsent = false
try {
  await lstat(observation.workspace)
} catch (error) {
  if ((error as NodeJS.ErrnoException).code === "ENOENT") workspaceAbsent = true
  else throw error
}
const result = {
  requirementIds: ["PB01", "PB02", "PB03", "PB04"],
  commandIsBwrap: observation.commandIsBwrap,
  relayUsed: observation.relayUsed,
  hostNetworkNotShared: observation.hostNetworkNotShared,
  proxyEnvironmentClean: observation.proxyEnvironmentClean,
  childCompleted: observation.childCompleted,
  allowed: observation.allowed,
  blocked: observation.blocked,
  directDenied: observation.directDenied,
  counts: observation.counts,
  workspaceAbsent,
}

assert.equal(workspaceAbsent, true, "fixture workspace must be removed after scope cleanup")
return result
}

try {
  process.stdout.write(`${JSON.stringify(await execute())}\n`)
} catch {
  process.stdout.write(`${JSON.stringify({ ok: false, error: "proxy-boundary-assertion-failed" })}\n`)
  process.exitCode = 1
} finally {
  await closeServers()
}
