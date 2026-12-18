const label = process.argv[2]
if (typeof label !== "string" || !label) process.exit(2)

process.stdout.write(`READY:${label}:${process.pid}\n`)

let stopped = false
const stop = () => {
  if (stopped) return
  stopped = true
  clearInterval(heartbeat)
  process.exit(0)
}

process.on("SIGTERM", stop)
process.on("SIGINT", stop)
const heartbeat = setInterval(() => {}, 1000)
