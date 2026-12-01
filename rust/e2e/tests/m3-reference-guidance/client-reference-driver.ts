import { pathToFileURL } from "node:url"

try {
  const packageEntry = process.env.OPENCODE_M3_CLIENT_ENTRY
  const baseUrl = process.env.OPENCODE_M3_BASE_URL
  const directory = process.env.OPENCODE_M3_PROJECT_DIRECTORY
  const token = process.env.OPENCODE_M3_BASIC_TOKEN
  if (!packageEntry || !baseUrl || !directory || !token) throw new Error("missing public client input")
  const { OpenCode } = await import(pathToFileURL(packageEntry).href)
  const client = OpenCode.make({
    baseUrl,
    headers: { Authorization: `Basic ${Buffer.from(`opencode:${token}`).toString("base64")}` },
  })
  console.log(JSON.stringify(await client.reference.list({ location: { directory } })))
} catch {
  console.log(JSON.stringify({ error: "public client reference list failed" }))
  process.exitCode = 1
}
