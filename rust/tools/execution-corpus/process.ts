import { readdir, readFile } from "node:fs/promises"

export function within<T>(promise: Promise<T>, milliseconds: number) {
  let timer: ReturnType<typeof setTimeout>
  return Promise.race([
    promise,
    new Promise<never>((_, reject) => {
      timer = setTimeout(() => reject(new Error("owned operation deadline exceeded")), milliseconds)
    }),
  ]).finally(() => clearTimeout(timer))
}

type Identity = { pid: number; start: string; state: string; group: number }
async function identity(pid: number): Promise<Identity | null> {
  const text = await readFile(`/proc/${pid}/stat`, "utf8").catch((error: NodeJS.ErrnoException) => {
    if (error.code === "ENOENT" || error.code === "ESRCH") return null
    throw error
  })
  if (text === null) return null
  const fields = text.slice(text.lastIndexOf(")") + 2).split(" ")
  return { pid, state: fields[0], group: Number(fields[2]), start: fields[19] }
}
async function members(group: number) {
  const processes = await Promise.all(
    (await readdir("/proc")).filter((name) => /^\d+$/.test(name)).map((name) => identity(Number(name))),
  )
  return processes.filter((value): value is Identity => value !== null && value.group === group)
}

// Every worker starts a new process group. Owners inherit it, so teardown can
// prove that descendants stopped even when their final protocol frame was lost.
export async function stop(
  child: { pid: number; exited: Promise<number>; kill: (signal: "SIGKILL") => void },
  role: string,
  known: { role: string; pid: number; stopped: boolean }[] = [],
  milliseconds = 10000,
) {
  return within(
    (async () => {
      const expires = performance.now() + milliseconds
      const observed = new Map<number, Identity>()
      const initial = await members(child.pid)
      initial.forEach((value) => observed.set(value.pid, value))
      const signal = (signal: "SIGTERM" | "SIGKILL") => {
        try {
          process.kill(-child.pid, signal)
        } catch (error) {
          if ((error as NodeJS.ErrnoException).code !== "ESRCH") throw error
        }
      }
      // Give the owner an opportunity to reap its children before forcing the
      // remaining group down. Kernel zombies are unresolved cleanup, not proof.
      if (initial.length) signal("SIGTERM")
      const grace = Math.min(expires, performance.now() + 1000)
      let remaining = await members(child.pid)
      while (remaining.length && performance.now() < grace) {
        remaining.forEach((value) => observed.set(value.pid, value))
        await Bun.sleep(25)
        remaining = await members(child.pid)
      }
      if (remaining.length) signal("SIGKILL")
      const exit = await within(child.exited, Math.max(1, expires - performance.now()))
      while (true) {
        remaining = await members(child.pid)
        remaining.forEach((value) => observed.set(value.pid, value))
        if (!remaining.length) break
        if (performance.now() >= expires) throw new Error("owned tree stop deadline exceeded")
        await Bun.sleep(25)
      }
      const identities = await Promise.all(
        [...observed.values()].map(async (value) => {
          const current = await identity(value.pid)
          return {
            role: value.pid === child.pid ? role : role + "-descendant",
            pid: value.pid,
            stopped: current === null || current.start !== value.start,
          }
        }),
      )
      for (const value of known) {
        if (identities.some((item) => item.pid === value.pid)) continue
        const current = await identity(value.pid)
        identities.push({ ...value, stopped: current === null })
      }
      if (!identities.some((value) => value.pid === child.pid)) identities.push({ role, pid: child.pid, stopped: true })
      return { exit, identities, stopped: identities.every((value) => value.stopped) }
    })(),
    milliseconds,
  )
}
