import { pathToFileURL } from "node:url"
import { isDeepStrictEqual } from "node:util"

const statuses: { method: string; path: string; status: number }[] = []
const fetchThrough = async (input: RequestInfo | URL, init?: RequestInit) => {
  const response = await fetch(input, init)
  const url = new URL(input instanceof Request ? input.url : input.toString())
  statuses.push({ method: init?.method ?? (input instanceof Request ? input.method : "GET"), path: url.pathname, status: response.status })
  return response
}

try {
  const packageEntry = process.env.OPENCODE_M3_CLIENT_ENTRY
  if (!packageEntry) throw new Error("missing client entry")
  const { OpenCode } = await import(pathToFileURL(packageEntry).href)
  const token = process.env.OPENCODE_M3_BASIC_TOKEN
  const sessionID = process.env.OPENCODE_M3_SESSION_ID
  const baseUrl = process.env.OPENCODE_M3_BASE_URL
  if (!token || !sessionID || !baseUrl) throw new Error("missing client operation input")
  const client = OpenCode.make({
    baseUrl,
    headers: { Authorization: `Basic ${Buffer.from(`opencode:${token}`).toString("base64")}` },
    fetch: fetchThrough,
  })

  await client.session.prompt({
    sessionID,
    id: "cancel-a", text: "cancel-old", metadata: { source: "old" }, delivery: "queue", resume: false,
  })
  const firstB = await client.session.prompt({
    sessionID,
    id: "keep-b", text: "sentinel-b", metadata: { source: "sentinel" }, delivery: "queue", resume: false,
  })
  const cancelResult = await client.session.inbox.cancel({ sessionID, inboxID: "cancel-a" })
  const pending = await client.session.inbox.list({ sessionID })
  const repeatedCancelResult = await client.session.inbox.cancel({ sessionID, inboxID: "cancel-a" })
  const pendingAfterRepeat = await client.session.inbox.list({ sessionID })
  await client.session.prompt({
    sessionID,
    id: "cancel-a", text: "cancel-new", metadata: { source: "new" }, delivery: "queue", resume: false,
  })
  const readmitted = await client.session.inbox.list({ sessionID })
  const readmissionCancelResult = await client.session.inbox.cancel({ sessionID, inboxID: "cancel-a" })
  const finalInbox = await client.session.inbox.list({ sessionID })

  const userItem = (item: { id: string; payload: { text: string; metadata?: unknown } }) => ({
    id: item.id,
    text: item.payload.text,
    metadata: item.payload.metadata,
  })
  const pendingItems = pending.map(userItem)
  const readmittedItems = readmitted.map(userItem)
  const finalItems = finalInbox.map(userItem)
  const cancelStatuses = statuses
    .filter((entry) => entry.path.endsWith("/prompt") || /\/inbox\/[^/]+$/.test(entry.path))
    .map((entry) => entry.status)
  const cancelRequests = statuses.filter((entry) => entry.path.endsWith("/inbox/cancel-a"))
  console.log(JSON.stringify({
    cancelResultsUndefined: [cancelResult === undefined, repeatedCancelResult === undefined, readmissionCancelResult === undefined],
    httpStatuses: cancelStatuses,
    pendingAfterCancel: pendingItems,
    bUnchangedAfterCancel: pending.some((item) => item.id === "keep-b" && isDeepStrictEqual(item, firstB)),
    bUnchangedAfterRepeat: pendingAfterRepeat.some((item) => item.id === "keep-b" && isDeepStrictEqual(item, firstB)),
    cancelRequests,
    readmissionText: readmittedItems.find((item) => item.id === "cancel-a")?.text,
    readmissionMetadata: readmittedItems.find((item) => item.id === "cancel-a")?.metadata,
    finalItemIDs: finalItems.map((item) => item.id),
  }))
} catch {
  console.log(JSON.stringify({ error: "public Promise client flow failed" }))
  process.exitCode = 1
}
