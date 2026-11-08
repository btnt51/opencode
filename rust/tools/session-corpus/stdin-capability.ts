import { writeFile } from "node:fs/promises"
const directory = Bun.argv[2]
const child = Bun.spawn([process.execPath, "--no-env-file", "--eval", 'process.stdin.on("data",(chunk)=>{process.stdout.write(chunk);process.stdin.pause()});process.stdout.write("ready\\n")'], { stdin: "pipe", stdout: "pipe", stderr: "pipe", cwd: directory, env: { HOME: directory, PATH: "/usr/bin:/bin" } })
const observations: unknown[] = [{ stdin_type: typeof child.stdin, write_type: typeof child.stdin.write, flush_type: typeof child.stdin.flush, end_type: typeof child.stdin.end }]
const timer = setTimeout(() => child.kill("SIGKILL"), 5000)
try {
  const reader = child.stdout.getReader()
  observations.push({ ready: new TextDecoder().decode((await reader.read()).value) })
  await Bun.sleep(250)
  observations.push({ write: child.stdin.write("close\n") })
  observations.push({ flush: await child.stdin.flush() })
  observations.push({ reply: new TextDecoder().decode((await reader.read()).value) })
  child.stdin.end()
  observations.push({ exit: await child.exited })
} catch (error) {
  observations.push({ error: error instanceof Error ? { name: error.name, message: error.message, stack: error.stack } : String(error) })
  child.kill("SIGKILL")
  await child.exited
} finally {
  clearTimeout(timer)
  await writeFile(directory + "/stdin-capability.json", JSON.stringify(observations, null, 2) + "\n")
}
