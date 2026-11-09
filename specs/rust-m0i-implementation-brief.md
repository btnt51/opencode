# Implementation brief v1.1 — M0I immutable HTTP extraction

Task M0I; requirements M0I01–06 extend M0-R1/R2/R8. Preserve full migration/plugin scope.

M0I01 Extract exclusively from Git3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a.
No app imports/network/credentials/runtime qualification. Resolve six same-file
constant/template paths and ten effective identities. Unsupported/ambiguous syntax
remains explicit unresolved; no name-similarity inference.

M0I02 Keep endpoint fields and explicit-only operation_id (null if no annotation).
Add operation_identity:{id:string,origin:"explicit"|"group_endpoint",group:string|null}.
Explicit: id=operation_id,origin explicit,group null. Ten persistentPty endpoints:
group server.experimental,origin group_endpoint,id server.experimental.<endpoint-name>.
Explicit persistentPty.connect wins. Ground fallback in immutable groups and
pinned OpenAPI tuples; lock pins Effect4.0.0-rc.112. Installed source alone is
insufficient. Resolve project list /api/project,update /api/project/:projectID;
worktree list/create/remove /api/worktree,refresh /api/worktree/refresh.
Keep methods/names/explicit IDs/source positions. Inventory136endpoints,0unresolved,
126explicit/10group identities; other inventory sections unchanged.

M0I03 Preserve all954 feature IDs, including historic placeholders:
http:packages/protocol/src/groups/project.ts#line-11 and #line-22;
http:packages/protocol/src/groups/worktree.ts#line-22,#line-36,#line-50,#line-64.
Correct their paths/signatures without changing IDs; existing130HTTP IDs unchanged.
HTTP signatures contain corrected endpoints. Update inventory byte-identity binding
without weakening pinned-input checks. Registry954features/136HTTP/4773unresolved:
4770generic semantic/scenario placeholders+3parameterized-return; enumeration false,
954baseline planned/954Rust blocked, no promotions.

M0I04 Preserve348claim identities and all prior contract/report/outcome/history.
Match all136C and136D route claims by method/path/effective identity, normalizing
only :parameter/{parameter}. Add32mapped claims/16linked features. Current314mapped,
34unmapped,136linked,818unlinked; registry unresolved4773. Other mappings/gaps stay.

M0I05 This current profile supersedes prior numerical assertions only for current
artifacts. Historical M0H954/4779 and282/66/120/834 remain accepted historical
results. Never rewrite retained reports/old accepted status. Ledger records
transition, stable IDs, identity provenance/checks/remaining original scope.
Full M0/M2/M3 open. Coordinator owns historical/current profile documentation.

M0I06 Preserve generator CLI/error/atomicity and deterministicJSON+LF. Regenerate
artifacts; HTTP reconciliation byte-identical. Root runs generator checks, focused
independent regressions, strict tools check, fresh offline Cargo build/test/CLI,
canonical Bun check/review. Never overwrite accepted binary candidates.

Own ONLY rust/tools/generate-inventory.ts,generate-behavior.ts;
rust/baseline.inventory.json,baseline.behavior.json,baseline.evidence.json;
narrow relevant rust/README.md and specs/rust-m0-closure-ledger.md in continuation.
Tester owns tests/fixtures; coordinator briefs/profile docs. You are not alone;
preserve others. No native/app/Protocol/client changes or new framework.
Author may run necessary static generators, syntax/type checks; root alone runs
application runtime/blackbox suites. Report paths/hashes/counts and actual commands.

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
