import { Schema, mountHostApis, until } from "@fixture/host"
import type { Context } from "@opencode/plugin/gui"

type Result = {
  status: "passed" | "failed"
  boot: string
  observations: { key: string; expected: unknown; actual: unknown }[]
  errors: string[]
}
declare global {
  interface Window {
    __tgStorage?: Result
  }
}

const boot = new URLSearchParams(location.search).get("boot") ?? ""
const result: Result = { status: "failed", boot, observations: [], errors: [] }
const observe = (key: string, expected: unknown, actual: unknown) => {
  result.observations.push({ key, expected, actual })
  if (JSON.stringify(expected) !== JSON.stringify(actual)) result.errors.push(`${key} did not match`)
}

let context: Context | undefined
const platform = {
  platform: "desktop",
  os: "linux",
  windowID: "tg-storage",
  openExternal: () => {},
  openLocalFile: async () => {},
  openPath: async () => {},
  revealPath: async () => true,
  checkAppExists: async () => true,
  webviewZoom: () => 1,
  openDirectoryPickerDialog: async () => null,
  openFilePathPickerDialog: async () => [],
  restart: async () => {},
  notify: async () => {},
  storage: () => ({
    getItem: async (key: string) => localStorage.getItem(key),
    setItem: async (key: string, value: string) => localStorage.setItem(key, value),
    removeItem: async (key: string) => localStorage.removeItem(key),
  }),
}

const fixture = mountHostApis({
  definitions: [{ id: "tg-storage", windowEntry: async () => ({ default: (value: Context) => (context = value) }) }],
  platform,
})

try {
  if (boot !== "A" && boot !== "B" && boot !== "C") throw new Error("boot must be A, B, or C")
  await until(() => context != null)
  await fixture.attach()
  const store = context!.storage.store("tg-value", {
    schema: Schema.Struct({ count: Schema.Int }),
    initial: { count: 0 },
  })
  await until(() => store.ready())
  observe(`${boot}.initial`, boot === "B" ? 4 : 0, store.value.count)

  if (boot === "A") await store.set({ count: 4 })
  if (boot === "B") await context!.storage.remove("tg-value")

  if (boot === "A") observe("A.written", 4, store.value.count)
  result.status = result.errors.length === 0 ? "passed" : "failed"
} catch {
  result.errors.push("GUI storage setup or operation failed")
  result.status = "failed"
} finally {
  await fixture.unmount()
  window.__tgStorage = result
  const target = document.querySelector("#result")
  if (target) target.textContent = JSON.stringify(result)
}
