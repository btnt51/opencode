export async function settleBefore<T>(
  operation: () => Promise<T>,
  deadlineAt: number,
  now: () => number = Date.now,
): Promise<{ status: "completed"; value: T } | { status: "deadline" } | { status: "failed" }> {
  if (now() >= deadlineAt) return { status: "deadline" }
  let timer: ReturnType<typeof setTimeout> | undefined
  const pending = (async () => {
    try {
      return { status: "completed" as const, value: await operation() }
    } catch {
      return { status: "failed" as const }
    }
  })()
  const deadline = new Promise<{ status: "deadline" }>((resolve) => {
    timer = setTimeout(() => resolve({ status: "deadline" }), Math.max(0, deadlineAt - now()))
  })
  const result = await Promise.race([pending, deadline])
  if (timer) clearTimeout(timer)
  if (result.status === "completed" && now() >= deadlineAt) return { status: "deadline" }
  return result
}
