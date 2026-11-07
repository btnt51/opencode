# M1d public legacy fixture v1.1

Applies identically to both briefs. Freeze this representative old-API source
before qualification and use it unchanged. Normal fixture-local package links
are provisioned by coordinator; no resolver interception/source rewriting.

```ts
import type { Plugin } from "@opencode-ai/plugin"
import { tool } from "@opencode-ai/plugin/tool"
import { writeFile } from "node:fs/promises"

const fixture: Plugin = async ({ directory, worktree }, options) => ({
  tool: {
    echo: tool({
      description: "Legacy echo",
      args: { text: tool.schema.string().min(1) },
      async execute(args, context) {
        return JSON.stringify({
          text: args.text,
          directory,
          worktree,
          contextDirectory: context.directory,
          contextWorktree: context.worktree,
          sessionID: context.sessionID,
          messageID: context.messageID,
          agent: context.agent,
          aborted: context.abort.aborted,
          options,
        })
      },
    }),
  },
  async dispose() {
    await new Promise((resolve) => setTimeout(resolve, 50))
    await writeFile(`${directory}/legacy-disposed`, "done")
  },
})
export default fixture
```

Start the real bridge, then use:

```json
{"id":1,"op":"instance.open","mode":"legacy","directory":"/ABS/TEMP","plugins":["/ABS/fixture.ts"]}
{"id":2,"op":"rpc.call","instance":"HANDLE","rpcID":"opencode.bridge.legacyTools","method":"list","input":{}}
{"id":3,"op":"rpc.call","instance":"HANDLE","rpcID":"opencode.bridge.legacyTools","method":"execute","input":{"name":"echo","args":{"text":"hello"},"context":{"sessionID":"s","messageID":"m","agent":"a","callID":"c"}}}
{"id":4,"op":"instance.reload","instance":"HANDLE"}
{"id":5,"op":"instance.dispose","instance":"NEW_HANDLE"}
{"id":6,"op":"close"}
```

List is exactly [{name:"echo",description:"Legacy echo"}]. Decode execute
result.content: text=hello, all directory/worktree fields=/ABS/TEMP,
sessionID=s/messageID=m/agent=a, aborted=false, options={}. Metadata is {}.
callID maps only to V2 execution ID; legacy ToolContext has no callID/id.
The dispose marker must exist before reload/dispose/close acknowledgment.

Root tool import is also supported. Additional test-owned fixtures may exercise
Zod defaults/stripping, structured output, metadata updates, aborted tools,
explicitly unsupported features, and failed activation. Do not modify the frozen
representative source to accommodate adapter behavior.

Only legacy tool and dispose hooks are qualified in this tranche. before/after
and other hook families are rejected during activation, not silently ignored.

## Additional public fixture examples

Separate test-owned fixtures can use these tools; keep the representative source
above unchanged. They use the same execute RPC/context envelope as echo.

```ts
import type { Plugin } from "@opencode-ai/plugin"
import { tool } from "@opencode-ai/plugin"
import { writeFile } from "node:fs/promises"

const fixture: Plugin = async ({ directory }) => ({
  tool: {
    metadata: tool({
      description: "Metadata ordering",
      args: {},
      async execute(_args, context) {
        context.metadata({ title: "early", metadata: { a: 1, shared: "first" } })
        context.metadata({ metadata: { b: 2, shared: "later" } })
        return {
          output: "ok",
          metadata: { c: 3, shared: "final", title: "returned-metadata" },
          title: "final-title",
        }
      },
    }),
    ask: tool({
      description: "Unsupported permission request",
      args: {},
      async execute(_args, context) {
        await context.ask({ permission: "read", patterns: ["*"], always: [], metadata: {} })
        return "must not succeed"
      },
    }),
    wait: tool({
      description: "Cooperative cancellation",
      args: { delay: tool.schema.number().default(10000) },
      async execute(args, context) {
        await writeFile(`${directory}/legacy-execute-started`, "done")
        await new Promise<void>((resolve) => {
          if (context.abort.aborted) return resolve()
          const finish = () => {
            clearTimeout(timer)
            context.abort.removeEventListener("abort", finish)
            resolve()
          }
          const timer = setTimeout(finish, args.delay)
          context.abort.addEventListener("abort", finish, { once: true })
        })
        if (context.abort.aborted) await writeFile(`${directory}/legacy-aborted`, "done")
        return "settled"
      },
    }),
  },
})
export default fixture
```

Metadata result is {content:"ok",metadata:{a:1,b:2,c:3,shared:"final",title:"final-title"}}.
The ask call must return outer CALL_FAILED, never success or permission approval.
A string-result variant that calls metadata first retains those updates.

For wait, use explicit-instance RPC timeoutMs much shorter than delay, or send
reload/dispose after the execute-started marker. Assert TIMEOUT or CALL_CANCELLED
as appropriate, the abort marker, exactly one original reply/no late success,
and awaited disposal before the lifecycle acknowledgment. No real permission,
shell, external network or provider is involved.

## Final public qualification details

An unsupported attachment must be returned in an otherwise valid structured
legacy result, so it specifically exercises the unsupported attachment feature:

```ts
return {
  output: "attachment",
  attachments: [{ type: "file", mime: "text/plain", url: "data:text/plain,hello", filename: "x.txt" }],
}
```

Expect outer CALL_FAILED. A bare attachment array is a malformed result and does
not qualify this particular behavior.

For every lifecycle assertion, establish a new marker transition: remove an
earlier marker in the test-owned temporary directory, or assert a counter
increment, before the next operation. A marker created during reload cannot
qualify later dispose. Keep the frozen representative source unchanged.

Qualify successful global close and EOF as well as rejection paths. With live
legacy hosts/instances and no prior disposal, assert markers absent first, then
close acknowledgment/exit0 (or EOF/exit0) and markers present. Global cleanup
must cover all live legacy contexts. No real credentials or network are needed.
