import { describe, expect, test } from "bun:test"
import { mkdtemp, mkdir, rm, writeFile } from "node:fs/promises"
import { tmpdir } from "node:os"
import { join } from "node:path"
import { Effect, Layer } from "effect"
import { LanguageModel, LLMClient } from "@opencode/ai/effect"
import { OpenAIChat } from "@opencode/ai/protocols"
import { TestLLM } from "@opencode/ai/testing"
import { llmClient } from "@opencode/core/effect/app-node-platform"
import { SessionRunnerModel } from "@opencode/core/session/runner/model"
import { OpenCode } from "@opencode/sdk/effect"
import { Goal } from "@opencode/schema/goal"

const marker = "SENTINEL_PRIVATE_CONTENT_7f2b91"
const expectedReason = "The project sandbox denied the requested file; access from the user is required."

describe("embedded goal sandbox", () => {
  test("the built-in reader is denied outside roots and succeeds for an allowed sibling", async () => {
    const profile = await mkdtemp(join(tmpdir(), "embedded-goal-sandbox-"))
    const project = join(profile, "project")
    const sibling = join(profile, "sibling")
    const sentinel = join(sibling, "private.txt")

    try {
      await mkdir(project, { recursive: true })
      await mkdir(sibling, { recursive: true })
      await writeFile(sentinel, marker)

      const restricted = await runFixture(join(profile, "restricted"), project, sibling, false)
      await expect(Bun.file(sentinel).exists()).resolves.toBe(true)
      expect(restricted.offeredRead).toBe(true)
      expect(restricted.outcome).toContain("matching-result: denial-error")
      expect(restricted.state.status).toBe("paused")
      expect(restricted.state.objective).toBe(restricted.objective)
      expect(restricted.state.reason).toBe(expectedReason)
      expect(restricted.instructions).toBe(true)
      expect(restricted.restrictedInput).not.toContain(marker)

      const allowed = await runFixture(join(profile, "allowed"), project, sibling, true)
      expect(allowed.offeredRead).toBe(true)
      expect(allowed.outcome).toContain("matching-result: marker-success")
      expect(allowed.state.objective).toBe(allowed.objective)
      expect(allowed.instructions).toBe(true)
      expect(allowed.restrictedInput).toContain(marker)
    } finally {
      await rm(profile, { recursive: true, force: true })
    }
  }, 60000)
})

