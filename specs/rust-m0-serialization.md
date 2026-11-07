# M0 contract addendum v3.1

UTF-8 JSON, indent 2, LF, exactly one final LF. Root keys: schema_version, baseline, packages, http, cli, release_targets, evidence, pending_m1. Nested keys follow v3 brief order. Scripts sorted by key; exports retain original JSON key order. Missing scripts become {}, exports null. Strings compare lexicographically without locale rules.

Arrays: packages by path; endpoints by path/method/name/source.path/source.line; unresolved by source.path/source.line/reason; commands unique literal Spec.make names sorted; release targets by os/arch/abi-or-empty/avx2 (false before null); evidence by category/path.

Sources are relative Git paths with slash, 1-based baseline blob lines. HTTP source starts at HttpApiEndpoint.method; cli.source is const Root = Spec.make. Evidence blob is original Git blob object ID.

HTTP method uppercase; literal path retained with colon params. operation_id comes from endpoint-owned OpenApi.annotations identifier, not schema identifier or fallback name. Nonliteral endpoint becomes unresolved {source,reason:"non_literal_endpoint"}; ambiguous annotation becomes unresolved reason "unresolved_operation_identifier", never a false null operation_id. Missing annotation is null. Malformed required manifests/CLI/targets/evidence are errors.

pending_m1 strings in order: unchanged_promise_effect_plugins; synchronous_transform_order_snapshots_reload; registration_disposal_scope_cleanup; callback_reentry; aisdk_object_handles_stream_cancel; host_failure_instance_lifetime; legacy_opencode_ai_plugin_adapters.

Coordinator fixture derives independently from pinned Git blobs before implementer output is used. Tester receives fixture/public contract only. Completeness is coordinator/reviewer responsibility.

Extraction selection: package manifests are exactly direct matches of root workspaces.packages globs (or workspaces array). HTTP declarations are all tracked TypeScript files under packages/protocol/src/groups. CLI source is packages/cli/src/commands/commands.ts. Targets are allTargets literal in packages/cli/script/build.ts.

Evidence is this fixed baseline file allowlist, sorted by category/path:

- session: packages/core/src/session.ts; packages/core/src/session/inbox.ts; packages/core/src/session/execution.ts; packages/core/src/session/execution/restart.ts; packages/core/src/session/instructions.ts; packages/core/src/session/instruction-state.ts; packages/core/src/session/instruction-entry.ts; packages/core/src/instructions/index.ts.
- storage: packages/core/src/database/migration.ts; packages/core/src/database/migration.gen.ts; packages/core/src/database/schema.gen.ts; packages/core/src/session/sql.ts.
- plugin: packages/plugin/package.json; packages/plugin/src/promise/plugin.ts; packages/plugin/src/effect/plugin.ts; packages/plugin/src/host.ts; packages/plugin/src/tui/index.ts; packages/sdk/package.json.
- security: packages/core/src/sandbox.ts; packages/core/src/sandbox/network.ts; packages/core/src/notification.ts; packages/core/src/plugin/command.ts; packages/core/test/sandbox.test.ts; packages/core/test/sandbox-network.test.ts; packages/core/test/notification.test.ts; packages/core/test/plugin/command.test.ts.
- checks: AGENTS.md; README_RU.md; package.json; packages/core/script/test.ts.

This artifact inventories declarations and evidence, not every behavioral requirement, nested CLI semantics or benchmark. Remaining M0 work stays explicit.
