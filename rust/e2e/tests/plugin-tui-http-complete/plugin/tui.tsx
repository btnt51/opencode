import { Plugin } from "@opencode/plugin/tui"

type TestCase = {
  sdkPath: string
  input: Record<string, unknown>
  hasInput: boolean
  bodyKind: string
  expectedResult: string
  response: unknown
}

export default Plugin.define({
  id: "fixture.http-complete",
  async setup(context) {
    let status = "HTTP RUNNING"
    try {
      const casesFile = (await Bun.file(new URL("./public-cases.json", import.meta.url)).json()) as {
        cases: TestCase[]
      }
      const observations: Record<string, unknown> = {}

      for (const testCase of casesFile.cases) {
        try {
          let receiver: unknown = context.client
          const parts = testCase.sdkPath.split(".")
          for (const part of parts.slice(0, -1)) {
            if (
              (typeof receiver !== "object" && typeof receiver !== "function") ||
              receiver === null ||
              !(part in receiver)
            ) {
              throw new Error(`missing callable path part ${part}`)
            }
            receiver = (receiver as Record<string, unknown>)[part]
          }

          const name = parts.at(-1)
          if (
            !name ||
            (typeof receiver !== "object" && typeof receiver !== "function") ||
            receiver === null ||
            !(name in receiver)
          ) {
            throw new Error(`missing callable path ${testCase.sdkPath}`)
          }

          const method = (receiver as Record<string, unknown>)[name]
          if (typeof method !== "function") throw new Error(`not callable: ${testCase.sdkPath}`)
          const options = { headers: { "x-positive-case": testCase.sdkPath } }
          const input =
            testCase.bodyKind === "binary"
              ? { ...testCase.input, payload: Uint8Array.from(testCase.input.payload as number[]) }
              : testCase.input
          const args = testCase.hasInput ? [input, options] : [options]
          observations[testCase.sdkPath] = serialize(await method.call(receiver, ...args))
        } catch (error) {
          observations[testCase.sdkPath] = {
            type: "exception",
            message: error instanceof Error ? error.message : String(error),
          }
        }
      }

      const root = Bun.env.OPENCODE_TEST_ROOT
      if (!root) throw new Error("OPENCODE_TEST_ROOT is required")
      await Bun.write(`${root}/http-complete-results.json`, JSON.stringify(observations))
      status = `HTTP DONE ${casesFile.cases.length}`
    } catch (error) {
      status = `HTTP FAIL ${error instanceof Error ? error.message : "unknown"}`
    }

    context.ui.slot({
      append: "home.footer",
      render: () => <text>{status}</text>,
    })
  },
})

function serialize(value: unknown): unknown {
  if (value === undefined) return { type: "undefined" }
  if (value instanceof Uint8Array) return { type: "bytes", value: [...value] }
  if (value instanceof ArrayBuffer) {
    return { type: "wrong-byte-kind", kind: "ArrayBuffer", value: [...new Uint8Array(value)] }
  }
  if (ArrayBuffer.isView(value)) {
    return {
      type: "wrong-byte-kind",
      kind: value instanceof DataView ? "DataView" : "typed-array",
      value: [...new Uint8Array(value.buffer, value.byteOffset, value.byteLength)],
    }
  }
  if (Array.isArray(value)) return value.map(serialize)
  if (value !== null && typeof value === "object") {
    return Object.fromEntries(
      Object.keys(value)
        .sort()
        .map((key) => [key, serialize((value as Record<string, unknown>)[key])]),
    )
  }
  return value
}
