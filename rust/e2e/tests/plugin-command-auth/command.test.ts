import { expect } from "bun:test"
import { Credential } from "@opencode/core/credential"
import { Plugin } from "@opencode/core/plugin"
import { PluginHost } from "@opencode/core/plugin/host"
import { PluginPromise } from "@opencode/core/plugin/promise"
import { Effect } from "effect"
import { access, mkdtemp, readFile, rm, writeFile } from "node:fs/promises"
import { tmpdir } from "node:os"
import { join } from "node:path"
import { testEffect } from "../../../packages/core/test/lib/effect"
import { PluginTestLayer } from "../../../packages/core/test/plugin/fixture"

const it = testEffect(PluginTestLayer)
const script = `
const fs = require("node:fs")
const [pidFile, releaseFile, exitFile] = process.argv.slice(-3)
const finish = () => {
  fs.writeFileSync(exitFile, "exited")
  process.exit(0)
}
process.on("SIGTERM", finish)
process.on("SIGINT", finish)
fs.writeFileSync(pidFile, String(process.pid))
process.stderr.write("https://example.com/login\\n")
const timer = setInterval(() => {
  if (!fs.existsSync(releaseFile)) return
  clearInterval(timer)
  process.stdout.write("secret\\n")
  finish()
}, 10)
`

it.live("Effect command integration waits for authentication and cancels children", () =>
  Effect.gen(function* () {
    const services = yield* Plugin.Service
    const plugin = yield* PluginHost.make(services, "fixture.command-auth")
    const credentials = yield* Credential.Service
    const directory = yield* Effect.promise(() => mkdtemp(join(tmpdir(), "opencode-plugin-command-auth-")))

    yield* Effect.ensuring(
      Effect.gen(function* () {
        const configure = (integrationID: string, prefix: string) =>
          plugin.integration.transform((editor) => {
            editor.method.update({
              integrationID,
              method: {
                id: "login",
                type: "command",
                label: "Log in",
                command: [
                  process.execPath,
                  "-e",
                  script,
                  join(directory, `${prefix}.pid`),
                  join(directory, `${prefix}.release`),
                  join(directory, `${prefix}.exit`),
                ],
              },
            })
          })

        yield* configure("company", "success")
        const attempt = yield* plugin.integration.command.connect({
          integrationID: "company",
          methodID: "login",
          label: "Work",
        })
        let pending = yield* plugin.integration.command.status({
          integrationID: "company",
          attemptID: attempt.data.attemptID,
        })
        for (let i = 0; i < 250; i++) {
          if (pending.data.status === "pending" && pending.data.message === "https://example.com/login\n") break
          if (pending.data.status !== "pending") throw new Error("command attempt ended before login became pending")
          yield* Effect.sleep(20)
          pending = yield* plugin.integration.command.status({
            integrationID: "company",
            attemptID: attempt.data.attemptID,
          })
        }
        expect(pending.data.message).toBe("https://example.com/login\n")
        yield* Effect.promise(() => writeFile(join(directory, "success.release"), "release"))

        let completed = yield* plugin.integration.command.status({
          integrationID: "company",
          attemptID: attempt.data.attemptID,
        })
        for (let i = 0; i < 250 && completed.data.status !== "complete"; i++) {
          yield* Effect.sleep(20)
          completed = yield* plugin.integration.command.status({
            integrationID: "company",
            attemptID: attempt.data.attemptID,
          })
        }
        expect(completed.data.status).toBe("complete")
        expect(completed.data.time).toEqual(attempt.data.time)
        const stored = (yield* credentials.list("company")).find((entry) => entry.label === "Work")
        expect(stored).toMatchObject({
          integrationID: "company",
          label: "Work",
          value: { type: "key", key: "secret" },
        })

        yield* configure("company-cancel", "cancel")
        const cancelled = yield* plugin.integration.command.connect({
          integrationID: "company-cancel",
          methodID: "login",
          label: "Cancelled",
        })
        let cancellationPending = yield* plugin.integration.command.status({
          integrationID: "company-cancel",
          attemptID: cancelled.data.attemptID,
        })
        for (let i = 0; i < 250; i++) {
          if (
            cancellationPending.data.status === "pending" &&
            cancellationPending.data.message === "https://example.com/login\n"
          ) {
            break
          }
          if (cancellationPending.data.status !== "pending") {
            throw new Error("cancelled command did not reach pending authentication")
          }
          yield* Effect.sleep(20)
          cancellationPending = yield* plugin.integration.command.status({
            integrationID: "company-cancel",
            attemptID: cancelled.data.attemptID,
          })
        }
        expect(cancellationPending.data.message).toBe("https://example.com/login\n")
        const pid = yield* Effect.promise(() => readPid(join(directory, "cancel.pid")))
        yield* plugin.integration.command.cancel({
          integrationID: "company-cancel",
          attemptID: cancelled.data.attemptID,
        })

        let stopped = false
        for (let i = 0; i < 250 && !stopped; i++) {
          stopped = yield* Effect.promise(() => processStopped(pid, join(directory, "cancel.exit")))
          if (!stopped) yield* Effect.sleep(20)
        }
        expect(stopped).toBe(true)
        expect((yield* credentials.list("company-cancel")).some((entry) => entry.label === "Cancelled")).toBe(false)
      }),
      Effect.promise(async () => {
        await Promise.all(
          ["success", "cancel"].map((prefix) =>
            writeFile(join(directory, `${prefix}.release`), "release").catch(() => undefined),
          ),
        )
        await new Promise((resolve) => setTimeout(resolve, 100))
        await rm(directory, { recursive: true, force: true })
      }),
    )
  }),
)

