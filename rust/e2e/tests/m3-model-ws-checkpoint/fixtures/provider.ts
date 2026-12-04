import { appendFileSync } from "node:fs"

const log = Bun.env.OPENCODE_WS_LOG
const mode = Bun.env.OPENCODE_WS_MODE ?? "success"
let nextSocket = 0
let attempts = 0

if (!log) throw new Error("OPENCODE_WS_LOG is required")

function record(value: Record<string, unknown>) {
  appendFileSync(log, JSON.stringify({ at: Date.now(), ...value }) + "\n")
}

function latestUserText(input: unknown): string {
  if (!Array.isArray(input)) return ""
  const users = input.filter((entry) => typeof entry === "object" && entry !== null && entry.role === "user")
  return JSON.stringify(users.at(-1) ?? "")
}

function response(ws: WebSocket, id: string, text: string) {
  const item = `msg_${id}`
  const events = [
    { type: "response.created", response: { id, status: "in_progress" } },
    { type: "response.output_item.added", output_index: 0, item: { id: item, type: "message", role: "assistant", status: "in_progress", content: [] } },
    { type: "response.content_part.added", output_index: 0, content_index: 0, item_id: item, part: { type: "output_text", text: "" } },
    { type: "response.output_text.delta", output_index: 0, content_index: 0, item_id: item, delta: text },
    { type: "response.output_text.done", output_index: 0, content_index: 0, item_id: item, text },
    { type: "response.content_part.done", output_index: 0, content_index: 0, item_id: item, part: { type: "output_text", text } },
    { type: "response.output_item.done", output_index: 0, item: { id: item, type: "message", role: "assistant", status: "completed", content: [{ type: "output_text", text }] } },
    { type: "response.completed", response: { id, status: "completed", output: [{ id: item, type: "message", role: "assistant", status: "completed", content: [{ type: "output_text", text }] }] } },
  ]
  for (const event of events) {
    record({ kind: "frame", direction: "server", socket: ws.data.id, frame: event })
    ws.send(JSON.stringify(event))
  }
}

function reject(ws: WebSocket, code: string, status?: number, type?: string) {
  record({ kind: "error", socket: ws.data.id, code })
  const frame = { type: "error", error: { code, message: `fixture ${code}`, ...(status === undefined ? {} : { status }), ...(type === undefined ? {} : { type }) } }
  record({ kind: "frame", direction: "server", socket: ws.data.id, frame })
  ws.send(JSON.stringify(frame))
}

const server = Bun.serve({
  port: 0,
  fetch(request, server) {
    if (new URL(request.url).pathname !== "/v1/responses") return new Response("not found", { status: 404 })
    if (server.upgrade(request, { data: { id: ++nextSocket } })) return
    return new Response("websocket required", { status: 426 })
  },
  websocket: {
    open(ws) {
      record({ kind: "open", socket: ws.data.id })
    },
    message(ws, message) {
      const request = JSON.parse(String(message))
      attempts += 1
      record({ kind: "request", socket: ws.data.id, request })
      const previous = request.previous_response_id
      if (mode === "hold" && attempts === 1) {
        setTimeout(() => {
          if (ws.readyState === WebSocket.OPEN) response(ws, "resp_held", "Held response")
        }, 10000)
        return
      }
      if (mode === "success" && latestUserText(request.input).includes("A first")) {
        setTimeout(() => {
          if (ws.readyState === WebSocket.OPEN) response(ws, "resp_A1", "Seed answer")
        }, 3000)
        return
      }
      if (mode === "stale-once" && previous && attempts === 2) return reject(ws, "previous_response_not_found")
      if (mode === "stale-twice" && attempts >= 2) return reject(ws, "previous_response_not_found")
      if (mode === "rotate-once" && previous && attempts === 2) return reject(ws, "websocket_connection_limit_reached")
      if (mode === "rotate-twice" && attempts >= 2) return reject(ws, "websocket_connection_limit_reached")
      if (mode === "unauthorized") return reject(ws, "invalid_api_key", 401, "authentication_error")
      if (mode === "policy") return reject(ws, "content_policy_violation", 400, "policy_error")
      if (mode === "partial-reject" || mode === "partial-stale" || mode === "partial-rotate") {
        const partial = [
          { type: "response.created", response: { id: "resp_partial", status: "in_progress" } },
          { type: "response.output_item.added", output_index: 0, item: { id: "msg_partial", type: "message", role: "assistant", status: "in_progress", content: [] } },
          { type: "response.content_part.added", output_index: 0, content_index: 0, item_id: "msg_partial", part: { type: "output_text", text: "" } },
          { type: "response.output_text.delta", item_id: "msg_partial", output_index: 0, content_index: 0, delta: "Partial answer" },
        ]
        for (const frame of partial) {
          record({ kind: "frame", direction: "server", socket: ws.data.id, frame })
          ws.send(JSON.stringify(frame))
        }
        if (mode === "partial-stale") return reject(ws, "previous_response_not_found")
        if (mode === "partial-rotate") return reject(ws, "websocket_connection_limit_reached")
        return reject(ws, "content_policy_violation", 400, "policy_error")
      }
      const text = latestUserText(request.input)
      const id = text.includes("A first") ? "resp_A1" : text.includes("A second") ? "resp_A2" : text.includes("B first") ? "resp_B1" : attempts === 1 ? "resp_seed" : "resp_recovered"
      response(ws, id, attempts === 1 ? "Seed answer" : "Fixture answer")
    },
    close(ws, code, reason) {
      record({ kind: "close", socket: ws.data.id, code, reason: String(reason) })
    },
  },
})

console.log(JSON.stringify({ event: "ready", url: `http://127.0.0.1:${server.port}` }))
