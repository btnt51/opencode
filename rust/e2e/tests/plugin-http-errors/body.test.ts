import { expect, it } from "bun:test"
import { ClientError, OpenCode } from "@opencode/client"

it("empty JSON response is malformed", () => verifyFailure({
  status: 200,
  contentType: "application/json",
  reason: "MalformedResponse",
}))

it("body read failure is a transport error", () => verifyFailure({
  status: 200,
  contentType: "application/json",
  body: new ReadableStream({
    start(controller) {
      controller.error(new Error("fixture read failure"))
    },
  }),
  reason: "Transport",
}))

it("unexpected status cancels the response body once", () => verifyFailure({
  status: 599,
  contentType: "application/json",
  reason: "UnexpectedStatus",
  expectCancellation: true,
}))

it("unsupported content type cancels the response body once", () => verifyFailure({
  status: 200,
  contentType: "text/html",
  reason: "UnsupportedContentType",
  expectCancellation: true,
}))

async function verifyFailure(input: {
  status: number
  contentType: string
  body?: ReadableStream<Uint8Array>
  reason: string
  expectCancellation?: boolean
}) {
  let calls = 0
  let cancellations = 0
  const body = input.body ?? (input.expectCancellation
    ? new ReadableStream<Uint8Array>({
      cancel() {
        cancellations++
      },
    })
    : null)
  const client = OpenCode.make({
    baseUrl: "http://127.0.0.1:1/owned-prefix/",
    fetch: async () => {
      calls++
      return new Response(body, {
        status: input.status,
        headers: { "content-type": input.contentType },
      })
    },
  })

  let failure: unknown
  try {
    await client.server.info()
  } catch (error) {
    failure = error
  }

  expect(failure).toBeInstanceOf(ClientError)
  if (failure instanceof ClientError) expect(failure.reason).toBe(input.reason)
  expect(calls).toBe(1)
  if (input.expectCancellation) expect(cancellations).toBe(1)
}