it.live("Promise command integration waits for authentication and cancels children", () =>
  Effect.gen(function* () {
    const services = yield* Plugin.Service
    const host = yield* PluginHost.make(services, "fixture.command-auth")
    const credentials = yield* Credential.Service
    const effectContext = yield* Effect.context()

    yield* PluginPromise.fromPromise({
      id: "fixture.command-auth",
      async setup(ctx) {
        const directory = await mkdtemp(join(tmpdir(), "opencode-plugin-command-auth-"))
        try {
          const configure = (integrationID: string, prefix: string) =>
            ctx.integration.transform((editor) => {
              editor.method.update({
                integrationID,
                method: {
                  id: "login",
                  type: "command",
                  label: "Log in",
                  command: [
                    process.execPath,
                    "-e",
                    script,
                    join(directory, `${prefix}.pid`),
                    join(directory, `${prefix}.release`),
                    join(directory, `${prefix}.exit`),
                  ],
                },
              })
            })

          await configure("company", "success")
          const attempt = await ctx.integration.command.connect({
            integrationID: "company",
            methodID: "login",
            label: "Work",
          })
          const pending = await waitForPendingPromise(() =>
            ctx.integration.command.status({ integrationID: "company", attemptID: attempt.data.attemptID }),
          )
          expect(pending.data.message).toBe("https://example.com/login\n")
          await writeFile(join(directory, "success.release"), "release")

          let completed = await ctx.integration.command.status({
            integrationID: "company",
            attemptID: attempt.data.attemptID,
          })
          for (let i = 0; i < 250 && completed.data.status !== "complete"; i++) {
            await new Promise((resolve) => setTimeout(resolve, 20))
            completed = await ctx.integration.command.status({
              integrationID: "company",
              attemptID: attempt.data.attemptID,
            })
          }
          expect(completed.data.status).toBe("complete")
          expect(completed.data.time).toEqual(attempt.data.time)
          const stored = (await Effect.runPromiseWith(effectContext)(credentials.list("company"))).find(
            (entry) => entry.label === "Work",
          )
          expect(stored).toMatchObject({
            integrationID: "company",
            label: "Work",
            value: { type: "key", key: "secret" },
          })

          await configure("company-cancel", "cancel")
          const cancelled = await ctx.integration.command.connect({
            integrationID: "company-cancel",
            methodID: "login",
            label: "Cancelled",
          })
          await waitForPendingPromise(() =>
            ctx.integration.command.status({ integrationID: "company-cancel", attemptID: cancelled.data.attemptID }),
          )
          const pid = await readPid(join(directory, "cancel.pid"))
          await ctx.integration.command.cancel({
            integrationID: "company-cancel",
            attemptID: cancelled.data.attemptID,
          })

          let stopped = false
          for (let i = 0; i < 250 && !stopped; i++) {
            stopped = await processStopped(pid, join(directory, "cancel.exit"))
            if (!stopped) await new Promise((resolve) => setTimeout(resolve, 20))
          }
          expect(stopped).toBe(true)
          expect(
            (await Effect.runPromiseWith(effectContext)(credentials.list("company-cancel"))).some(
              (entry) => entry.label === "Cancelled",
            ),
          ).toBe(false)
        } finally {
          await Promise.all(
            ["success", "cancel"].map((prefix) =>
              writeFile(join(directory, `${prefix}.release`), "release").catch(() => undefined),
            ),
          )
          await new Promise((resolve) => setTimeout(resolve, 100))
          await rm(directory, { recursive: true, force: true })
        }
      },
    }).effect(host)
  }),
)

async function waitForPendingPromise<T extends { data: { status: string; message?: string } }>(query: () => Promise<T>) {
  let status = await query()
  for (let i = 0; i < 250; i++) {
    if (status.data.status === "pending" && status.data.message === "https://example.com/login\n") return status
    if (status.data.status !== "pending") throw new Error("command attempt ended before login became pending")
    await new Promise((resolve) => setTimeout(resolve, 20))
    status = await query()
  }
  throw new Error("command attempt did not become pending before timeout")
}

async function readPid(path: string) {
  const deadline = Date.now() + 5000
  while (Date.now() < deadline) {
    try {
      return Number(await readFile(path, "utf8"))
    } catch {
      await new Promise((resolve) => setTimeout(resolve, 20))
    }
  }
  throw new Error("command child did not write its pid before timeout")
}

async function processStopped(pid: number, exitFile: string) {
  try {
    await access(exitFile)
  } catch {
    try {
      process.kill(pid, 0)
      return false
    } catch (error) {
      if (error instanceof Error && "code" in error && error.code === "ESRCH") return true
      throw error
    }
  }
  try {
    process.kill(pid, 0)
    return false
  } catch (error) {
    if (error instanceof Error && "code" in error && error.code === "ESRCH") return true
    throw error
  }
}
