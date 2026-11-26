import { app, BrowserWindow } from "electron"
import { writeFileSync } from "node:fs"
import path from "node:path"
import { openDatabase } from "fixture:database"
import { createStateStore } from "fixture:state"
import { createHost } from "fixture:host"
import { setIpcEventSink } from "fixture:sink"
import { run } from "./observer.ts"

app.on("window-all-closed", () => {})
app.setPath("userData", process.env.FIXTURE_PROFILE!)
app.whenReady().then(exercise).catch(error => {
  writeFileSync(process.env.FIXTURE_REPORT!, JSON.stringify({ status: "failed", failure: String(error) }))
  app.exit(1)
})

async function exercise() {
  const database = openDatabase(path.join(app.getPath("userData"), "control.sqlite"))
  const state = createStateStore(database.db)
  const subscriptions = new Map<string, Set<number>>()
  const events: unknown[] = []
  const messages: unknown[] = []
  const host = createHost({
    db: database.db, state, subscriptions, servers: new Map(), cli: {},
    appState: () => ({ status: "running", attempt: 0 }),
    restart: async () => {},
    log: (message, data) => messages.push({ message, data }),
    write: (level, message, data) => messages.push({ level, message, data }),
  })
  const disconnect = setIpcEventSink((sender, event) => {
    if (event._tag === "PluginState" || event._tag === "PluginEvent") {
      events.push({ windowID: BrowserWindow.fromWebContents(sender)?.id, ...event, _tag: event._tag })
    }
    return true
  })
  const report = { status: "failed", electron: process.versions.electron, platform: process.platform,
    arch: process.arch, messages, events, observations: {}, failure: undefined, closed: false }
  try {
    await host.start()
    const caller = new BrowserWindow({ show: false })
    report.observations = await run({
      host, windowID: caller.id, events, observations: report.observations,
      subscribe(ipc: string, windowID: number) {
        const windows = subscriptions.get(ipc) ?? new Set<number>()
        windows.add(windowID)
        subscriptions.set(ipc, windows)
      },
    })
    report.status = "passed"
  } catch (error) {
    report.failure = String(error)
  } finally {
    try {
      await host.stop()
      disconnect()
      for (const window of BrowserWindow.getAllWindows()) window.destroy()
      state.close()
      database.close()
      report.closed = BrowserWindow.getAllWindows().length === 0
    } catch (error) {
      report.status = "failed"
      report.failure ??= String(error)
    }
    writeFileSync(process.env.FIXTURE_REPORT!, JSON.stringify(report))
    app.exit(report.status === "passed" && report.closed ? 0 : 1)
  }
}
