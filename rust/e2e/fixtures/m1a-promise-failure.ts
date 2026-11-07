import { Plugin } from "@opencode/plugin"
import { watch } from "node:fs"
import { access } from "node:fs/promises"

export default Plugin.define({
  id: "fixture.promise.failure",
  async setup(ctx) {
    await waitForMarker(ctx.location.directory)
    throw new Error("fixture promise activation failure")
  },
})

function waitForMarker(directory: string) {
  const marker = `${directory}/resource-acquired`
  return new Promise<void>((resolve, reject) => {
    const watcher = watch(directory, () => {
      void access(marker).then(() => {
        watcher.close()
        resolve()
      }, () => {})
    })
    watcher.on("error", reject)
    void access(marker).then(() => {
      watcher.close()
      resolve()
    }, () => {})
  })
}
