import { expect, test } from "bun:test"
import { captureNode } from "./fixture/node-capture"

test("captures Node stdout with an empty stderr and zero exit", async () => {
  expect(await captureNode(["-e", 'console.log("out")'])).toEqual({ stdout: "out\n", stderr: "", exit: 0 })
})

test("captures output before a nonzero Node exit", async () => {
  expect(await captureNode(["-e", 'console.log("out"); console.error("err"); process.exitCode = 7'])).toEqual({
    stdout: "out\n",
    stderr: "err\n",
    exit: 7,
  })
})

test("preserves exact multiline Unicode output", async () => {
  expect(await captureNode(["-e", 'process.stdout.write("one\\nλ 雪\\n🚀")'])).toEqual({
    stdout: "one\nλ 雪\n🚀",
    stderr: "",
    exit: 0,
  })
})

test("simultaneous Node captures keep isolated output", async () => {
  const results = await Promise.all([
    captureNode(["-e", 'console.log("first")']),
    captureNode(["-e", 'console.log("second"); console.error("separate")']),
  ])
  expect(results).toEqual([
    { stdout: "first\n", stderr: "", exit: 0 },
    { stdout: "second\n", stderr: "separate\n", exit: 0 },
  ])
})

test("a timed out Node process rejects instead of returning partial output", async () => {
  await expect(captureNode(["-e", 'console.log("partial"); setInterval(() => {}, 1000)'], 100)).rejects.toThrow(
    "Node process timed out",
  )
})

test("a missing Node executable rejects promptly and cleans up", async () => {
  const started = Date.now()
  await expect(captureNode(["-e", 'console.log("unreachable")'], 1_000, { PATH: "/tmp/m1h-no-node" })).rejects.toThrow()
  expect(Date.now() - started).toBeLessThan(1_000)
})
