import { Plugin } from "@opencode/plugin/effect"
import { Effect } from "effect"
import { watch } from "node:fs"
import { access } from "node:fs/promises"

export default Plugin.define({
  id: "fixture.effect.failure",
  effect: (ctx) => Effect.gen(function* () {
    yield* Effect.promise(() => waitForMarker(ctx.location.directory))
    return yield* Effect.fail(new Error("fixture effect activation failure"))
  }),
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
