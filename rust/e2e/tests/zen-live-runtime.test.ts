import { describe, expect, test } from "bun:test"
import { settleBefore } from "../zen-live-runtime"

describe("settleBefore", () => {
  test("returns a completed value and hides rejected operation details", async () => {
    expect(await settleBefore(async () => "ready", Date.now() + 1_000)).toEqual({
      status: "completed",
      value: "ready",
    })
    expect(await settleBefore(async () => Promise.reject(new Error("private failure")), Date.now() + 1_000)).toEqual({
      status: "failed",
    })
  })

  test("does not start an already expired operation", async () => {
    let started = false
    expect(
      await settleBefore(
        async () => (started = true),
        100,
        () => 100,
      ),
    ).toEqual({ status: "deadline" })
    expect(started).toBe(false)
  })

  test("returns deadline for pending setup and ignores late completion", async () => {
    let completedLate = false
    const result = await settleBefore(
      () =>
        new Promise<string>((resolve) =>
          setTimeout(() => {
            completedLate = true
            resolve("late")
          }, 25),
        ),
      Date.now() + 5,
    )
    expect(result).toEqual({ status: "deadline" })
    await new Promise((resolve) => setTimeout(resolve, 35))
    expect(completedLate).toBe(true)
    expect(result).toEqual({ status: "deadline" })
  })

  test("treats completion at the deadline as expired", async () => {
    const times = [0, 0, 100]
    const result = await settleBefore(
      async () => "finished",
      100,
      () => times.shift() ?? 100,
    )
    expect(result).toEqual({ status: "deadline" })
  })
})
