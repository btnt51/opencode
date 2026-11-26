import { Schema } from "@fixture/host"
import { mountHostApis, until } from "@fixture/host"
import { Registry } from "@opencode/plugin/gui"
import type { Context } from "@opencode/plugin/gui"
import { render } from "solid-js/web"

type Observation = {
  key: string
  expected: string
  actual: string
  passed: boolean
  error?: string
}

declare global {
  interface Window {
    __pluginGuiRemainingResult?: {
      status: "passed" | "failed"
      observations: Observation[]
      errors: string[]
      mounted: boolean
      mountCount: number
      cleaned: boolean
      cleanupCount: number
      storageKey?: string
      storageEvents: { operation: string; key: string; containsN7?: boolean; nullValue?: boolean }[]
    }
  }
}

const observations: Observation[] = []
const errors: string[] = []
const storageEvents: { operation: string; key: string; containsN7?: boolean; nullValue?: boolean }[] = []
let persistedPrefsKey: string | undefined
let mounted = false
let mountCount = 0
let cleaned = false
let cleanupCount = 0

const plain = (value: unknown) => {
  if (value === undefined) return "undefined"
  try {
    const result = JSON.stringify(value)
    return result === undefined ? "undefined" : result
  } catch {
    return String(value)
  }
}

const hasN7 = (value: unknown): boolean => {
  if (!value || typeof value !== "object") return false
  if (Array.isArray(value)) return value.some(hasN7)
  return (value as Record<string, unknown>).n === 7 || Object.values(value).some(hasN7)
}

const check = async (key: string, expected: unknown, run: () => unknown | Promise<unknown>) => {
  try {
    const actual = await run()
    const expectedText = plain(expected)
    const actualText = plain(actual)
    observations.push({ key, expected: expectedText, actual: actualText, passed: expectedText === actualText })
    if (expectedText !== actualText) errors.push(`${key}: expected ${expectedText}; got ${actualText}`)
  } catch (error) {
    const expectedText = plain(expected)
    const message = error instanceof Error ? error.message : String(error)
    observations.push({ key, expected: expectedText, actual: "THREW", passed: false, error: message })
    errors.push(`${key}: operation threw; expected ${expectedText}; ${message}`)
  }
}

const storage = new Map<string, string>()
const storageCalls: string[] = []
const directoryResults: (string | null)[] = ["/tmp/picked", null]
const platform = {
  platform: "desktop",
  os: "linux",
  windowID: "remaining",
  openExternal: (url: string) => storageCalls.push(`external:${url}`),
  openLocalFile: async (url: string) => storageCalls.push(`local:${url}`),
  openPath: async (file: string, app?: string) => storageCalls.push(`path:${file}:${app ?? ""}`),
  revealPath: async (file: string) => {
    storageCalls.push(`reveal:${file}`)
    return true
  },
  checkAppExists: async (app: string) => {
    storageCalls.push(`app:${app}`)
    return true
  },
  webviewZoom: () => 1.25,
  openDirectoryPickerDialog: async (options: { title?: string; multiple?: boolean }) => {
    storageCalls.push(`directory:${options.title}:${options.multiple}`)
    return directoryResults.shift() ?? null
  },
  openFilePathPickerDialog: async (options: { extensions?: string[] }) => {
    storageCalls.push(`file:${options.extensions?.join(",") ?? ""}`)
    return ["/tmp/a.txt"]
  },
  restart: async () => {},
  notify: async () => {},
  storage: () => ({
    getItem: async (key: string) => {
      if (key === persistedPrefsKey) storageEvents.push({ operation: "get", key })
      return storage.get(key) ?? null
    },
    setItem: async (key: string, value: string) => {
      storageCalls.push(`set:${key}:${value}`)
      let containsN7 = false
      let isNull = false
      try {
        const parsed = JSON.parse(value)
        containsN7 = hasN7(parsed)
        isNull = parsed === null
      } catch {}
      if (containsN7) persistedPrefsKey = key
      if (key === persistedPrefsKey) storageEvents.push({ operation: "set", key, containsN7, nullValue: isNull })
      storage.set(key, value)
    },
    removeItem: async (key: string) => {
      storageCalls.push(`remove:${key}`)
      if (key === persistedPrefsKey) storageEvents.push({ operation: "remove", key })
      storage.delete(key)
    },
  }),
}

