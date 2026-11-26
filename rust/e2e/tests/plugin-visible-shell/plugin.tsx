import { Command, LinkHandler, MenuItem, Panel, Slot, type Context } from "@opencode/plugin/gui"
import { createMemo, createSignal } from "solid-js"

const panelKey = "pe-visible:main"
const scrollKey = "pe-visible:scroll"
const sourceID = "ses_smoke_source"
const targetID = "ses_smoke_target"
const directory = "C:/OpenCode/SmokeProject"

export default function plugin(ctx: Context) {
  const [marker, setMarker] = createSignal("")
  const [commandCalls, setCommandCalls] = createSignal(0)
  const [linkCalls, setLinkCalls] = createSignal(0)
  const [commandResult, setCommandResult] = createSignal<unknown>(undefined)
  const [linkResult, setLinkResult] = createSignal<unknown>(undefined)
  const [attentionResults, setAttentionResults] = createSignal<unknown[]>([])
  const [embedResult, setEmbedResult] = createSignal<unknown>("not called")
  const [panelMenu, setPanelMenu] = createSignal<{ id: string; title: string; menu: string; order: number }[]>([])
  const [revision, setRevision] = createSignal(0)
  const refresh = () => setRevision((value) => value + 1)
  const current = () => ctx.sessions.current()
  const session = () => current() ?? ctx.tabs.list().find((tab) => tab.active)?.session
  const server = () => session()?.server.id ?? ctx.servers.list()[0]?.id
  const run = (operation: () => void) => {
    operation()
    refresh()
  }

  const state = createMemo(() => {
    revision()
    const selected = session()
    return {
      panel: selected ? ctx.layout.state(panelKey, selected) : undefined,
      sessionID: selected?.id,
      routedSessionID: current()?.id,
      panelTabs: selected ? ctx.layout.stored(selected) : [],
      sideOpened: selected ? ctx.layout.side.opened(selected) : false,
      sideWidth: ctx.layout.side.width("pe-visible"),
      scroll: selected ? ctx.layout.scroll.get(selected, scrollKey) : undefined,
      tabs: ctx.tabs.list().map((tab) => ({ id: tab.session?.id, active: tab.active, key: tab.key })),
      commandCalls: commandCalls(),
      linkCalls: linkCalls(),
      commandResult: commandResult(),
      linkResult: linkResult(),
      attentionResults: attentionResults(),
      embedResult: embedResult() === undefined ? "undefined" : embedResult(),
      panelMenu: panelMenu(),
    }
  })

  ctx.add(Slot, {
    at: "window.bottom",
    order: 0,
    render: () => (
      <section aria-label="PE visible shell fixture" data-testid="pe-visible-fixture">
        <div>
          <button onClick={() => run(() => session() && ctx.layout.open(panelKey, session()!))}>PE layout open</button>
          <button onClick={() => run(() => session() && ctx.layout.hide(panelKey, session()!))}>PE layout hide</button>
          <button onClick={() => run(() => session() && ctx.layout.toggle(panelKey, session()!))}>PE layout toggle</button>
          <button onClick={() => run(() => session() && ctx.layout.close(panelKey, session()!))}>PE layout close</button>
          <button onClick={() => run(() => ctx.layout.side.resize("pe-visible", 360))}>PE side resize</button>
          <button onClick={() => run(() => session() && ctx.layout.side.toggle(session()!))}>PE side toggle</button>
          <button onClick={() => run(() => session() && ctx.layout.scroll.set(session()!, scrollKey, { x: 2, y: 30 }))}>PE scroll set</button>
          <button onClick={() => run(() => server() && ctx.tabs.open({ server: server()!, id: sourceID }, { focus: true }))}>PE tab open A</button>
          <button onClick={() => run(() => server() && ctx.tabs.open({ server: server()!, id: targetID }, { focus: true }))}>PE tab open B</button>
          <button onClick={() => run(() => {
            const tab = ctx.tabs.list().find((item) => item.session?.id === targetID)
            if (tab) ctx.tabs.focus(tab.key)
          })}>PE tab focus B</button>
          <button onClick={() => run(() => {
            const tab = ctx.tabs.list().find((item) => item.session?.id === targetID)
            if (tab) ctx.tabs.move(tab.key, 0)
          })}>PE tab move B to 0</button>
          <button onClick={() => run(() => {
            const tab = ctx.tabs.list().find((item) => item.session?.id === targetID)
            if (tab) ctx.tabs.close(tab.key)
          })}>PE tab close B</button>
          <button onClick={() => run(() => ctx.tabs.focus("pe-visible:missing"))}>PE tab focus missing</button>
          <button onClick={() => run(() => ctx.tabs.move("pe-visible:missing", 0))}>PE tab move missing</button>
          <button onClick={() => run(() => ctx.tabs.close("pe-visible:missing"))}>PE tab close missing</button>
          <button onClick={() => run(() => ctx.layout.settings("general"))}>PE open settings general</button>
          <button onClick={() => run(() => setPanelMenu(ctx.layout.side.menu().map((item) => ({
            id: item.id,
            title: item.title,
            menu: item.menu,
            order: item.order ?? 0,
          }))))}>PE inspect panel menu</button>
          <button onClick={() => run(() => {
            const item = ctx.layout.side.menu().find((entry) => entry.id === "open" && entry.title === "PE panel")
            item?.run()
          })}>PE run panel menu item</button>
          <button onClick={() => run(() => server() && ctx.layout.draft({ server: server()!, directory, prompt: "PE unsent draft" }))}>PE open draft</button>
          <button onClick={() => run(() => server() && ctx.layout.project(server()!, "PE choose project"))}>PE choose project</button>
          <button onClick={() => run(() => setCommandResult(ctx.commands.run("pe-visible.mark")))}>PE run command</button>
          <button onClick={() => run(() => setCommandResult(ctx.commands.run("pe-visible.missing")))}>PE run missing command</button>
          <button onClick={() => run(() => setLinkResult(ctx.links.open({ href: "pe-visible://fixture" })))}>PE open matched link</button>
          <button onClick={() => run(() => setLinkResult(ctx.links.open({ href: "pe-visible://missing" })))}>PE open missing link</button>
          <button onClick={() => void notifyAttention()}>PE attention notify</button>
          <button onClick={() => void captureEmbed()}>PE capture missing embed</button>
        </div>
        <output data-testid="pe-visible-state">{JSON.stringify(state())}</output>
        <output data-testid="pe-visible-marker">{marker()}</output>
      </section>
    ),
  })

  ctx.add(Panel, {
    id: "pe-visible",
    region: "side",
    list: ({ open }) => open.filter((id) => id === "main").map((id) => ({ id, title: "PE panel" })),
    render: () => <div>PE panel body</div>,
  })

  ctx.add(MenuItem, {
    menu: "session.panel",
    id: "open",
    title: "PE panel",
    icon: "folder",
    run: () => {
      const active = session()
      if (active) ctx.layout.open(panelKey, active)
      refresh()
    },
  })

  ctx.add(Command, {
    id: "mark",
    title: "PE mark",
    run: () => {
      setCommandCalls((count) => count + 1)
      setMarker("command:PE mark")
    },
  })

  ctx.add(LinkHandler, {
    priority: 100,
    match: (link) => link.href === "pe-visible://fixture",
    exists: (link) => link.href === "pe-visible://fixture",
    open: (link) => {
      setLinkCalls((count) => count + 1)
      setMarker(`link:${link.href}`)
    },
  })

  async function notifyAttention() {
    const notice = { id: "pe-key", title: "PE notification", message: "local fixture", sound: false } as const
    const first = await ctx.attention.notify(notice)
    const second = await ctx.attention.notify(notice)
    setAttentionResults([first, second])
    refresh()
  }

  async function captureEmbed() {
    setEmbedResult(await ctx.embeds.capture("pe-no-native-view"))
    refresh()
  }
}
