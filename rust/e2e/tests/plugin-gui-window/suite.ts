import { mountHostApis, until } from "@fixture/host"
import type { Context } from "@opencode/plugin/gui"

type Observation = {
  key: string
  expected: string
  actual: string
  passed: boolean
}

declare global {
  interface Window {
    __pluginGuiWindowResult?: {
      status: "passed" | "failed"
      observations: Observation[]
      errors: string[]
      mounted: boolean
      cleaned: boolean
    }
  }
}

const observations: Observation[] = []
const errors: string[] = []
let mounted = false
let cleaned = false
let attached = false
let ctx!: Context
let fixture: ReturnType<typeof mountHostApis> | undefined

const plain = (value: unknown) => {
  if (value === undefined) return "undefined"
  try {
    const result = JSON.stringify(value)
    return result === undefined ? "undefined" : result
  } catch {
    return String(value)
  }
}

const check = async (key: string, expected: unknown, run: () => unknown | Promise<unknown>) => {
  try {
    const actual = await run()
    const expectedText = plain(expected)
    const actualText = plain(actual)
    observations.push({ key, expected: expectedText, actual: actualText, passed: expectedText === actualText })
    if (expectedText !== actualText) errors.push(`${key}: expected ${expectedText}; got ${actualText}`)
  } catch {
    const expectedText = plain(expected)
    const actualText = "THREW"
    observations.push({ key, expected: expectedText, actual: actualText, passed: false })
    errors.push(`${key}: operation threw; expected ${expectedText}`)
  }
}

const session = {
  key: "local\nses_fixture",
  id: "ses_fixture",
  tab: "tab",
  pending: false,
  location: undefined,
  server: { id: "local" },
} as Parameters<Context["layout"]["open"]>[1]

