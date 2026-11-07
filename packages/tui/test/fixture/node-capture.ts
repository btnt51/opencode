import { mkdtemp, open, readFile, rm } from "node:fs/promises"
import { tmpdir } from "node:os"
import path from "node:path"
import { spawn } from "node:child_process"

export async function captureNode(args: string[], timeout = 10_000, env?: NodeJS.ProcessEnv) {
  const dir = await mkdtemp(path.join(tmpdir(), "opencode-node-capture-"))
  const stdoutPath = path.join(dir, "stdout")
  const stderrPath = path.join(dir, "stderr")
  const stdoutFile = await open(stdoutPath, "w")
  const stderrFile = await open(stderrPath, "w")
  let child: ReturnType<typeof spawn> | undefined
  let closed: Promise<void> | undefined
  let timer: ReturnType<typeof setTimeout> | undefined
  try {
    child = spawn("node", args, {
      stdio: ["ignore", stdoutFile.fd, stderrFile.fd],
      env: env ? { ...process.env, ...env } : process.env,
    })
    closed = new Promise<void>((resolve) => child!.once("close", () => resolve()))
    const exited = await Promise.race([
      new Promise<{ exit: number | null; timedOut: false }>((resolve, reject) => {
        child!.once("error", reject)
        child!.once("close", (exit) => resolve({ exit, timedOut: false }))
      }),
      new Promise<{ exit: null; timedOut: true }>((resolve) => {
        timer = setTimeout(() => {
          child?.kill("SIGKILL")
          resolve({ exit: null, timedOut: true })
        }, timeout)
      }),
    ])
    if (exited.timedOut) {
      await closed
      throw new Error(`Node process timed out after ${timeout}ms`)
    }
    return {
      stdout: await readFile(stdoutPath, "utf8"),
      stderr: await readFile(stderrPath, "utf8"),
      exit: exited.exit,
    }
  } finally {
    if (timer) clearTimeout(timer)
    if (child?.pid && child.exitCode === null && child.signalCode === null) {
      child.kill("SIGKILL")
      await closed
    }
    await Promise.all([stdoutFile.close(), stderrFile.close()])
    await rm(dir, { recursive: true, force: true })
  }
}
