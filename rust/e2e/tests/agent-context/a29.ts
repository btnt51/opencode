import { Plugin, Rpc } from "@opencode/plugin"
import { Agent } from "@opencode/schema/agent"

const ids = ["a29-z", "a29-m", "a29-a"] as const
const alternate = "a29-false"
const definition = Rpc.define({
  id: "fixture.agent-context.a29",
  methods: {
    read: { input: {}, output: {} },
    registerB: { input: {}, output: {} },
    append: { input: {}, output: {} },
    replace: { input: {}, output: {} },
    copyRules: { input: {}, output: {} },
    singleRule: { input: {}, output: {} },
    editFirst: { input: {}, output: {} },
    insertSecond: { input: {}, output: {} },
    prependDeny: { input: {}, output: {} },
    copiedInsert: { input: {}, output: {} },
    duplicateAsk: { input: {}, output: {} },
    observeC: { input: {}, output: {} },
    recreateC: { input: {}, output: {} },
    disposeC: { input: {}, output: {} },
    reload: { input: {}, output: {} },
    disposeB: { input: {}, output: {} },
  },
  events: {},
})

function message(error: unknown) {
  return error instanceof Error ? error.message : String(error)
}

export default Plugin.define({
  id: "fixture.agent-context.a29",
  async setup(ctx) {
    const calls: unknown[] = []
    let disposeB: () => Promise<void>
    let disposeC: () => Promise<void>

    // Keep a single copy of each full record, including unrelated agents.
    const records: string[] = []
    const record = (value: unknown) => {
      if (value === undefined) return null
      const json = JSON.stringify(value)
      const index = records.indexOf(json)
      return index < 0 ? records.push(json) - 1 : index
    }
    const snapshot = (editor: { get(id: string): unknown; list(): readonly unknown[] }) => {
      const entries = ids.map((id) => editor.get(id))
      const list = editor.list()
      return {
        entries: entries.map(record),
        missing: entries.map((entry) => entry === undefined),
        alternateMissing: editor.get(alternate) === undefined,
        array: Array.isArray(list),
        list: list.map(record),
      }
    }

    await ctx.agent.transform((editor) => {
      const before = snapshot(editor)
      const updates = ids.map((id) => {
        const inside: unknown[] = []
        const result = editor.update(id, (agent) => {
          inside.push({ agent: record(agent), state: snapshot(editor) })
          agent.description = `A ${id}`
        })
        return { inside, returnedUndefined: result === undefined, after: snapshot(editor) }
      })
      editor.default(ids[1])
      calls.push({ name: "A", before, updates, after: snapshot(editor) })
    })

    const failure = (error: unknown) => ({ failure: message(error) })
    // Keep the original public responses alive across subsequent registrations and reloads.
    const retained: { value: unknown; saved: string }[] = []
    const read = async () => {
      const current = { calls: [...calls], records: [...records] }
      const value = {
        list: await ctx.agent.list().catch(failure),
        gets: await Promise.all(ids.map((agentID) => ctx.agent.get({ agentID }).catch(failure))),
      }
      const alternateError = await ctx.agent.get({ agentID: alternate }).then(() => null, message)
      const unchanged = retained.map((previous) => JSON.stringify(previous.value) === previous.saved)
      retained.push({ value, saved: JSON.stringify(value) })
      return { ...current, ...value, alternateError, unchanged }
    }

    const registerB = async (
      operation: "description" | "append" | "replace" | "copyRules" | "singleRule" | "editFirst" | "insertSecond"
        | "prependDeny" | "copiedInsert" | "duplicateAsk",
    ) => {
      calls.length = 0
      const registration = await ctx.agent.transform((editor) => {
        const before = snapshot(editor)
        const inside: unknown[] = []
        const changed: unknown[] = []
        const result = editor.update(ids[0], (agent) => {
          inside.push({ agent: record(agent), state: snapshot(editor) })
          if (operation === "description") {
            agent.description = "B a29-z"
            agent.id = Agent.ID.make(alternate)
            return
          }
          const ask = { action: "external_directory", resource: "*", effect: "ask" } as const
          const deny = { action: "external_directory", resource: "fixture/*", effect: "deny" } as const
          if (operation === "append") agent.permissions.push(ask, deny)
          if (operation === "replace") agent.permissions = [deny, ask, { ...deny }]
          if (operation === "copyRules") agent.permissions = structuredClone(agent.permissions)
          if (operation === "singleRule") agent.permissions = [{ action: "*", resource: "*", effect: "allow" }]
          if (operation === "editFirst") {
            const first = agent.permissions[0]
            if (!first) throw new Error("Missing initial permission")
            first.effect = "deny"
          }
          if (operation === "insertSecond") agent.permissions.splice(1, 0, { ...deny, resource: "*" })
          if (operation === "prependDeny") agent.permissions.unshift({ action: "*", resource: "*", effect: "deny" })
          if (operation === "copiedInsert") {
            const copy = structuredClone(agent.permissions)
            copy.splice(1, 0, { ...deny, resource: "*" })
            agent.permissions = copy
          }
          if (operation === "duplicateAsk") agent.permissions.push(ask, { ...ask })
          changed.push({ agent: record(agent), state: snapshot(editor) })
        })
        calls.push({ name: "B", before, inside, changed, returnedUndefined: result === undefined, after: snapshot(editor) })
      })
      disposeB = () => registration.dispose()
      return read()
    }

    const registerC = async (recreate: boolean) => {
      calls.length = 0
      const registration = await ctx.agent.transform((editor) => {
        const before = snapshot(editor)
        if (!recreate) {
          calls.push({ name: "C", before })
          return
        }
        const removed = editor.remove(ids[0])
        const missing = snapshot(editor)
        const inside: unknown[] = []
        const result = editor.update(ids[0], (agent) => {
          inside.push({ agent: record(agent), state: snapshot(editor) })
          agent.description = "C a29-z"
        })
        calls.push({
          name: "C", before, removedUndefined: removed === undefined, missing,
          inside, returnedUndefined: result === undefined, after: snapshot(editor),
        })
      })
      disposeC = () => registration.dispose()
      return read()
    }

    await ctx.rpc.register(definition, {
      read,
      registerB: () => registerB("description"),
      append: () => registerB("append"),
      replace: () => registerB("replace"),
      copyRules: () => registerB("copyRules"),
      singleRule: () => registerB("singleRule"),
      editFirst: () => registerB("editFirst"),
      insertSecond: () => registerB("insertSecond"),
      prependDeny: () => registerB("prependDeny"),
      copiedInsert: () => registerB("copiedInsert"),
      duplicateAsk: () => registerB("duplicateAsk"),
      observeC: () => registerC(false),
      recreateC: () => registerC(true),
      disposeC: async () => {
        calls.length = 0
        await disposeC()
        return read()
      },
      reload: async () => {
        calls.length = 0
        await ctx.agent.reload()
        return read()
      },
      disposeB: async () => {
        calls.length = 0
        await disposeB()
        return read()
      },
    })
  },
})
