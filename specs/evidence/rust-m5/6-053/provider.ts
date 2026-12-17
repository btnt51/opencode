import { Plugin } from "@opencode/plugin/effect"
import { Effect } from "effect"
import { appendFile } from "node:fs/promises"

export default Plugin.define({
  id: "fixture.vcs",
  effect: (ctx) =>
    ctx.vcs.transform((editor) => {
      editor.add({
        id: "callback-vcs",
        name: "Callback VCS",
        info: () => Effect.succeed({ branch: { current: "fixture", default: "trunk" } }),
        branches: () => Effect.succeed(["fixture", "trunk"]),
        status: () => Effect.succeed([]),
        diff: (input) =>
          Effect.gen(function* () {
            const row = {
              file: "observed.txt",
              patch: [
                "--- a/observed.txt",
                "+++ b/observed.txt",
                "@@ -1 +1 @@",
                "-before",
                "+" + [input.mode, input.base ?? "NONE", input.context].join(" "),
                "",
              ].join("\n"),
              additions: 1,
              deletions: 1,
              status: "modified" as const,
            }
            yield* Effect.promise(() =>
              appendFile(input.directory + "/callback.jsonl", JSON.stringify({ input, row }) + "\n"),
            )
            return [row]
          }),
      })
      editor.default.set("callback-vcs")
    }),
})
