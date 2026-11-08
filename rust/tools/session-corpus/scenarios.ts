export type Item = { id: string; sessionID: string; type: string; payload: { text: string; metadata?: unknown; description?: string }; delivery: string }
export type Observation = { raw_operation_indexes: number[]; normalized: unknown }
export type Outcome = { observation: Observation; pass: boolean }
export interface Runtime {
  target: "baseline" | "rust"
  indexes: number[]
  create(session: string): Promise<void>
  admit(session: string, id: string, text: string, options?: { synthetic?: boolean; metadata?: unknown; description?: string; delivery?: string }): Promise<{ id: string; conflict: boolean }>
  list(session: string): Promise<Item[]>
  cancel(session: string, id: string): Promise<boolean>
  update(session: string, id: string): Promise<boolean>
  invisible(session: string): Promise<boolean>
  reopen(sigkill?: boolean): Promise<void>
  fresh(): Promise<void>
  log(session: string, after?: number): Promise<Log>
}
export type Log = { frames: { event?: string; data: Record<string, unknown> }[]; text: string }
const equal = (a: unknown, b: unknown) => JSON.stringify(a) === JSON.stringify(b)
export async function scenario(id: string, runtime: Runtime, prefix: string, record: (suffix: string, result: Outcome) => void) {
  const session = `ses_${prefix}`
  const A = `msg_${prefix}_a`, B = `msg_${prefix}_b`, C = `msg_${prefix}_c`, D = `msg_${prefix}_d`
  const observe = (suffix: string, normalized: unknown, pass: boolean) => record(suffix, { pass, observation: { raw_operation_indexes: [...runtime.indexes], normalized: normalized ?? null } })
  const ids = (items: Item[]) => items.map((item) => item.id)
  const texts = (items: Item[]) => items.map((item) => item.payload.text)
  await runtime.create(session)
  if (id === "C01-user-first" || id === "C02-user-options" || id === "C03-synthetic-first") {
    const synthetic = id === "C03-synthetic-first"
    if (synthetic && runtime.target === "rust") return
    const options = id !== "C01-user-first"
    const first = await runtime.admit(session, A, "first", options ? { synthetic, metadata: { tag: "first", ...(synthetic ? {} : { nested: { n: 1 } }) }, description: synthetic ? "first description" : undefined, delivery: "queue" } : {})
    const retry = await runtime.admit(session, A, "replacement", options ? { synthetic, metadata: { tag: "second" }, description: synthetic ? "second description" : undefined, delivery: synthetic ? "steer" : undefined } : {})
    const acknowledged = !first.conflict && !retry.conflict
    const items = await runtime.list(session)
    const original = items[0]
    observe("text", texts(items), acknowledged && equal(texts(items), ["first"]))
    if (id !== "C02-user-options") observe("identity", { first: first.id, retry: retry.id, ids: ids(items) }, acknowledged && first.id === A && retry.id === A && equal(ids(items), [A]))
    if (options) {
      if (runtime.target === "baseline") observe("metadata", original?.payload.metadata, acknowledged && equal(original?.payload.metadata, synthetic ? { tag: "first" } : { tag: "first", nested: { n: 1 } }))
      observe("delivery", items.map((item) => item.delivery), acknowledged && items.length === 1 && original.delivery === "queue")
      if (synthetic) observe("description", original?.payload.description, acknowledged && original?.payload.description === "first description")
    }
    return
  }
  if (id === "C04-cross-session" || id === "C05-cross-type") {
    const variants = id === "C04-cross-session" ? ["user", "synthetic"] : ["user-synthetic", "synthetic-user"]
    for (const variant of variants) {
      if (runtime.target === "rust" && variant !== "user") continue
      const source = `${session}_${variant.replaceAll("-", "_")}`, destination = id === "C04-cross-session" ? `${source}_other` : source
      const item = `${A}_${variant.replaceAll("-", "_")}`
      await runtime.create(source)
      if (destination !== source) await runtime.create(destination)
      const admitted = await runtime.admit(source, item, "first", { synthetic: variant.startsWith("synthetic"), delivery: "queue" })
      const before = await runtime.list(source)
      const retry = await runtime.admit(destination, item, "replacement", { synthetic: variant === "synthetic" || variant === "user-synthetic", delivery: "queue" })
      const original = await runtime.list(source), other = destination === source ? original : await runtime.list(destination)
      const expected = [{ id: item, sessionID: source, type: variant.startsWith("synthetic") ? "synthetic" : "user", payload: { text: "first" }, delivery: "queue" }]
      observe(variant, { conflict: retry.conflict, before, original, other }, !admitted.conflict && admitted.id === item && retry.conflict && equal(before, expected) && equal(original, before) && (destination === source || other.length === 0))
    }
    return
  }
  if (id === "C06-cancel-batch") {
    for (const [item, text] of [[A, "a"], [B, "b"], [C, "c"]]) await runtime.admit(session, item, text, { delivery: "queue" })
    const initial = await runtime.list(session)
    const expected = [[A, "a"], [B, "b"], [C, "c"]].map(([item, text]) => ({ id: item, sessionID: session, type: "user", payload: { text }, delivery: "queue" }))
    observe("order", initial, equal(initial, expected))
    const survivors = expected.filter((item) => item.id !== B)
    for (const [suffix, item] of [["middle", B], ["repeat", B], ["missing", D]]) {
      const success = await runtime.cancel(session, item), items = await runtime.list(session)
      observe(suffix, { success, items }, success && equal(items, survivors))
    }
    return
  }
  if (id === "C07-delivery-default" || id === "C08-requeue") {
    await runtime.admit(session, A, "a")
    await runtime.admit(session, B, "b", { delivery: "queue" })
    const updated = id === "C08-requeue" ? await runtime.update(session, A) : true
    const items = await runtime.list(session)
    if (id === "C07-delivery-default") {
      observe("default", items[0]?.delivery, items[0]?.delivery === "steer")
      observe("queue", items[1]?.delivery, items[1]?.delivery === "queue")
      observe("pending", items, equal(ids(items), [A, B]) && equal(texts(items), ["a", "b"]))
      const invisible = await runtime.invisible(session)
      observe("invisible", invisible, invisible)
      return
    }
    observe("delivery", { updated, delivery: items.map((item) => item.delivery) }, updated && equal(items.map((item) => item.delivery), ["queue", "queue"]))
    observe("identity", ids(items), equal(ids(items), [A, B]))
    observe("payload", texts(items), equal(texts(items), ["a", "b"]))
    observe("order", ids(items), equal(ids(items), [A, B]))
    return
  }
  if (id === "C09-reopen") {
    const invisible: boolean[] = []
    for (const [suffix, killed] of [["graceful", false], ["sigkill", true]] as const) {
      if (killed) await runtime.fresh()
      const current = `${session}_${suffix}`, item = `${A}_${suffix}`
      await runtime.create(current)
      const acknowledged = await runtime.admit(current, item, "first", { delivery: "queue" })
      await runtime.reopen(killed && process.platform !== "win32")
      const items = await runtime.list(current)
      if (!killed || process.platform !== "win32") observe(suffix, { acknowledged, items }, !acknowledged.conflict && acknowledged.id === item && equal(items, [{ id: acknowledged.id, sessionID: current, type: "user", payload: { text: "first" }, delivery: "queue" }]))
      invisible.push(await runtime.invisible(current))
    }
    observe("invisible", invisible, invisible.every(Boolean))
    return
  }
  if (id === "C10-log-replay" && runtime.target === "baseline") {
    await runtime.admit(session, A, "first", { delivery: "queue" })
    const original = await runtime.log(session, 0)
    const durable = original.frames.filter((frame) => frame.data.type !== "log.synced")
    const sequence = (frame: Log["frames"][number]) => (frame.data.durable as { seq: number }).seq
    const sequences = durable.map(sequence)
    observe("enqueued", durable, durable.some((frame) => {
      const data = frame.data.data as { sessionID?: string; inboxID?: string; item?: { type?: string; payload?: { text?: string }; delivery?: string } }
      return frame.data.type === "session.inbox.enqueued" && data.sessionID === session && data.inboxID === A && data.item?.type === "user" && data.item.payload?.text === "first" && data.item.delivery === "queue"
    }))
    const reads = [original]
    const audit = () => {
      const ordered = reads.map((log) => log.frames.filter((frame) => frame.data.type !== "log.synced").map(sequence))
      const markers = reads.map((log) => log.frames.filter((frame) => frame.data.type === "log.synced"))
      const inOrder = ordered.every((values) => values.every((seq, index) => Number.isInteger(seq) && seq >= 0 && (index === 0 || seq > values[index - 1])))
      const synchronized = markers.every((marks, index) => marks.length === 1 && marks[0].data.aggregateID === session && Number.isInteger(marks[0].data.seq) && (marks[0].data.seq as number) >= (ordered[index].at(-1) ?? -1))
      observe("ordered", ordered, inOrder)
      observe("synced", markers, synchronized)
      return inOrder && synchronized
    }
    audit()
    const after = sequences[0]
    if (after === undefined) observe("exclusive", { after: null }, false)
    if (after !== undefined) {
      const exclusive = await runtime.log(session, after)
      reads.push(exclusive)
      const valid = audit()
      observe("exclusive", { after, frames: exclusive.frames }, valid && equal(exclusive.frames.filter((frame) => frame.data.type !== "log.synced"), durable.filter((frame) => sequence(frame) > after)))
    }
    await runtime.reopen()
    const reopened = await runtime.log(session, 0)
    reads.push(reopened)
    const valid = audit()
    observe("reopen", reopened.frames, valid && equal(original.frames, reopened.frames))
  }
}