const definition = (setContext: (context: Context) => void) => ({
  id: "plugin-gui-remaining",
  i18n: {
    en: {
      greeting: "Hello {{name}}",
      "items.one": "{{count}} item",
      "items.other": "{{count}} items",
    },
  },
  windowEntry: async () => ({
    default: (context: Context) => {
      setContext(context)
      return () => {
        cleanupCount++
      }
    },
  }),
})

let ctx!: Context
let fixture: ReturnType<typeof mountHostApis> | undefined
let detachedEmbed: (() => void) | undefined
let embedContainer: HTMLElement | undefined
let secondFixture: ReturnType<typeof mountHostApis> | undefined
let secondCtx!: Context
let thirdFixture: ReturnType<typeof mountHostApis> | undefined
let thirdCtx!: Context

try {
  const commandRegistry = Registry.define<{ id: string }>("fixture.remaining.entry")
  fixture = mountHostApis({ definitions: [definition((context) => (ctx = context))], platform })
  mounted = true
  mountCount++
  await until(() => ctx != null)
  await fixture.attach()

  await check("G01.checkAppExists", { result: true, callback: true }, async () => {
    const result = await ctx.desktop!.installed("fixture-editor")
    return { result, callback: storageCalls.includes("app:fixture-editor") }
  })
  await check("G02.openPath", undefined, async () => {
    await ctx.desktop!.launch("/tmp/window.txt", "fixture-editor")
    return storageCalls.includes("path:/tmp/window.txt:fixture-editor") ? undefined : "missing callback"
  })
  await check("G03.directoryPicker", { result: ["/tmp/picked"], callback: true }, async () => {
    const result = await ctx.desktop!.pick({ directory: true, title: "Choose", multiple: false })
    return { result, callback: storageCalls.includes("directory:Choose:false") }
  })
  await check("G03.directoryPicker.cancel", { result: [], callback: true }, async () => {
    const result = await ctx.desktop!.pick({ directory: true, title: "Choose", multiple: false })
    return { result, callback: storageCalls.filter((item) => item === "directory:Choose:false").length === 2 }
  })
  await check("G03.filePicker", { result: ["/tmp/a.txt"], callback: true }, async () => {
    const result = await ctx.desktop!.pick({ directory: false, extensions: ["txt"] })
    return { result, callback: storageCalls.includes("file:txt") }
  })
  await check("G04.revealPath", { result: true, callback: true }, async () => ({
    result: await ctx.desktop!.reveal("/tmp/window.txt"),
    callback: storageCalls.includes("reveal:/tmp/window.txt"),
  }))
  await check("G05.webviewZoom", 1.25, () => ctx.desktop!.zoom())

  await check("G08.keys.ctrl-k", ["Ctrl", "K"], () => ctx.keybinds.keys("ctrl+k"))
  await check("G08.keys.none", [], () => ctx.keybinds.keys("none"))

  await check("G09.registry.add", [{ id: "remaining" }], () => {
    ctx.add(commandRegistry, { id: "remaining" })
    return ctx.list(commandRegistry)
  })
  await check("G09.registry.remove", [], () => {
    const remove = ctx.add(commandRegistry, { id: "temporary" })
    remove()
    return ctx.list(commandRegistry).filter((entry) => entry.id === "temporary")
  })

  await check("G13.translation", "Hello Ada", () => ctx.t("greeting", { name: "Ada" }))
  await check("G10.plural.one", "1 item", () => ctx.plural("items", 1))
  await check("G10.plural.other", "2 items", () => ctx.plural("items", 2))

  await check("G11.store.initial", 0, async () => {
    const store = ctx.storage.store("prefs", { schema: Schema.Struct({ n: Schema.Number }), initial: { n: 0 } })
    await until(() => store.ready())
    return store.value.n
  })
  await check("G11.store.persist", 7, async () => {
    const store = ctx.storage.store("prefs", { schema: Schema.Struct({ n: Schema.Number }), initial: { n: 0 } })
    await until(() => store.ready())
    await store.update((draft) => {
      draft.n = 7
    })
    await until(() => storageCalls.some((item) => item.startsWith("set:") && item.includes('"n":7')))
    return store.value.n
  })
  await check("G11.store.remove", true, async () => {
    const key = persistedPrefsKey
    if (!key) throw new Error("preference storage key was not observed")
    await ctx.storage.remove("prefs")
    await until(() => storageEvents.some((item) => item.key === key && (item.operation === "remove" || (item.operation === "set" && item.nullValue))))
    return storage.get(key) === undefined || storage.get(key) === "null"
  })

  await check("G12.openExternal", undefined, async () => {
    await ctx.system.openExternal("https://example.test/path?q=1")
    return storageCalls.includes("external:https://example.test/path?q=1") ? undefined : "missing callback"
  })
  await check("G12.openLocalFile", undefined, async () => {
    await ctx.system.openExternal("file:///tmp/window.txt")
    return storageCalls.includes("local:file:///tmp/window.txt") ? undefined : "missing callback"
  })

  await check("G14.workspace.remove", [{ server: "local", directory: "/tmp/project" }], () => {
    const removed: { server: string; directory: string }[] = []
    const unsubscribe = ctx.workspaces.on("remove", (workspace) =>
      removed.push({ server: workspace.server, directory: workspace.directory }),
    )
    fixture!.workspaceRemoved({ server: "local", directory: "/tmp/project" })
    unsubscribe()
    fixture!.workspaceRemoved({ server: "other", directory: "/tmp/second" })
    return removed
  })

  await fixture.unmount()
  fixture = undefined

  secondFixture = mountHostApis({ definitions: [definition((context) => (secondCtx = context))] })
  mountCount++
  await until(() => secondCtx != null)
  await secondFixture.attach()

  await check("G07.embeds.View", "Embedded child", () => {
    embedContainer = document.createElement("div")
    document.body.append(embedContainer)
    detachedEmbed = render(
      () => secondCtx.embeds.View({ id: undefined, visible: true, class: "fixture-embed", children: "Embedded child" }),
      embedContainer,
    )
    return embedContainer.querySelector(".fixture-embed")?.textContent ?? null
  })

  await secondFixture.unmount()
  secondFixture = undefined

  thirdFixture = mountHostApis({ definitions: [definition((context) => (thirdCtx = context))], platform })
  mountCount++
  await until(() => thirdCtx != null)
  await thirdFixture.attach()
  await check("G11.store.remount.initial", 0, async () => {
    const store = thirdCtx.storage.store("prefs", { schema: Schema.Struct({ n: Schema.Number }), initial: { n: 0 } })
    await until(() => store.ready())
    return store.value.n
  })
} catch {
  errors.push("suite: setup or operation failed")
} finally {
  detachedEmbed?.()
  embedContainer?.remove()
  try {
    if (thirdFixture) await thirdFixture.unmount()
    if (secondFixture) await secondFixture.unmount()
    if (fixture) await fixture.unmount()
    cleaned = cleanupCount === mountCount && fixture === undefined && secondFixture === undefined && thirdFixture !== undefined
  } catch {
    errors.push("cleanup: unmount failed")
  }

  const result = {
    status: errors.length === 0 && observations.every((item) => item.passed) ? "passed" as const : "failed" as const,
    observations,
    errors,
    mounted,
    mountCount,
    cleaned,
    cleanupCount,
    storageKey: persistedPrefsKey,
    storageEvents,
  }
  window.__pluginGuiRemainingResult = result
  document.querySelector("#result")!.textContent = JSON.stringify(result, null, 2)
}
