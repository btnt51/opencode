import { expect, it } from "bun:test"
import { ClientError, OpenCode } from "@opencode/client"

for (const status of [200, 401]) {
  it(`server.info malformed JSON at ${status}`, async () => {
    let calls = 0
    const client = OpenCode.make({
      baseUrl: "http://127.0.0.1:1/owned-prefix/",
      fetch: async () => {
        calls++
        return new Response("{", { status, headers: { "content-type": "application/json" } })
      },
    })

    let failure: unknown
    try {
      await client.server.info()
    } catch (error) {
      failure = error
    }

    expect(failure).toBeInstanceOf(ClientError)
    if (failure instanceof ClientError) expect(failure.reason).toBe("MalformedResponse")
    expect(calls).toBe(1)
  })
}
