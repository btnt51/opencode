# Implementation brief v1 Bun check

Deliverable: root `bun run check` succeeds without application/public API changes or weaker validation.

- BUN-01: canonical root check passes with existing lint/strictness.
- BUN-02: notification and command fixtures preserve string values using valid branded identifiers.
- BUN-03: typed network policy/socket fixtures retain all broker/policy assertions.
- BUN-04: configuration replacement tests use the same configuration state as the sandbox and preserve frozen policy behavior.
- BUN-05: tool fixtures provide declared service dependencies with unchanged outputs, permissions and errors.
- BUN-06: preserve unrelated Rust/migration work, dependencies and configuration.

All 18 reported diagnostics are in eight Core test files: unbranded path/skill IDs, widened nonempty port arrays, implicit socket callback this, unavailable Config.Test, and missing Sandbox.Service in tool-node fixtures. No production paths are authorized.

Tester exclusively owns existing dedicated test paths packages/core/test/{notification.test.ts,plugin/command.test.ts,sandbox-network.test.ts,sandbox.test.ts,tool-search.test.ts,tool-shell.test.ts,tool-webfetch.test.ts,tool-websearch.test.ts}. Coordinator saves briefs only; no test edits by coordinator/implementer. Test helpers may be read but not modified without revised briefs. No new tests just for typing.

Relevant exports: AbsolutePath.make, Skill.ID.make, Sandbox.node, SandboxNetwork.Policy, Config.testLayer/Service/Test and existing Effect/node builders. Config.testLayer supplies both tags sharing one state; retain the test-control tag in the constructed graph.

Do not remove/change assertions, add skips/any/suppressions, weaken production types or change dependencies. Run package typecheck, all eight affected files through Core test wrapper, then canonical root check. Full Core suite if feasible; report actual failures and platform restrictions accurately. Genuine production defects require revised briefs before editing. Independently review final diff against both briefs.
