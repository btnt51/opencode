# Implementation brief v1.1 — M1E

M1E-01 Surface: add optional callable `tool.execute.before` and
`tool.execute.after` to local @opencode-ai/plugin Hooks. Before input
{tool,sessionID,callID}, output {args}; after input adds args, output
{title,output,metadata}. String IDs/title/output, mutable args/metadata records.
Hook-only factories valid. Nonfunction supplied hooks fail activation with
existing OPEN_FAILED/INSTANCE_FAILED and acquired-dispose guarantees. Other
unsupported keys remain rejected. Preserve raw public names.

M1E-02 Before: reject invalid envelope/context, unknown tool, or nonobject/null/
array raw args before hooks. Await hooks in factory-array order, sharing one
{args:originalArgs} container. Raw args precede Zod. Mutating original affects
execution. Replacing output.args affects later hooks only, NOT executor args;
do not validate/adopt detached replacements, including scalars. Ignore returns.
Parse original object once after chain with existing Zod defaults/stripping.
Invalid original prevents executor/after; before may repair schema-invalid args.
This matches old session/tools.ts ignoring trigger's returned before container.

M1E-03 Execution/after: wrap real registered V2 executor boundary, retain actual
registry selection and exactly one executor call, no independent dictionary.
After input args are original raw object with before mutations, WITHOUT parser
defaults/stripping. Normalize successful legacy result with M1d rules. If after
hooks exist initialize {title,output,metadata} from accumulated result; title is
string metadata.title or empty string. Sequential hooks share mutable output;
metadata replacement honored. After EACH hook require string title/output and
nonarray metadata object; nonundefined top-level attachments (including [])
fails. Return {content:output,metadata:{...metadata,title}}. No after hooks:
preserve M1d exactly. Do not claim Session/V2 global hook parity.

M1E-04 Errors/cancel: throwing hook/invalid after output -> sanitized CALL_FAILED;
stop subsequent stages. Executor failure invokes no after hooks. Check invocation
AbortSignal before next stage and after awaited plugin work; a pending cancelled
hook cannot later start executor/another hook. No new hook abort parameter.
Preserve TIMEOUT/CALL_CANCELLED exactly-once, isolation/reuse, cleanup ownership,
all M1c/d bounds. Uncooperative work retains bounded shutdown behavior.

M1E-05 Delivery: implementer owns rust/bridge-host/** and rust/legacy-plugin/**
excluding dependencies; no tests/docs. Tester owns new
rust/e2e/test_m1e_legacy_hooks.py and fixtures/m1e/**. Retain all86 tests unchanged;
bare before remains unsupported. Coordinator provisions ordinary package links,
freezes typed representative fixture before qualification. New/retained suites,
fixture/host/package typechecks, locked offline Rust checks/build, root Bun check,
review required. No new dependencies/providers/secrets. You are not alone;
preserve other edits. Deferred client API (server/Session/auth dependent), built-in
and V2 tool/global hooks, auth/shell/permissions, packaging, embedded/Workerd.
