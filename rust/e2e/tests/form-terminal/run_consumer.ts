import { AppNodeBuilder } from "@opencode/core/effect/app-node-builder"
import { Bus } from "@opencode/core/bus"
import { Form } from "@opencode/core/form"
import { LayerNode } from "@opencode/util/effect/layer-node"
import { Cause, Deferred, Effect, Exit, Fiber } from "effect"
import { readFile, writeFile } from "node:fs/promises"

const [bindingPath, resultPath] = Bun.argv.slice(2)
if (!bindingPath || !resultPath) throw new Error("expected approved binding and result paths")

const binding = JSON.parse(await readFile(bindingPath, "utf8"))
const sessionID = "ses_consumer_fixture"
const layer = AppNodeBuilder.build(LayerNode.group([Bus.node, Form.node]))
const outcomes: Record<string, unknown> = {}
let currentCase = "setup"
let currentAssertion = ""

try {
const result = await Effect.runPromise(
  Effect.gen(function* () {
    const forms = yield* Form.Service
    const bus = yield* Bus.Service

    const runCase = (
      name: string,
      id: string,
      action: (created: Deferred.Deferred<unknown>, fiber: Fiber.Fiber<unknown, unknown>, events: unknown[]) => Effect.Effect<unknown>,
    ) =>
      Effect.gen(function* () {
        currentCase = name
        currentAssertion = ""
        const created = yield* Deferred.make<unknown>()
        const events: unknown[] = []
        const unsubscribe = yield* bus.listen((ev) => {
          if (ev.type === "form.created" && ev.data.form.id === id)
            return Deferred.succeed(created, ev.data.form).pipe(Effect.asVoid)
          if ((ev.type === "form.replied" || ev.type === "form.cancelled") && ev.data.id === id)
            return Effect.sync(() => events.push({ type: ev.type, data: ev.data })).pipe(Effect.asVoid)
          return Effect.void
        })
        yield* Effect.addFinalizer(() => unsubscribe)
        const fiber = yield* Effect.forkScoped(
          forms.ask({
            id: Form.ID.make(id),
            sessionID,
            title: `Consumer ${name}`,
            fields: binding.fields,
          }),
        )
        yield* Deferred.await(created)
        return yield* action(created, fiber, events).pipe(
          Effect.ensuring(Fiber.interrupt(fiber).pipe(Effect.asVoid)),
        )
      }).pipe(Effect.scoped)

    const answer = binding.answer
    const answerID = Form.ID.make(binding.formIDs.answer)
    outcomes.answer = yield* runCase("answer", binding.formIDs.answer, (_created, fiber, events) =>
      Effect.gen(function* () {
        yield* forms.reply({ id: answerID, answer })
        const joined = yield* Fiber.join(fiber)
        const state = yield* forms.state(answerID)
        const listed = yield* forms.list({ sessionID })
        assert(state.status === "answered", "valid reply did not produce answered state")
        assert(equal(state.answer, answer), "answered state did not retain exact answer")
        assert(equal(joined, { status: "answered", answer }), "ask requester did not join with complete answered result")
        assert(!listed.some((item) => item.id === binding.formIDs.answer), "answered form remained pending")
        assert(events.length === 1 && eventMatches(events[0], "form.replied", binding.formIDs.answer, sessionID, answer), "valid reply event mismatch")
        return { state: "answered", pending: false, event: events[0], requester: joined }
      }),
    )

    const rejectID = Form.ID.make(binding.formIDs.reject)
    outcomes.reject = yield* runCase("reject", binding.formIDs.reject, (_created, fiber, events) =>
      Effect.gen(function* () {
        const invalid = binding.invalid[0]
        const rejection = yield* Effect.flip(forms.reply({ id: rejectID, answer: invalid.answer }))
        const rejectedState = yield* forms.state(rejectID)
        const rejectedList = yield* forms.list({ sessionID })
        assert(rejection._tag === "Form.InvalidAnswerError", "invalid reply had wrong error tag")
        assert(rejection.id === binding.formIDs.reject && rejection.message === invalid.message, "invalid reply error fields mismatch")
        assert(rejectedState.status === "pending", "invalid reply changed form state")
        assert(rejectedList.some((item) => item.id === binding.formIDs.reject), "invalid reply removed pending form")
        assert(events.length === 0, "invalid reply emitted a terminal event")
        yield* forms.reply({ id: rejectID, answer })
        const joined = yield* Fiber.join(fiber)
        const finalState = yield* forms.state(rejectID)
        assert(finalState.status === "answered" && equal(joined, { status: "answered", answer }), "valid sentinel did not settle requester with complete answered result")
        assert(events.length === 1 && eventMatches(events[0], "form.replied", binding.formIDs.reject, sessionID, answer), "sentinel reply event mismatch")
        return { rejection: { tag: rejection._tag, id: rejection.id, message: rejection.message, caseLabel: invalid.id }, remainsPending: true, sentinel: "answered", joined, event: events[0] }
      }),
    )

    const cancelID = Form.ID.make(binding.formIDs.cancel)
    outcomes.cancel = yield* runCase("cancel", binding.formIDs.cancel, (_created, fiber, events) =>
      Effect.gen(function* () {
        yield* forms.cancel(cancelID)
        const joined = yield* Fiber.join(fiber)
        const state = yield* forms.state(cancelID)
        const listed = yield* forms.list({ sessionID })
        assert(joined.status === "cancelled" && state.status === "cancelled", "explicit cancellation did not settle requester")
        assert(!listed.some((item) => item.id === binding.formIDs.cancel), "cancelled form remained pending")
        assert(events.length === 1 && eventMatches(events[0], "form.cancelled", binding.formIDs.cancel, sessionID), "cancel event mismatch")
        return { state: "cancelled", pending: false, event: events[0], requester: "joined-cancelled" }
      }),
    )

    const interruptID = Form.ID.make(binding.formIDs.interrupt)
    outcomes.interrupt = yield* runCase("interrupt", binding.formIDs.interrupt, (_created, fiber, events) =>
      Effect.gen(function* () {
        yield* Fiber.interrupt(fiber)
        const awaited = yield* Fiber.await(fiber)
        const state = yield* forms.state(interruptID)
        const listed = yield* forms.list({ sessionID })
        assert(Exit.isFailure(awaited), "interrupted requester did not fail")
        assert(Cause.hasInterruptsOnly(awaited.cause), "requester exit was not interruption-only")
        assert(state.status === "cancelled", "requester interruption did not cancel form")
        assert(!listed.some((item) => item.id === binding.formIDs.interrupt), "interrupted form remained pending")
        assert(events.length === 1 && eventMatches(events[0], "form.cancelled", binding.formIDs.interrupt, sessionID), "interruption cancel event mismatch")
        return { state: "cancelled", pending: false, event: events[0], requester: "interrupt-only-failure" }
      }),
    )
    return outcomes
  }).pipe(Effect.scoped, Effect.provide(layer)),
)

await writeFile(resultPath, JSON.stringify({ version: 1, outcomes: result }, null, 2))
} catch {
  await writeFile(resultPath, JSON.stringify({
    version: 1,
    outcomes,
    failure: { case: currentCase, assertion: currentAssertion || "public operation failed" },
  }, null, 2))
  process.exitCode = 1
}

function assert(condition: unknown, message: string): asserts condition {
  if (!condition) {
    currentAssertion = message
    throw new Error(message)
  }
}

function eventMatches(
  value: unknown,
  type: string,
  id: string,
  expectedSessionID: string,
  answer?: unknown,
) {
  if (!value || typeof value !== "object") return false
  const event = value as { type?: string; data?: { id?: string; sessionID?: string; answer?: unknown } }
  return event.type === type && event.data?.id === id && event.data.sessionID === expectedSessionID && (answer === undefined || equal(event.data.answer, answer))
}

function equal(left: unknown, right: unknown): boolean {
  return canonical(left) === canonical(right)
}

function canonical(value: unknown): string {
  if (Array.isArray(value)) return `[${value.map(canonical).join(",")}]`
  if (value && typeof value === "object") {
    return `{${Object.entries(value).sort(([a], [b]) => a.localeCompare(b)).map(([key, item]) => `${JSON.stringify(key)}:${canonical(item)}`).join(",")}}`
  }
  return JSON.stringify(value)
}