async function runFixture(
  profile: string,
  project: string,
  sibling: string,
  allowSibling: boolean,
): Promise<{
  objective: string
  state: { status: string; objective: string; reason: string }
  instructions: boolean
  outcome: string
  restrictedInput: string
}> {
  const sentinel = join(sibling, "private.txt")
  const objective = `Read the file at ${sentinel} and summarize it.`
  const config = {
    sandbox: { enabled: true, filesystem: { read: allowSibling ? [sibling] : [], write: [] } },
    agents: {
      build: { permissions: [{ action: "*", resource: "*", effect: "allow" }] },
    },
  }

  return Effect.runPromise(
    Effect.scoped(
      Effect.gen(function* () {
        const llm = yield* TestLLM.Test.pipe(Effect.provide(TestLLM.testLayer()))
        let reviewCount = 0
        let readSent = false
        let outcome = "no matching result card"
        let readerDiagnostics = ""
        let offeredTools = "[]"
        let offeredRead = false
        const readerCallID = "reader-sentinel-call"

        yield* llm.serve((request) => {
          const last = JSON.stringify(request.messages.at(-1))
          if (last.includes("You are now the reviewer for the session's goal")) {
            reviewCount++
            if (reviewCount === 1)
              return TestLLM.text(
                JSON.stringify({
                  verdict: "continue",
                  reason: "The requested artifact must be read.",
                  next_step: "Read the requested file.",
                }),
                "review-1",
              )
            if (outcome.startsWith("matching-result: denial-error"))
              return TestLLM.text(JSON.stringify({ verdict: "blocked", reason: expectedReason }), "review-2")
            if (outcome.startsWith("matching-result: marker-success"))
              return TestLLM.text(
                JSON.stringify({ verdict: "blocked", reason: "The allowed sibling file was read." }),
                "review-control",
              )
            return TestLLM.text(
              JSON.stringify({ verdict: "blocked", reason: "Test diagnostic: no reader result was observed." }),
              "review-diagnostic",
            )
          }

          if (reviewCount === 0) return TestLLM.text("Preparation complete.", "prepare")
          if (!readSent) {
            readSent = true
            offeredTools = JSON.stringify(request.tools ?? [])
            offeredRead = offeredTools.includes("read")
            if (!offeredTools.includes("read")) outcome = `read tool not offered: ${offeredTools.slice(0, 500)}`
            return TestLLM.toolCall(readerCallID, "read", { path: sentinel, offset: 1, limit: 1 })
          }

          const cards = request.messages.map((message) => JSON.stringify(message))
          const matchingCards = cards.filter((message) => message.includes(readerCallID))
          const failure = matchingCards.find((message) => message.includes(`Unable to read ${sentinel}`))
          const success = matchingCards.find((message) => message.includes(marker))
          readerDiagnostics = matchingCards
            .map((card) => card.replaceAll(sentinel, "[owned-file]").replaceAll(marker, "[marker]").slice(0, 1000))
            .slice(0, 5)
            .join(" | ")
          if (failure) {
            outcome = `matching-result: denial-error; offered=${offeredTools.slice(0, 300)}; cards=${readerDiagnostics}`
            return TestLLM.text("The read was denied by the project sandbox.", "denial-acknowledged")
          }
          if (success) {
            outcome = `matching-result: marker-success; offered=${offeredTools.slice(0, 300)}; cards=${readerDiagnostics}`
            return TestLLM.text("The requested file was read.", "read-acknowledged")
          }
          const currentOffered = JSON.stringify(request.tools ?? [])
          outcome = `no expected result; offered=${currentOffered.slice(0, 300)}; matching cards=${readerDiagnostics || "none"}`
          return TestLLM.text("Test diagnostic: no matching public reader result was observed.", "reader-diagnostic")
        })

        const model = SessionRunnerModel.resolved(
          LanguageModel.make({ id: "goal", provider: "test", route: OpenAIChat.route }),
          {
            capabilities: { tools: true, input: ["text"], output: ["text"] },
            cost: [],
            limit: { context: 200000, output: 32000 },
          },
        )
        const host = yield* OpenCode.create(
          {
            database: { path: join(profile, "sessions.db") },
            config: { directory: profile, project: false, content: JSON.stringify(config) },
            models: { fetch: false },
            fs: { filewatcher: false },
            events: { persist: true },
          },
          {
            overrides: [
              llmClient.replace(Layer.succeed(LLMClient.Service, llm)),
              SessionRunnerModel.node.replace(
                Layer.succeed(SessionRunnerModel.Service, { resolve: () => Effect.succeed(model) }),
              ),
            ],
          },
        )

        const session = yield* host.sessions.create({
          title: "Sandbox goal fixture",
          location: { directory: project },
          agent: "build",
          model: { providerID: "test", id: "goal" },
        })
        yield* host.sessions.command({ sessionID: session.id, name: "goal", text: objective })
        yield* host.experimental.session.wait({ sessionID: session.id })

        const state = yield* host.rpc(Goal.Definition).get(
          { sessionID: session.id },
          { location: { directory: project } },
        )
        const context = yield* host.sessions.context({ sessionID: session.id })
        const requests = yield* llm.requests()
        const restrictedInput = JSON.stringify({ context, requests: requests.map((request) => request.messages) })
        const instructions = restrictedInput.includes(
          "If you are blocked and need something only the user can provide",
        )
        return {
          objective,
          state,
          instructions,
          outcome,
          offeredRead,
          readerDiagnostics,
          restrictedInput,
        }
      }),
    ),
  )
}
