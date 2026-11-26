import { Contract, Ipc, Plugin, Registry, Store, useDrawer, usePanel } from "@opencode/plugin/gui"
import { DrawerContext, PanelContext } from "@opencode/plugin/gui/host"
import { PluginContextProvider, usePlugin } from "@opencode/plugin/tui"
import { Int, String, Struct } from "effect/Schema"
import { createComponent, createSignal } from "solid-js"
import { render } from "solid-js/web"

type Result = {
  status: "passed" | "failed"
  mounted: boolean
  cleaned: boolean
  observations: unknown[]
  errors: string[]
}

declare global {
  interface Window {
    __pluginGuiHelpersResult?: Result
  }
}

const result: Result = {
  status: "failed",
  mounted: false,
  cleaned: false,
  observations: [],
  errors: [],
}

function fail(message: string) {
  result.errors.push(message)
}

function same(actual: unknown, expected: unknown, label: string) {
  if (actual !== expected) fail(`${label} did not preserve identity`)
}

function equal(actual: unknown, expected: unknown, label: string) {
  if (JSON.stringify(actual) !== JSON.stringify(expected)) {
    fail(`${label} mismatch: expected ${JSON.stringify(expected)}, got ${JSON.stringify(actual)}`)
  }
}

function publish() {
  window.__pluginGuiHelpersResult = result
  const target = document.querySelector<HTMLElement>("#result")
  if (!target) return
  target.dataset.status = result.status
  target.textContent = JSON.stringify(result)
}

