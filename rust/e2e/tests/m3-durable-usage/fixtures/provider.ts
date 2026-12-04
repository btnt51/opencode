import { appendFileSync } from "node:fs"

const log = Bun.env.OPENCODE_USAGE_WS_LOG
if (!log) throw new Error("OPENCODE_USAGE_WS_LOG is required")
let socketID = 0
let requestCount = 0

function record(value: Record<string, unknown>) {
  appendFileSync(log, JSON.stringify({ at: Date.now(), ...value }) + "\n")
}

function send(ws: WebSocket, id: string, text: string, usage: Record<string, unknown>) {
  const item = `msg_${id}`
  const frames = [
    { type: "response.created", response: { id, status: "in_progress" } },
    { type: "response.output_item.added", output_index: 0,
      item: { id: item, type: "message", role: "assistant", status: "in_progress", content: [] } },
    { type: "response.content_part.added", output_index: 0, content_index: 0, item_id: item,
      part: { type: "output_text", text: "" } },
    { type: "response.output_text.delta", output_index: 0, content_index: 0, item_id: item, delta: text },
    { type: "response.output_text.done", output_index: 0, content_index: 0, item_id: item, text },
    { type: "response.content_part.done", output_index: 0, content_index: 0, item_id: item,
      part: { type: "output_text", text } },
    { type: "response.output_item.done", output_index: 0,
      item: { id: item, type: "message", role: "assistant", status: "completed",
        content: [{ type: "output_text", text }] } },
    { type: "response.completed", response: { id, status: "completed",
      output: [{ id: item, type: "message", role: "assistant", status: "completed",
        content: [{ type: "output_text", text }] }], usage } },
  ]
  for (const frame of frames) {
    record({ kind: "frame", direction: "server", socket: ws.data.id, frame })
    ws.send(JSON.stringify(frame))
  }
}

const server = Bun.serve({
  port: 0,
  fetch(request, server) {
    if (new URL(request.url).pathname !== "/v1/responses") return new Response("not found", { status: 404 })
    if (server.upgrade(request, { data: { id: ++socketID } })) return
    return new Response("websocket required", { status: 426 })
  },
  websocket: {
    open(ws) { record({ kind: "open", socket: ws.data.id }) },
    message(ws, message) {
      requestCount += 1
      const request = JSON.parse(String(message))
      record({ kind: "request", socket: ws.data.id, request })
      if (requestCount === 1) {
        send(ws, "resp_first", "First answer", {
          input_tokens: 15, output_tokens: 6, total_tokens: 21,
          input_tokens_details: { cached_tokens: 3 }, output_tokens_details: { reasoning_tokens: 2 },
        })
        return
      }
      if (requestCount === 2) {
        const partial = [
          { type: "response.created", response: { id: "resp_interrupted", status: "in_progress" } },
          { type: "response.output_item.added", output_index: 0,
            item: { id: "msg_interrupted", type: "message", role: "assistant", status: "in_progress", content: [] } },
          { type: "response.content_part.added", output_index: 0, content_index: 0, item_id: "msg_interrupted",
            part: { type: "output_text", text: "" } },
          { type: "response.output_text.delta", output_index: 0, content_index: 0,
            item_id: "msg_interrupted", delta: "uncommitted" },
        ]
        for (const frame of partial) {
          record({ kind: "frame", direction: "server", socket: ws.data.id, frame })
          ws.send(JSON.stringify(frame))
        }
        record({ kind: "held", socket: ws.data.id })
        return
      }
      send(ws, "resp_recovered", "Recovered answer", {
        input_tokens: 20, output_tokens: 8, total_tokens: 28,
        input_tokens_details: { cached_tokens: 4 }, output_tokens_details: { reasoning_tokens: 3 },
      })
    },
    close(ws, code, reason) { record({ kind: "close", socket: ws.data.id, code, reason: String(reason) }) },
  },
})

console.log(JSON.stringify({ event: "ready", url: `http://127.0.0.1:${server.port}` }))
