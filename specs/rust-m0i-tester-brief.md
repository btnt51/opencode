# Public tester brief v1.1 — M0I extraction profile

Task M0I; requirements M0I01–06. Plan first. Public artifacts/CLI only; no production
source/search/introspection/implementation helpers. Allowed public docs: this brief,
M0/M0B schema/tester contracts, M0C tester, M0H tester/clarification and acceptance
docs; public baseline JSON artifacts and coordinator-supplied previous snapshots.

M0I01/02 Pin3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a,version2.0.16,bun@1.4.2.
Inventory schema1,HTTP136endpoints/zero unresolved. Preserve41packages,38commands,
12release targets,30evidence records,pendingM1. Endpoint old fields unchanged:
method/name/path/explicit nullable operation_id/source. Add
operation_identity:{id:string,origin:"explicit"|"group_endpoint",group:string|null}.
126explicit entries: id=nonnull operation_id,origin explicit,group null.
Ten group entries: operation_id null,origin group_endpoint,group server.experimental,
id server.experimental.persistentPty.<suffix>. Exact suffix/method/path:
```
read GET /api/experimental/session/:sessionID/terminal/read
list GET /api/experimental/session/:sessionID/terminal
create POST /api/experimental/session/:sessionID/terminal
shutdown POST /api/experimental/persistent-pty/shutdown
handoff POST /api/experimental/persistent-pty/handoff
get GET /api/experimental/persistent-pty/:ptyID
update PUT /api/experimental/persistent-pty/:ptyID
snapshot GET /api/experimental/persistent-pty/:ptyID/snapshot
remove DELETE /api/experimental/persistent-pty/:ptyID
connectToken POST /api/experimental/persistent-pty/:ptyID/connect-token
```
persistentPty.connect remains explicit. Project list GET /api/project,update PATCH
/api/project/:projectID. Worktree list GET/create POST/remove DELETE /api/worktree,
refresh POST /api/worktree/refresh. Names/explicit IDs project.list/project.update,
worktree.list/create/remove/refresh respectively.

M0I03 Registry954features/136HTTP/4773unresolved,enumeration false;954baseline planned,
954Rust blocked,none qualified. Same feature-ID set as previous public snapshot.
Six stable IDs prefix http:packages/protocol/src/groups/:
project.ts#line-11/#line-22 and worktree.ts#line-22/#line-36/#line-50/#line-64,
respectively list/update and list/create/remove/refresh. Signatures resolved.

M0I04/05 Overlay348sameclaim IDs,314mapped/34unmapped,136linked/818unlinked,
unresolved4773. All136C/136D routes match registry method/path/operation_identity.id,
only parameter notation normalized. Preserve references/relationships/history and
M0F distinction. Historical M0H old counts remain separately documented; current
profile overrides old fixed counts/effective-identity checks only. No qualification
promotions or original scope removal.

M0I06 CLI: bun --no-env-file rust/tools/generate-inventory.ts [--check]; behavior
[--stdout|--check] [--output ABS]; HTTP retains existing contract. Deterministic
JSON+LF, silent/read-only checks; failure empty stdout/concise stderr. Inventory
invalid options1; behavior invalid options2,drift/missing1; failed output preserved.
Offline binary inventory equals independently updated fixture; baseline/help/version/
errors unchanged. Coordinator supplies absolute OPENCODE_BUN/OPENCODE_RUST_BIN,
existing host setting if needed, OPENCODE_RUST_FIXTURE and public previous registry/
evidence snapshots via OPENCODE_M0I_PREVIOUS_REGISTRY/OPENCODE_M0I_PREVIOUS_EVIDENCE.

Own ONLY rust/e2e/test_m0i_extraction.py,affected test_cli_inventory.py,
test_m0h_evidence.py,narrow test_m0b_baseline.py and fixtures/inventory.json.
Build fixture independently from public expectations. You are not alone; preserve
others. AST/syntax only; coordinator runs tests from rust/:
PYTHONPATH=e2e python3 -m unittest -v test_m0i_extraction test_cli_inventory test_m0h_evidence
Coordinator handles builds/generator/source-invariance/canonical checks. No models.

## Endpoint versus route identity clarification — v1.0

operation_identity is added to inventory endpoints and their serialized registry
signatures. baseline.http.json remains byte-identical; evidence claim route objects
retain {method,path,operation_id}. Compare their existing operation_id to the
registry signature operation_identity.id. No new field is required on route objects.

## CLI error clarification — v1.0

The inventory generator (generate-inventory.ts) uses exit1 for invalid options.
The behavior generator uses exit2 for invalid options, exit1 for drift/missing
check output. Native opencode-rust CLI argument errors remain exit2, empty stdout
and one error: stderr line, as in its original public contract. No CLI change.

## Canonical serialization — v1.1 amendment

All v1.0 requirements remain. M0I02/06: sort all136 endpoints ascending by
(path,method,name,source.path,source.line), string components direct lexical
without locale rules and line numeric. Endpoint key order: method,name,path,
operation_id,operation_identity,source. Identity keys: id,origin,group; source
keys: path,line. Preserve surrounding document order,two-spaceJSON,one finalLF.
Construct independent fixture from public expectations, placing six resolved
routes in sorted positions. Exact-byte native CLI comparison remains required;
do not substitute parsed equivalence or copy generated output into fixture.
