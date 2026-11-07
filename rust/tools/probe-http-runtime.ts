import { mkdtemp, rm } from "node:fs/promises"
import { tmpdir } from "node:os"
import { join } from "node:path"

if (Bun.argv.length !== 3 || Bun.argv[2] !== "--run") {
  console.error("usage: probe-http-runtime.ts --run")
  process.exit(2)
}

const directory = await mkdtemp(join(tmpdir(), "opencode-m0d-"))
try {
  const child = Bun.spawn(
    [process.execPath, "--no-env-file", new URL("./probe-http-runtime-worker.ts", import.meta.url).pathname],
    {
      cwd: directory,
      env: {
        PATH: process.env.PATH ?? "",
        HOME: process.env.HOME ?? "",
        OPENCODE_TEST_HOME: directory,
        XDG_CONFIG_HOME: join(directory, "config"),
        XDG_DATA_HOME: join(directory, "data"),
        XDG_CACHE_HOME: join(directory, "cache"),
        XDG_STATE_HOME: join(directory, "state"),
        TMPDIR: directory,
      },
      stdout: "pipe",
      stderr: "inherit",
    },
  )
  const deadline = setTimeout(() => child.kill("SIGKILL"), 120_000)
  try {
    const output = await new Response(child.stdout).text()
    const code = await child.exited
    if (code !== 0 || !output) throw new Error("runtime probe failed or exceeded deadline")
    const report = JSON.parse(output)
    await rm(directory, { recursive: true, force: true })
    report.cleanup.temp_removed = true
    process.stdout.write(JSON.stringify(report) + "\n")
    process.exitCode = report.status === "pass" ? 0 : 1
  } catch {
    console.error("runtime probe failed or exceeded deadline")
    process.exitCode = 1
  } finally {
    clearTimeout(deadline)
  }
} catch {
  console.error("runtime probe startup failed")
  process.exitCode = 1
} finally {
  await rm(directory, { recursive: true, force: true })
}