try {
  fixture = mountHostApis({
    definitions: [
      {
        id: "gw",
        windowEntry: async () => ({
          default: (context: Context) => {
            ctx = context
            return () => {
              cleaned = true
            }
          },
        }),
      },
    ],
  })
  mounted = true
  await until(() => ctx != null)

  await check("pre.appearance.mode", "light", () => ctx.appearance.mode())
  await check("pre.router.routing", false, () => ctx.router.routing())
  await check("pre.router.path", "", () => ctx.router.path())
  await check("pre.servers.list", [], () => ctx.servers.list())
  await check("pre.servers.get.local", undefined, () => ctx.servers.get("local"))
  await check("pre.sessions.list", [], () => ctx.sessions.list())
  await check("pre.sessions.current", undefined, () => ctx.sessions.current())
  await check("pre.screen.current", undefined, () => ctx.screen.current())
  await check("pre.tabs.list", [], () => ctx.tabs.list())
  await check("pre.layout.narrow", false, () => ctx.layout.narrow())
  await check("pre.layout.ready", false, () => ctx.layout.ready())
  await check("pre.layout.stored", [], () => ctx.layout.stored(session))
  await check("pre.layout.side.opened", false, () => ctx.layout.side.opened(session))
  await check("pre.layout.side.menu", [], () => ctx.layout.side.menu())
  await check("pre.layout.side.width", undefined, () => ctx.layout.side.width("panel"))
  await check("pre.layout.sidebar.opened", true, () => ctx.layout.sidebar.opened())
  await check("pre.layout.scroll.get", undefined, () => ctx.layout.scroll.get(session, "gw:scroll"))
  await check("pre.keybinds.keybind", [], () => ctx.keybinds.keybind("gw.missing"))
  await check(
    "pre.keybinds.matches",
    false,
    () => ctx.keybinds.matches("gw.missing", new KeyboardEvent("keydown", { key: "x" })),
  )
  await check("pre.commands.run", false, () => ctx.commands.run("gw.missing"))
  await check("pre.dialogs.active", false, () => ctx.dialogs.active())
  await check("pre.locale.locale", "en", () => ctx.locale.locale())
  await check("pre.locale.direction", "ltr", () => ctx.locale.direction())
  await check("web.desktop", undefined, () => ctx.desktop)

  await check("queue.layout.open", undefined, () => ctx.layout.open("gw:a", session))
  await check("queue.layout.close", undefined, () => ctx.layout.close("gw:b", session))
  await check("queue.layout.toggle", undefined, () => ctx.layout.toggle("gw:c", session))
  await check("queue.layout.scroll.set", undefined, () => ctx.layout.scroll.set(session, "gw:scroll", { x: 2, y: 3 }))
  await check("queue.layout.settings", undefined, () => ctx.layout.settings("general"))
  await check("queued.writes.before.attach", [], () => fixture!.writes)

  await check("fixture.attach", undefined, async () => {
    const result = await fixture!.attach()
    attached = true
    return result
  })
  if (attached) await until(() => ctx.layout.ready())

  await check("queued.writes.after.attach", ["open gw:a", "close gw:b", "toggle gw:c", "scroll gw:scroll", "settings general"], () => fixture!.writes)
  await check("post.layout.state.gw:a", "visible", () => ctx.layout.state("gw:a", session))
  await check("post.appearance.mode", "dark", () => ctx.appearance.mode())
  await check("post.appearance.font.mono", "fixture mono", () => ctx.appearance.font("mono"))
  await check("post.router.routing", false, () => ctx.router.routing())
  await check("post.router.path", "/", () => ctx.router.path())
  await check("post.servers.list", ["local"], () => ctx.servers.list())
  await check("post.servers.get.local", undefined, () => ctx.servers.get("local"))
  await check("post.sessions.list", [], () => ctx.sessions.list())
  await check("post.sessions.current", undefined, () => ctx.sessions.current())
  await check("post.screen.current", undefined, () => ctx.screen.current())
  await check("post.tabs.list", [], () => ctx.tabs.list())
  await check("post.layout.narrow", false, () => ctx.layout.narrow())
  await check("post.layout.ready", true, () => ctx.layout.ready())
  await check("post.layout.stored", [], () => ctx.layout.stored(session))
  await check("post.layout.side.opened", true, () => ctx.layout.side.opened(session))
  await check("post.layout.side.menu", [], () => ctx.layout.side.menu())
  await check("post.layout.side.width", undefined, () => ctx.layout.side.width("panel"))
  await check("post.layout.sidebar.opened", false, () => ctx.layout.sidebar.opened())
  await check("post.layout.scroll.get", undefined, () => ctx.layout.scroll.get(session, "gw:scroll"))
  await check("post.keybinds.keybind", [], () => ctx.keybinds.keybind("gw.missing"))
  await check(
    "post.keybinds.matches",
    false,
    () => ctx.keybinds.matches("gw.missing", new KeyboardEvent("keydown", { key: "x" })),
  )
  await check("post.commands.run", false, () => ctx.commands.run("gw.missing"))
  await check("post.dialogs.active", false, () => ctx.dialogs.active())
  await check("post.locale.locale", "en", () => ctx.locale.locale())
  await check("post.locale.direction", "ltr", () => ctx.locale.direction())

  await check("storage.memory.initial", 0, () => {
    const [store] = ctx.storage.memory("gw.counter", { initial: { count: 0 } })
    return store.count
  })
  await check("storage.memory.mutate-and-reopen", 1, () => {
    const [store, mutate] = ctx.storage.memory("gw.counter", { initial: { count: 99 } })
    mutate((draft: { count: number }) => {
      draft.count = 1
    })
    return ctx.storage.memory("gw.counter", { initial: { count: 99 } })[0].count
  })
  await check("attention.notify", { notification: false, sound: false }, () =>
    ctx.attention.notify({ title: "GW", message: "fixture" }),
  )
  await check("embeds.capture.missing", undefined, () => ctx.embeds.capture("missing"))
  await check("links.open.unhandled", false, () => ctx.links.open({ href: "gw-unhandled://missing" }))
  await check("links.exists.unhandled", false, () => ctx.links.exists({ href: "gw-unhandled://missing" }))

  await check("tabs.open.stand-in", undefined, () => ctx.tabs.open({ server: "local", id: "ses_gw" }, { focus: true }))
  await check("tabs.focus.missing", undefined, () => ctx.tabs.focus("gw-missing"))
  await check("tabs.move.missing", undefined, () => ctx.tabs.move("gw-missing", 0))
  await check("tabs.close.missing", undefined, () => ctx.tabs.close("gw-missing"))
  await check("layout.hide.stand-in", undefined, () => ctx.layout.hide("gw:a", session))
  await check("layout.side.toggle.stand-in", undefined, () => ctx.layout.side.toggle(session))
  await check("layout.side.resize.stand-in", undefined, () => ctx.layout.side.resize("panel", 360))
  await check("layout.project.stand-in", undefined, () => ctx.layout.project("local", "GW"))
  await check("layout.draft.stand-in", undefined, () =>
    ctx.layout.draft({ server: "local", directory: "/fixture", prompt: "GW" }),
  )

  await check("system.clipboard.round-trip", "GW clipboard fixture", async () => {
    await ctx.system.copy("GW clipboard fixture")
    return navigator.clipboard.readText()
  })
  await check("system.save.web", true, () => ctx.system.save({ name: "gw.txt", content: "GW bytes" }))
} catch {
  errors.push("suite: setup or wait operation threw")
} finally {
  try {
    if (fixture) {
      await fixture.unmount()
      await until(() => cleaned)
    }
  } catch {
    errors.push("cleanup: unmount or cleanup wait threw")
  }

  const result = {
    status: errors.length === 0 && observations.every((item) => item.passed) ? "passed" as const : "failed" as const,
    observations,
    errors,
    mounted,
    cleaned,
  }
  window.__pluginGuiWindowResult = result
  document.querySelector("#result")!.textContent = JSON.stringify(result, null, 2)
}
