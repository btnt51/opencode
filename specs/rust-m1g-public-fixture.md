# M1G valid public fixture v1.1

Create unchanged at packages/tui/test/fixture/m1g/valid/tui.tsx, then freeze.
The earlier named-export-only fixture remains unchanged and unqualified.

```tsx
/** @jsxImportSource @opentui/solid */
import { appendFile } from "node:fs/promises"
import { createSignal } from "solid-js"
import { Plugin } from "@opencode/plugin/tui"

export default Plugin.define({
  id: "m1g-probe",
  setup(context) {
    const [count, setCount] = createSignal(0)

    context.ui.slot({
      append: "home.footer.status",
      render: () => <text>M1 probe {count()}</text>,
    })

    context.ui.slot({
      append: "app",
      render() {
        context.keymap.layer(() => ({
          mode: "global",
          commands: [
            {
              id: "m1.probe",
              title: "M1 probe",
              bind: "f6",
              palette: true,
              run() {
                setCount((value) => value + 1)
              },
            },
          ],
        }))
        return null
      },
    })

    return async () => {
      await new Promise((resolve) => setTimeout(resolve, 25))
      await appendFile(String(context.options.marker), "disposed\n")
    }
  },
})
```
