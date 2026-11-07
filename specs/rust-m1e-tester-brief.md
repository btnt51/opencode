# Public tester brief v1.1 — M1E

Fresh context. Read only this brief, public M1c/M1d contracts and assigned tests.
Own rust/e2e/test_m1e_legacy_hooks.py and fixtures/m1e/**. Return plan FIRST.
No production/dependency inspection, network, models or secrets. Not alone;
preserve all existing edits.

M1E-01 Imports: `import type { Plugin } from "@opencode-ai/plugin"` and
`import { tool } from "@opencode-ai/plugin/tool"`. Async factories support tool,
dispose, optional tool.execute.before and tool.execute.after. Hook-only valid.
Before receives {tool,sessionID,callID}, mutable {args}; after input adds args,
mutable output {title,output,metadata}. String IDs/title/output, args/metadata
records. Promise<void> hooks; returns ignored. Nonfunction supplied hooks fail
activation. Bare before remains unsupported.

M1E-02 Sequential factory order across all plugins. Initial args raw object before
Zod; shared output container. In-place original mutations affect execution;
replacing output.args affects later before hooks ONLY. Detached replacements,
even scalars, are not validated/adopted. Example original {text:"x"}: A sets
args.text="xA", then output.args={text:"replacement"}; B sees replacement and
changes it. Executor/after input still see xA. Zod validates original after
chain, applying defaults/stripping only for executor. After input keeps unknown
fields and lacks defaults unless hooks added them. Invalid original prevents
execution/after; hooks may repair schema-invalid object. Null/array/scalar raw
args, unknown tool, invalid envelope/context invoke no hooks.

M1E-03 Executor once, then after hooks only on success in factory order. Initial
output normalized content/metadata; title string metadata.title or "". Shared
mutation/metadata replacement honored. Final {content:output,metadata:{...metadata,
title}}; title wins. After EACH hook title/output strings, metadata nonarray
object. Nonundefined top-level attachments, including [], causes CALL_FAILED.
No-after M1d unchanged. Example echo x, A-after appends1, B appends2/title done:
{content:"x12",metadata:{title:"done"}}.

M1E-04 Hook throw/invalid original args/malformed after output -> sanitized
CALL_FAILED without sentinel/stack. Before failure prevents executor/later hooks;
executor failure prevents after; after failure prevents later hooks. Timeout or
targeted reload/dispose yields exactly one TIMEOUT/CALL_CANCELLED. When pending
hook finishes, cancellation prevents later stages. Preserve isolation/reuse,
fresh reload registrations, awaited dispose. Fresh marker transitions required.
No new hook abort argument.

M1E-05 JSONL CLI: opencode-rust bridge --bun ABS_BUN --host ABS_HOST.
Open {id:1,op:"instance.open",mode:"legacy",directory:"/ABS/TEMP",
plugins:["/ABS/A.ts"]} -> result.instance. Default host op:"open",mode:"legacy";
missing mode INVALID_REQUEST. rpc.call with rpcID:"opencode.bridge.legacyTools",
method:"execute", input:{name:"echo",args:{text:"x"},context:{sessionID:"s",
messageID:"m",agent:"a",callID:"c"}}; explicit adds instance handle, default omits.
Activation errors OPEN_FAILED/INSTANCE_FAILED. Coordinator supplies normal package
resolution/runtime ready. Freeze typed fixture before qualification. From rust/:
PYTHONPATH=e2e python3 -m unittest test_m1e_legacy_hooks with supplied
OPENCODE_RUST_BIN/OPENCODE_BUN/OPENCODE_BRIDGE_HOST. Retain86 tests. Cover both modes,
ordering/replacement/parsing/errors/cancellation/lifecycle. Client/Session/global
hooks deferred.
