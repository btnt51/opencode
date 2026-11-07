# Public tester brief v1 Bun check

Restore check compatibility of existing Core tests with unchanged observed behavior. Return test plan before editing.

- BUN-01: root bun run check passes without weaker validation.
- BUN-02: identifier values remain unchanged, constructed through exported branded constructors.
- BUN-03: network policy/broker expectations remain unchanged with typed fixtures.
- BUN-04: replacing configuration after sandbox creation leaves effective sandbox policy frozen.
- BUN-05: search/shell/webfetch/websearch outputs, permission checks and errors remain unchanged with complete service provisioning.
- BUN-06: preserve unrelated files/work.

Read only owned tests and existing test helpers/fixtures. No production file reads/search, function introspection or debuggers. Retain all existing cases/assertions; no skips, any, suppression comments, weaker compiler settings, dependency changes or new tests solely for typing.

Own writes only these existing files under packages/core/test/: notification.test.ts, plugin/command.test.ts, sandbox-network.test.ts, sandbox.test.ts, tool-search.test.ts, tool-shell.test.ts, tool-webfetch.test.ts, tool-websearch.test.ts. Others share workspace: do not edit/revert their files.

Public APIs:

- AbsolutePath from @opencode/core/schema: .make(string), retain /tmp/project.
- Skill from @opencode/schema/skill: Skill.ID.make(string), retain testing.
- SandboxNetwork from @opencode/core/sandbox/network: Policy.allow readonly rules with host, nonempty readonly ports (1..65535), optional includeSubdomains/private. BrokerOptions.connect(host,port,family) returns Promise<net.Socket>.
- Sandbox from @opencode/core/sandbox: Service and node support dependency provisioning.
- Config from @opencode/core/config: testLayer(entries) provides Config.Service and Config.Test sharing test state. Config.Test.setEntries(entries) replaces entries for subsequent reads.
- Existing public Effect/node builder imports may compose services.

Behavior examples: GITHUB.COM:443 matches github.com. rule; github.com:80 does not. Denied broker endpoints perform no DNS lookup. Changing enabled configuration to disabled after sandbox creation leaves sandbox enabled and outside reads denied. Preserve loopback, metadata/private addresses, IDN and permission boundary cases.

Bun is /home/btnt51/.bun/bin/bun if PATH lacks it; dependencies installed. From packages/core run bun run typecheck, then bun run test with the eight owned paths relative to package directory. Coordinator runs root bun run check. Never run tests from root. Full Core wrapper suite may follow. Capture raw diagnostics; report concise public failing cases without private implementation snippets/tracebacks. Report unavailable filesystem/process/socket facilities; no skips, system installation or permission broadening by tester. Request coordinator action for environment blockers.
