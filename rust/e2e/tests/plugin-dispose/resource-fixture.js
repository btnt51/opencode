import { Plugin, Rpc } from "@opencode/plugin"
import { appendFile, readFile, writeFile } from "node:fs/promises"
import { spawn } from "node:child_process"
import { createInterface } from "node:readline"

const method = { input: {}, output: {} }
const contract = Rpc.define({
  id: "fixture.dispose.resource",
  methods: { version: method },
  events: {},
})

const waitForExit = (child) => new Promise((resolve, reject) => {
  if (child.exitCode !== null || child.signalCode !== null) {
    resolve({ code: child.exitCode, signal: child.signalCode })
    return
  }
  child.once("error", reject)
  child.once("exit", (code, signal) => resolve({ code, signal }))
})

export default Plugin.define({
  id: "fixture.dispose.resource",
  async setup(ctx) {
    const data = JSON.parse(await readFile(new URL("./resource-data.json", import.meta.url), "utf8"))
    const child = spawn(data.bun, [data.childScript, data.label], {
      cwd: data.workspace,
      stdio: ["ignore", "pipe", "ignore"],
    })
    const lines = createInterface({ input: child.stdout })
    let pid
    let readyLine
    try {
      let timer
      readyLine = await new Promise((resolve, reject) => {
        timer = setTimeout(() => reject(new Error("resource child READY timed out")), 10000)
        lines.once("line", resolve)
        child.once("error", reject)
        child.once("exit", () => reject(new Error("resource child exited before READY")))
      }).finally(() => clearTimeout(timer))
      const match = /^READY:([^:]+):(\d+)$/.exec(readyLine)
      if (!match || match[1] !== data.label) throw new Error("resource child READY marker mismatch")
      pid = Number(match[2])
      await ctx.rpc.register(contract, {
        version: async (input) => ({ revision: "A", input }),
      })
      await writeFile(data.readyMarker,
        JSON.stringify({ label: "READY", id: data.label, line: readyLine, pid }) + "\n")
      await appendFile(data.lifecycleLog,
        JSON.stringify({ event: "setup", revision: "A", pid, ready: readyLine }) + "\n")
    } catch (error) {
      const exited = waitForExit(child)
      if (child.exitCode === null && child.signalCode === null) child.kill("SIGTERM")
      await exited
      lines.close()
      throw error
    }
    lines.close()
    return async () => {
      const exited = waitForExit(child)
      if (child.exitCode === null && child.signalCode === null) child.kill("SIGTERM")
      const result = await exited
      await appendFile(data.lifecycleLog,
        JSON.stringify({ event: "cleanup", revision: "A", pid, exitCode: result.code, signal: result.signal }) + "\n")
      await writeFile(data.cleanupMarker,
        JSON.stringify({ label: "CLEANUP", id: data.label, pid, exitCode: result.code, signal: result.signal }) + "\n")
    }
  },
})
