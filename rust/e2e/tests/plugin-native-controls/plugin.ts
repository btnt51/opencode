import { Ipc, Contract } from "@opencode/plugin/gui/main"
import { Effect, Schema, SchemaGetter } from "effect"
import { BrowserWindow, WebContentsView } from "electron"

const echo = Ipc.define({
  id: "he-native.echo",
  state: Schema.String,
  methods: { echo: { input: Schema.String, output: Schema.String } },
  events: { changed: Schema.String },
})

const content = Ipc.define({
  id: "he-native.child.echo",
  state: Schema.String,
  methods: { echo: { input: Schema.String, output: Schema.String } },
  events: {},
})

const pendingInput = Schema.String.pipe(Schema.decodeTo(Schema.String, {
  decode: SchemaGetter.transformEffect((value: string) => Effect.promise(() => new Promise<string>((resolve) => {
    pendingEntered = true
    releasePending = () => resolve(value)
  }))),
  encode: SchemaGetter.passthrough<string>(),
}))

const pending = Ipc.define({
  id: "he-native.pending",
  state: Schema.Number,
  methods: { echo: { input: pendingInput, output: Schema.String } },
  events: {},
})

const control = Ipc.define({
  id: "he-native.control",
  state: Schema.Number,
  methods: {
    probeGuards: { input: Schema.Void, output: Schema.Struct({ contract: Schema.String, foreign: Schema.String, missing: Schema.String }) },
    count: { input: Schema.Void, output: Schema.Number },
    prepareView: { input: Schema.Void, output: Schema.Struct({ windowID: Schema.Number, embedID: Schema.String }) },
    ready: { input: Schema.Void, output: Schema.Struct({ contentReady: Schema.Boolean, visible: Schema.Boolean, content: Schema.String }) },
    withdraw: { input: Schema.Void, output: Schema.Void },
    pendingEntered: { input: Schema.Void, output: Schema.Boolean },
    withdrawPending: { input: Schema.Void, output: Schema.Void },
    releasePending: { input: Schema.Void, output: Schema.Void },
    pendingCount: { input: Schema.Void, output: Schema.Number },
  },
  events: {},
})

const childControl = Ipc.define({
  id: "he-native.child.control",
  state: Schema.Boolean,
  methods: { attemptCollision: { input: Schema.Void, output: Schema.String } },
  events: {},
})

type EmbedHandle = { id: string; show(visible: boolean): void; on(event: "visible", callback: (visible: boolean) => void): () => void; dispose(): void }
type IpcHandle = { changed(windowID: number): void; emit(event: "changed", value: string, windowID: number): void; dispose(): void }
type MainContext = {
  provide(definition: unknown, implementation: unknown): IpcHandle
  onCleanup(callback: () => void): void
  embeds: { create(view: WebContentsView, window: BrowserWindow): EmbedHandle }
}

let pendingEntered = false
let releasePending: (() => void) | undefined

export async function primary(ctx: MainContext) {
  let state = "ready"
  let calls = 0
  let view: WebContentsView | undefined
  let window: BrowserWindow | undefined
  let embed: EmbedHandle | undefined
  let visible = false
  let contentText = ""

  const provided = ctx.provide(echo, {
    state: () => state,
    echo(input: string, caller: { window: number }) {
      calls += 1
      if (input === "__invalid_output__") return 7 as never
      state = input
      provided.changed(caller.window)
      provided.emit("changed", input, caller.window)
      return input
    },
  })

  let pendingCalls = 0
  const pendingHandle = ctx.provide(pending, {
    state: () => pendingCalls,
    echo(input: string) {
      pendingCalls += 1
      return input
    },
  })
  ctx.provide(content, { state: () => "parent", echo: (input: string) => input })

  ctx.provide(control, {
    state: () => calls,
    probeGuards() {
      const contract = Contract.define<string>("he-native.invalid.contract")
      const foreign = Ipc.define({ id: "outside.invalid", state: Schema.String, methods: {}, events: {} })
      const missing = Ipc.define({ id: "he-native.invalid.missing", state: Schema.String, methods: { echo: { input: Schema.String, output: Schema.String } }, events: {} })
      const message = (attempt: () => unknown) => {
        try {
          attempt()
          return "no error"
        } catch (error) {
          return error instanceof Error ? error.message : String(error)
        }
      }
      return {
        contract: message(() => ctx.provide(contract, {})),
        foreign: message(() => ctx.provide(foreign, {})),
        missing: message(() => ctx.provide(missing, {})),
      }
    },
    count: () => calls,
    async prepareView() {
      window = new BrowserWindow({ show: false, width: 320, height: 240 })
      await window.loadURL("data:text/html,<html><body>NE native window</body></html>")
      view = new WebContentsView()
      await view.webContents.loadURL("data:text/html,<html><body>NE native content</body></html>")
      contentText = await view.webContents.executeJavaScript("document.body.textContent") as string
      embed = ctx.embeds.create(view, window)
      embed.on("visible", (value: boolean) => { visible = value })
      embed.show(true)
      window.show()
      return { windowID: window.id, embedID: embed.id }
    },
    async ready() {
      if (view && visible) {
        await view.webContents.executeJavaScript("new Promise((resolve) => requestAnimationFrame(() => requestAnimationFrame(resolve)))")
        contentText = await view.webContents.executeJavaScript("document.body.textContent") as string
      }
      return {
        contentReady: Boolean(view && !view.webContents.isLoading() && contentText.includes("NE native content")),
        visible,
        content: contentText,
      }
    },
    withdraw: () => provided.dispose(),
    pendingEntered: () => pendingEntered,
    withdrawPending: () => pendingHandle.dispose(),
    releasePending: () => releasePending?.(),
    pendingCount: () => pendingCalls,
  })

  ctx.onCleanup(() => {
    embed?.dispose()
    if (window && !window.isDestroyed()) window.destroy()
  })
}

export async function child(ctx: MainContext) {
  let collisionMessage = "not attempted"
  ctx.provide(childControl, {
    state: () => collisionMessage === "not attempted",
    attemptCollision() {
      try {
        ctx.provide(content, { state: () => "child", echo: (input: string) => input })
        collisionMessage = "no error"
      } catch (error) {
        collisionMessage = error instanceof Error ? error.message : String(error)
      }
      return collisionMessage
    },
  })
}
