import { nativeImage } from "electron"

type Options = {
  host: {
    call(request: { ipc: string; method: string; input?: unknown }, caller: { window: number; signal: AbortSignal }): Promise<unknown>
    snapshot(ipc: string, windowID: number): Promise<unknown>
    embed(windowID: number, id: string, options: { visible: true; bounds: { x: number; y: number; width: number; height: number } }): Promise<unknown>
    capture(windowID: number, id: string): Promise<Uint8Array | undefined>
  }
  windowID: number
  subscribe(ipc: string, windowID: number): void
  events: { windowID: number; _tag: string; ipc: string; state?: unknown; name?: string; data?: unknown }[]
  observations: Record<string, unknown>
}

export async function run({ host, windowID, subscribe, events, observations }: Options) {
  const results = observations
  subscribe("he-native.echo", windowID)

  const call = (ipc: string, method: string, input?: unknown) => host.call(
    { ipc, method, ...(input === undefined ? {} : { input }) },
    { window: windowID, signal: new AbortController().signal },
  )
  const expectCode = async (id: string, invoke: () => Promise<unknown>, code: string) => {
    try {
      await invoke()
    } catch (error) {
      const actual = (error as { code?: unknown })?.code
      assert(actual === code, `${id}: expected error code ${code}, got ${String(actual)}`)
      results[id] = actual
      return
    }
    throw new Error(`${id}: expected error code ${code}`)
  }
  const waitFor = async (id: string, predicate: () => boolean | Promise<boolean>) => {
    const deadline = Date.now() + 5000
    while (Date.now() < deadline) {
      if (await predicate()) return
      await new Promise((resolve) => setTimeout(resolve, 20))
    }
    assert(await predicate(), `${id}: readiness timed out`)
  }

  const before = await host.snapshot("he-native.echo", windowID) as { available: boolean; state?: unknown }
  assert(before.available === true && before.state === "ready", `initial snapshot should be available and ready, got ${JSON.stringify(before)}`)
  results.initialState = before

  const guards = await call("he-native.control", "probeGuards") as { contract: string; foreign: string; missing: string }
  assert(/contract/i.test(guards.contract), "Contract-token provision should report a plain contract error")
  assert(/own|namespace/i.test(guards.foreign), "outside-namespace provision should report an own-IPC error")
  assert(/method|implementation/i.test(guards.missing), "missing-method provision should report a plain method error")
  results.provisionErrors = guards

  await expectCode("contractTokenUnavailable", () => call("he-native.invalid.contract", "value"), "unavailable")
  await expectCode("foreignIpcUnavailable", () => call("outside.invalid", "value"), "unavailable")
  await expectCode("missingImplementationUnavailable", () => call("he-native.invalid.missing", "echo", "x"), "unavailable")
  await expectCode("missingMethod", () => call("he-native.echo", "missing"), "method")

  const countBefore = await call("he-native.control", "count") as number
  await expectCode("invalidInput", () => call("he-native.echo", "echo", { not: "a string" }), "input")
  const countAfter = await call("he-native.control", "count") as number
  assert(countAfter === countBefore, "invalid String input must not invoke the method")
  results.invalidInputHandlerCount = countAfter

  const pendingCountBefore = await call("he-native.control", "pendingCount") as number
  const pendingCall = call("he-native.pending", "echo", "withdraw-during-decode")
  await waitFor("pendingInputDecoderEntered", () => call("he-native.control", "pendingEntered").then(Boolean))
  await call("he-native.control", "withdrawPending")
  await call("he-native.control", "releasePending")
  await expectCode("withdrawnWhileInputDecoding", () => pendingCall, "unavailable")
  const pendingCountAfter = await call("he-native.control", "pendingCount") as number
  assert(pendingCountAfter === pendingCountBefore, "withdrawing during async input decoding must prevent the method from running")
  results.withdrawalDuringDecode = { entered: true, handlerCount: pendingCountAfter }

  const echoed = await call("he-native.echo", "echo", "hi")
  assert(echoed === "hi", `echo should return hi, got ${String(echoed)}`)
  const after = await host.snapshot("he-native.echo", windowID) as { available: boolean; state?: unknown }
  assert(after.available === true && after.state === "hi", `snapshot should be available with hi state, got ${JSON.stringify(after)}`)
  await waitFor("targetedChangedObservations", () =>
    events.some((event) => event.windowID === windowID && event.ipc === "he-native.echo" && event._tag === "PluginState" && event.state === "hi")
    && events.some((event) => event.windowID === windowID && event.ipc === "he-native.echo" && event._tag === "PluginEvent" && event.name === "changed" && event.data === "hi"),
  )
  results.echo = echoed
  results.stateAfterEcho = after
  results.changedState = events.find((event) => event.windowID === windowID && event.ipc === "he-native.echo" && event._tag === "PluginState" && event.state === "hi")
  results.changedEvent = events.find((event) => event.windowID === windowID && event.ipc === "he-native.echo" && event._tag === "PluginEvent" && event.name === "changed" && event.data === "hi")

  await expectCode("invalidOutput", () => call("he-native.echo", "echo", "__invalid_output__"), "output")

  const originalBefore = await call("he-native.child.echo", "echo", "parent-owned")
  assert(originalBefore === "parent-owned", "parent-owned child IPC should be callable before the collision attempt")
  const collision = await call("he-native.child.control", "attemptCollision") as string
  assert(/already provided/i.test(collision), `child IPC collision should report that it is already provided, got ${collision}`)
  const originalAfter = await call("he-native.child.echo", "echo", "parent-owned")
  assert(originalAfter === "parent-owned", "parent-owned child IPC should remain callable after collision")
  results.childCollision = collision
  results.parentOwnedChildIpc = { before: originalBefore, after: originalAfter }

  const view = await call("he-native.control", "prepareView") as { windowID: number; embedID: string }
  assert(Number.isInteger(view.windowID) && typeof view.embedID === "string" && view.embedID.length > 0, "prepareView should return a window ID and embed ID")
  await host.embed(view.windowID, view.embedID, { visible: true, bounds: { x: 0, y: 0, width: 320, height: 200 } })
  const ready = async () => await call("he-native.control", "ready") as { contentReady: boolean; visible: boolean; content: string }
  await waitFor("nativeContentReadyAndVisible", async () => {
    const value = await ready()
    return value.contentReady && value.visible && value.content.includes("NE native content")
  })

  await call("he-native.control", "withdraw")
  await expectCode("withdrawnUnavailable", () => call("he-native.echo", "echo", "after-withdrawal"), "unavailable")
  const withdrawn = await host.snapshot("he-native.echo", windowID) as { available: boolean; state?: unknown }
  assert(withdrawn.available === false, `withdrawn snapshot should be unavailable, got ${JSON.stringify(withdrawn)}`)
  results.withdrawnSnapshot = withdrawn
  results.withdrawn = true

  const captureDeadline = Date.now() + 4000
  let bytes: Uint8Array | undefined
  while (Date.now() < captureDeadline) {
    try {
      bytes = await host.capture(view.windowID, view.embedID)
      break
    } catch (error) {
      const value = error as { name?: unknown; code?: unknown }
      if (value.name !== "UnknownVizError" && value.code !== "UnknownVizError") throw error
      results.captureRetry = "UnknownVizError"
      await new Promise((resolve) => setTimeout(resolve, 100))
    }
  }
  assert(bytes instanceof Uint8Array && bytes.byteLength > 0, "visible native content should produce captured bytes")
  assert(bytes[0] === 0xff && bytes[1] === 0xd8, "captured bytes should be JPEG data")
  const image = nativeImage.createFromBuffer(Buffer.from(bytes))
  const size = image.getSize()
  assert(size.width > 0 && size.height > 0, "captured bytes should decode to an image with positive dimensions")
  results.nativeContent = { ready: true, visible: true, captureBytes: bytes.byteLength, width: size.width, height: size.height }

  return results
}

function assert(condition: unknown, message: string): asserts condition {
  if (!condition) throw new Error(message)
}
