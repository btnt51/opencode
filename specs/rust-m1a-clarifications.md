# Public fixture and dependency clarification v6

Applies to both v6 briefs and public contract. Stable requirement IDs M1A-01–06. Replaces earlier build-agent prerequisite; remaining CLI/protocol contracts unchanged.

Empty string IDs are valid. In a separate process, `{"id":"","op":"close"}` returns `{"id":"","ok":true,"result":null}` and exits 0 when cleanup succeeds. Blank lines produce no response.

No particular agent is promised for an SDK opened without plugins. agents.list.result.data is Agent.Info[]. To qualify ordering, use public editor.update, which creates an absent agent from defaults. A first transform seeds fixture.agent description:

```ts
await ctx.agent.transform((editor) => {
  editor.update("fixture.agent", (agent) => { agent.description = "seed" })
})
```

Register later transforms appending |first and |second to the current description. Expect seed|first|second; preserve reload, registration-disposal and earlier-snapshot checks. Agent entries have string id/name, optional description, request, mode, hidden and permissions; update supplies defaults. Do not install bundled plugins solely to manufacture a baseline prerequisite.

Promise cleanup is RETURNED from setup; a sibling cleanup property is unsupported. Complete the fixture's existing public registration, then return successful asynchronous cleanup:

```ts
async setup(ctx) {
  await ctx.rpc.register(definition, handlers)
  return async () => {
    await new Promise((resolve) => setTimeout(resolve, 50))
    await writeFile(`${ctx.location.directory}/cleanup-marker`, "promise-cleanup")
  }
}
```

definition/handlers are the public RPC fixture objects and writeFile is from node:fs/promises. Effect cleanup remains Effect.addFinalizer. Close/EOF must await successful cleanup before acknowledgement/exit0. Only errors reported by SDK close imply CLOSE_FAILED; absorbed failures remain unqualified.

Use a temporary absolute workspace in open.directory, and derive marker paths from ctx.location.directory. Arbitrary inherited environment variables, including OPENCODE_M1A_MARKER, are not fixture configuration.

External fixtures need normal Bun-resolvable public dependencies. Provision pinned dependencies in tester-owned fixture package/node_modules or temporary paths; source stays unchanged during each process. Coordinator supplies installed package paths; never inspect production sources. Record test setup. No host-wide effect import override: it could replace an explicitly installed plugin version. Missing fixture dependencies are setup failures; with dependencies installed, Effect open/RPC/EOF must succeed. Arbitrary dependency-version compatibility remains unqualified.
