import { expect, test } from "bun:test"
import { ConfigNotification } from "@opencode/schema/config/notification"
import { Schema } from "effect"

const decode = Schema.decodeUnknownSync(ConfigNotification.Proxy)
const encode = Schema.encodeSync(ConfigNotification.Proxy)

for (const mode of ["direct", "environment"] as const) {
  test(`preserves the ${mode} notification proxy mode`, () => {
    expect(decode({ mode })).toStrictEqual({ mode })
    expect(encode({ mode })).toStrictEqual({ mode })
  })
}

test.each(["http://localhost:3128", "HTTPS://User:p@[::1]:8443/path?q=1", "http:example.org"])(
  "preserves the notification proxy URL %s verbatim",
  (url) => {
    expect(decode({ mode: "url", url })).toStrictEqual({ mode: "url", url })
    expect(encode({ mode: "url", url })).toStrictEqual({ mode: "url", url })
  },
)

test.each(["", "/relative", "http://", "http://host:65536", "http://[::1"])(
  "rejects malformed notification proxy URL %j",
  (url) => {
    const message = "expected a valid proxy URL"
    expect(() => decode({ mode: "url", url })).toThrow(message)
    expect(() => encode({ mode: "url", url })).toThrow(message)
  },
)

test.each(["ftp://host", "file:///tmp/x", "mailto:a@example.org"])(
  "rejects unsupported notification proxy URL %s",
  (url) => {
    const message = "expected an http:// or https:// proxy URL with a hostname"
    expect(() => decode({ mode: "url", url })).toThrow(message)
    expect(() => encode({ mode: "url", url })).toThrow(message)
  },
)

test("requires a string URL when decoding a notification proxy in URL mode", () => {
  expect(() => decode({ mode: "url" })).toThrow()
  expect(() => decode({ mode: "url", url: 3128 })).toThrow()
})
