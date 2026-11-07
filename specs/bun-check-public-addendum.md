# Public API addendum v1.1 Bun check

Applies to both v1 briefs; BUN-01–06 and ownership unchanged.

For existing tool-registration fixture nodes, import Sandbox from @opencode/core/sandbox. Add Sandbox.node to each consuming node's deps array: both search nodes, shell, webfetch, websearch. Retain existing dependencies/replacements. Adding a separate graph root does not declare the consuming node's dependencies.

For sandbox.test.ts, expose Config.Test as a graph root and reuse its provider for Config.Service. Public composition, using existing test-owned names:

```ts
import { makeLocationNode } from "@opencode/util/effect/app-node"

const layer = (sandbox: Info["sandbox"]) => {
  const config = makeLocationNode({
    service: Config.Test,
    layer: Config.testLayer([
      new Document({ type: "document", info: new Info({ sandbox }) }),
    ]),
    deps: [],
  })
  return AppNodeBuilder.build(
    LayerNode.group([Sandbox.node, Location.node, config]),
    [Location.node.replace(tempLocationLayer), Config.node.replace(config)],
  )
}
```

Config.testLayer exports Config.Service and Config.Test sharing state. A graph root exposes provider outputs; dependencies alone do not expose them to callers. Sharing the provider ensures Config.Test.setEntries controls the configuration used to create the sandbox.

The existing it.live case can yield Sandbox.Service and Config.Test, retaining its replacement and assertions, then provide layer(true). No helper-file changes or extra mocks are needed. Keep edits within eight authorized tests and run the original checks.

## Public runtime composition addendum v1.2

Both briefs and the eight-file ownership remain unchanged. In tool-webfetch.test.ts and tool-websearch.test.ts, import Location from @opencode/core/location and tempLocationLayer from ./fixture/location. Add Location.node.replace(tempLocationLayer) to each existing builder replacement list. Preserve HTTP, search, permissions and forms fixtures; use the real scoped temporary Location.

Search fixtures may choose an installed real executable through the public binary provider:

```ts
import { RipgrepBinary } from "@opencode/core/ripgrep/binary"

const executable = Bun.which("rg")
if (!executable) throw new Error("Search tests require an installed rg executable")

// Add to the existing builder's replacements.
RipgrepBinary.node.replace(
  Layer.succeed(
    RipgrepBinary.Service,
    RipgrepBinary.Service.of({ filepath: Effect.succeed(executable) }),
  ),
)
```

Retain real searches and all assertions. Do not use canned results, disable the HTTP guard or allow downloads. Execute with the installed binary directory on PATH; coordinator supplies the environment. Keep the v1.1 sandbox fixture and snapshot assertions.

Coordinator handles Unix/loopback listener permission reruns. Preserve existing skip status. For the current correction round, tester edits/typechecks only; coordinator executes runtime tests outside the restrictive socket sandbox, captures logs and forwards sanitized public results. Tester receives no private raw runtime diagnostics.
