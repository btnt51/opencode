export function launch(command: string[], cwd: string, env: Record<string, string>, diagnostic?: (event: string) => void) {
  const child = Bun.spawn(command, { cwd, env, stdin: "pipe", stdout: "pipe", stderr: "pipe" })
  const reader = child.stdout.getReader()
  const decoder = new TextDecoder()
  let buffered = ""
  let ended = false
  let stderr = ""
  const errors = new Response(child.stderr).text().then((text) => { stderr = text })
  const closed = child.exited.then(async (code) => {
    ended = true
    diagnostic?.("child.exit")
    await errors
    diagnostic?.("child.close")
    return code
  })
  const next = async () => {
    while (!buffered.includes("\n")) {
      const chunk = await reader.read()
      if (chunk.done) throw new Error("worker closed")
      buffered += decoder.decode(chunk.value, { stream: true })
    }
    const index = buffered.indexOf("\n")
    const line = buffered.slice(0, index)
    buffered = buffered.slice(index + 1)
    return JSON.parse(line) as unknown
  }
  const kill = () => { if (!ended) child.kill("SIGKILL") }
  const deadline = async <T>(operation: Promise<T>) => {
    const timer = setTimeout(kill, 75000)
    try { return await operation } finally { clearTimeout(timer) }
  }
  return {
    child, closed, kill,
    stderr: () => stderr,
    next: () => deadline(next()),
    async send(request: object) {
      diagnostic?.("write.submitted")
      child.stdin.write(JSON.stringify(request) + "\n")
      await child.stdin.flush()
      diagnostic?.("write.completed")
      return deadline(next())
    },
    async dispose() {
      kill()
      child.stdin.end()
      await reader.cancel()
      await closed
    },
  }
}