function main() {
  let dispose: (() => void) | undefined
  let pluginDispose: (() => void) | undefined
  let outsidePluginDispose: (() => void) | undefined
  const fixture = document.querySelector<HTMLElement>("#fixture")
  if (!fixture) {
    fail("fixture mount node was missing")
    result.status = "failed"
    publish()
    return
  }

  const placement = createSignal("side")
  let resizeWidth = 0
  let toggleCount = 0
  const frame = {
    visible: () => true,
    present: () => true,
    placement: placement[0],
    reserve: () => false,
    animate: () => true,
    sidebar: {
      opened: () => false,
      width: () => 240,
      transition: () => true,
      resize(width: number) {
        resizeWidth = width
      },
      toggle() {
        toggleCount += 1
      },
    },
    open: () => ["main"],
  }
  const drawerPayload = {
    title: "GP detail",
    content: document.createElement("span"),
    trigger: document.createElement("button"),
  }
  let drawerOpen: unknown
  let drawerCloseCount = 0

  try {
    dispose = render(() => {
      const panelTree = createComponent(PanelContext.Provider, {
        value: frame,
        get children() {
          return createComponent(() => {
            const panel = usePanel()
            same(panel, frame, "usePanel provider value")
            equal(
              [panel.visible(), panel.present(), panel.reserve(), panel.animate(), panel.sidebar.opened(), panel.sidebar.width(), panel.sidebar.transition(), panel.open()],
              [true, true, false, true, false, 240, true, ["main"]],
              "usePanel reads",
            )
            equal(panel.placement(), "side", "initial panel placement")
            panel.sidebar.resize(312)
            panel.sidebar.toggle()
            placement[1]("mobile")
            equal(panel.placement(), "mobile", "reactive panel placement")
            equal([resizeWidth, toggleCount], [312, 1], "panel callbacks")
            result.observations.push({ panel: "provider-identity", placement: panel.placement() })

            return createComponent(DrawerContext.Provider, {
              value: {
                open(view: typeof drawerPayload) {
                  drawerOpen = view
                },
                close() {
                  drawerCloseCount += 1
                },
              },
              get children() {
                return createComponent(() => {
                  const drawer = useDrawer()
                  if (!drawer) {
                    fail("useDrawer did not return the provided drawer value")
                    return null
                  }
                  drawer.open(drawerPayload)
                  drawer.close()
                  same(drawerOpen, drawerPayload, "drawer open payload")
                  equal(drawerCloseCount, 1, "drawer close callback")
                  result.observations.push({ drawer: "provider-value", title: drawerPayload.title })
                  return null
                }, {})
              },
            })
          }, {})
        },
      })
      return panelTree
    }, fixture)
    result.mounted = true

    try {
      usePanel()
      fail("usePanel outside its provider did not throw")
    } catch {
      result.observations.push({ panel: "outside-provider-threw" })
    }
    equal(useDrawer(), undefined, "useDrawer outside its provider")
    result.observations.push({ drawer: "outside-provider-undefined" })

    const registry = Registry.define("gp.items")
    const contract = Contract.define("gp.contract")
    const ipcSpec = {
      id: "gp.ipc",
      methods: {
        echo: { input: String, output: String },
      },
    }
    const ipc = Ipc.define(ipcSpec)
    for (const [label, value, expected] of [
      ["Registry", registry, { kind: "registry", id: "gp.items" }],
      ["Contract", contract, { kind: "contract", id: "gp.contract" }],
      ["Ipc", ipc, { kind: "ipc", id: "gp.ipc" }],
    ] as const) {
      equal([value.kind, value.id], [expected.kind, expected.id], `${label} declaration`)
      result.observations.push({ helper: label, kind: value.kind, id: value.id })
    }
    same(ipc.spec, ipcSpec, "Ipc spec")

    const storeSchema = Struct({ count: Int })
    const initial = { count: 3 }
    const from = "gp-origin"
    const sessionStore = Store.session(storeSchema, initial, from)
    equal(sessionStore.scope, "session", "session store scope")
    same(sessionStore.schema, storeSchema, "session store schema")
    same(sessionStore.initial, initial, "session store initial")
    equal(sessionStore.from, from, "session store source")
    const sessionWithoutFrom = Store.session(storeSchema, initial)
    equal(sessionWithoutFrom.from, undefined, "optional session store source")
    const globalStore = Store.global(storeSchema, initial, from)
    equal(globalStore.scope, "global", "global store scope")
    same(globalStore.schema, storeSchema, "global store schema")
    same(globalStore.initial, initial, "global store initial")
    equal(globalStore.from, from, "global store source")
    result.observations.push({ stores: [sessionStore.scope, globalStore.scope] })

    const setup = () => undefined
    const pluginInput = { setup }
    const plugin = Plugin.define(pluginInput)
    same(plugin, pluginInput, "Plugin.define declaration")
    same(plugin.setup, setup, "Plugin.define setup")
    result.observations.push({ helper: "Plugin.define", setup: plugin.setup === setup })

    const location = { id: "gp-plugin-context-location" }
    const outerContext = { location: { default: () => location } } as ReturnType<typeof usePlugin>
    const innerLocation = { id: "gp-nested-plugin-context-location" }
    const innerContext = { location: { default: () => innerLocation } } as ReturnType<typeof usePlugin>
    pluginDispose = render(
      () =>
        createComponent(PluginContextProvider, {
          value: outerContext,
          get children() {
            return [
              createComponent(() => {
                const context = usePlugin()
                same(context, outerContext, "outer plugin context")
                same(context.location.default(), location, "outer plugin location")
                return createComponent(PluginContextProvider, {
                  value: innerContext,
                  get children() {
                    return createComponent(() => {
                      const nested = usePlugin()
                      same(nested, innerContext, "nested plugin context")
                      same(nested.location.default(), innerLocation, "nested plugin location")
                      result.observations.push({ pluginContext: "nested" })
                      return null
                    }, {})
                  },
                })
              }, {}),
              createComponent(() => {
                const restored = usePlugin()
                same(restored, outerContext, "restored outer plugin context")
                same(restored.location.default(), location, "restored outer plugin location")
                result.observations.push({ pluginContext: "outer-restored" })
                return null
              }, {}),
            ]
          },
        }),
      fixture,
    )
    outsidePluginDispose = render(() => {
      try {
        usePlugin()
        fail("usePlugin outside its provider did not throw")
      } catch (error) {
        equal(error instanceof Error ? error.message : String(error), "PluginContextProvider is missing", "outside plugin context error")
        result.observations.push({ pluginContext: "outside-provider-threw" })
      }
      return null
    }, fixture)
  } catch (error) {
    fail(`public helper behavior: ${error instanceof Error ? error.message : String(error)}`)
  } finally {
    try {
      dispose?.()
    } catch (error) {
      fail(`Solid owner cleanup: ${error instanceof Error ? error.message : String(error)}`)
    }
    try {
      pluginDispose?.()
      outsidePluginDispose?.()
    } catch (error) {
      fail(`plugin context owner cleanup: ${error instanceof Error ? error.message : String(error)}`)
    }
    fixture.replaceChildren()
    result.cleaned = fixture.childNodes.length === 0
    if (!result.cleaned) fail("fixture DOM nodes remained after cleanup")
    result.status = result.errors.length === 0 ? "passed" : "failed"
    publish()
  }
}

main()
