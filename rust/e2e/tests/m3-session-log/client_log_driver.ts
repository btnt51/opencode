const entry = process.env.OPENCODE_M3_CLIENT_ENTRY
if (!entry) {
  process.stderr.write("missing public client entry\n")
  process.exit(2)
}

try {
  const { pathToFileURL } = await import("node:url")
  const { OpenCode } = await import(pathToFileURL(entry).href)
  const [baseUrl, sessionID, after, follow] = process.argv.slice(2)
  const token = process.env.OPENCODE_RUST_HTTP_TOKEN
  if (!baseUrl || !sessionID || !token) {
    process.stderr.write("missing public client log arguments\n")
    process.exit(2)
  }
  const client = OpenCode.make({
    baseUrl,
    headers: { Authorization: "Basic " + Buffer.from("opencode:" + token).toString("base64") },
  })
  const options = {
    sessionID,
    ...(after ? { after: Number(after) } : {}),
    follow: follow === "true",
  }
  const items = []
  for await (const item of client.experimental.session.log(options, { signal: AbortSignal.timeout(10000) })) {
    items.push(item)
  }
  process.stdout.write(JSON.stringify(items))
} catch {
  process.stderr.write("public client log request failed\n")
  process.exit(1)
}
