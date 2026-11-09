# NI HTTP qualification — public tester brief v1.0

Requirements NI01/02/06/08; public NIv1.4 and inherited M2B contracts. Plan first.
Own ONLY rust/e2e/test_native_instructions_http.py and fixtures/native-instructions-http/**.
Independent harness: no production/private-helper/SQL reads, no other test imports.
You are not alone; preserve others' edits. Syntax/AST during authoring; root runs runtime.

Root supplies OPENCODE_RUST_BIN, OPENCODE_BUN, OPENCODE_BRIDGE_HOST,
OPENCODE_NI_ARTIFACTS=existing owned output directory. Launch:
BIN serve --db ABS_DB --directory ABS_PROJECT --base-url http://127.0.0.1:PORT/v1
--model fixture-model --bun ABS_BUN --host ABS_HOST --timeout-ms 60000
--tool-policy none --max-steps 4 --step-accounting logical --instructions v2
--instruction-config ABS_CONFIG --restart-recovery managed --port 0
Own HOME/XDG/config/project. Synthetic OPENCODE_RUST_HTTP_TOKEN matches
[A-Za-z0-9_-]{32,128}. Read READY m2b/2 URL; Bearer TOKEN authentication. M3C public contract overrides
older M2B examples: SSE connected also carries protocol m2b/2.

POST /experimental/m2/command Content-Type application/json with raw text:
{"id":"put-1","op":"session.instructions.entry.put","sessionID":"s","key":"test","value":null}
Create s via session.create first. Put/remove result:null; list result:orderedarray.
Native successHTTP200, not baseline204. Valid-command errors preserve IDs perM2B;
adapter/malformed-body errors id:null. Invalid400/unknown404/oversized413. Compare
raw overflow/malformed number outcome/state with documented boundary, ask if ambiguous.

About12 parameterized semantic cases: lonehigh/low, validpair, literal\ud800,
nested strings/propertynames; entry-name validation separately. Raw -0→0,
9007199254740993→9007199254740992,1e400 rejected, malformed numbers rejected.
Normalized compactvalue262144accepted/262145rejected using BOTH string and keygrowth;
rejection preserves priorvalue. Isolate large entries from execution cases.

GET /experimental/m2/events liveSSE; consume connected first. Parse event:NAME and
JSON data. session.prompt {sessionID,itemID,text,resume:true}; session.resume joins.
Observe initial hashdelta/no text, then small changedvalue exact lossless update
text/hash/revision and matching session.history; unchanged adds nothing.
Entries/SSE/history preserveUTF16; actual provider wire follows NIv1.4 normalization.
Retain request/response/SSE bytes and order, report reader errors, close/reap all
owned sockets/threads/processes. Use deterministic loopback Chat Completions provider.

Public baseline matrix already executed; use supplied JSON observations, not source.
Root run from rust: PYTHONPATH=e2e python3 -m unittest test_native_instructions_http.
