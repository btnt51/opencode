import { appendFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin"

const definition = Rpc.define({
  id: "fixture.agent-context.a37",
  methods: {
    read: { input: {}, output: {} },
    register: { input: {}, output: {} },
    disposeTransform: { input: {}, output: {} },
  },
  events: {},
})

export default Plugin.define({
  id: "fixture.agent-context.a37",
  async setup(ctx) {
    let dispose: () => Promise<void>
    let executed = false
    const read = async () => ({ list: await ctx.command.list(), executed })

    await ctx.rpc.register(definition, {
      read,
      register: async () => {
        const registration = await ctx.command.transform((editor) => {
          editor.add({
            name: "dc-command",
            description: "fixture command",
            execute: async () => {
              executed = true
            },
          })
        })
        dispose = () => registration.dispose()
        return read()
      },
      disposeTransform: async () => {
        await dispose()
        return read()
      },
    })

    return async () => {
      await appendFile(`${ctx.location.directory}/a37-marker`, "finalized\n")
    }
  },
})
