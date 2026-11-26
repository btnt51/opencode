import { Rpc } from "@opencode/schema/rpc"
import { Plugin } from "@opencode/plugin/tui"
import { z } from "zod"

const definition = Rpc.define({
  id: "fixture.tui-sdk",
  methods: {
    echo: {
      input: z.object({ text: z.string() }),
      output: z.object({ text: z.string() }),
    },
  },
  events: {},
})

export default Plugin.define({
  id: "fixture.tui-sdk",
  async setup(context) {
    const sequences = { model: 0, synced: 0 }
    for await (const event of context.client.experimental.session.log({ sessionID: "ses_sdk", after: 5 })) {
      if (
        event.type === "session.model.selected" &&
        event.data.sessionID === "ses_sdk" &&
        event.durable.aggregateID === "ses_sdk"
      ) {
        sequences.model = event.durable.seq
      }
      if (event.type === "log.synced" && event.aggregateID === "ses_sdk") sequences.synced = event.seq
    }

    const response = await context.client.rpc(definition).echo({ text: "owned" })

    context.ui.slot({
      append: "home.footer",
      render: () => <text>{`SDK log ${sequences.model} synced ${sequences.synced} RPC ${response.text}`}</text>,
    })
  },
})
