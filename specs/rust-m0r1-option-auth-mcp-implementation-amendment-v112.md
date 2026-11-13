# IMPLEMENTATION BRIEF — M0.29.c v1.1.2 — concrete preparation decisions

Approve typed runtime bindings rather than invented credential IDs. A complete binding recipe is a frozen input; its generated value is not a preparation gap.

Binding schema example:
{"name":"U.A_ID","type":"credential_id","producer_operation":"U.seed-A","readback_operation":"U.read-after-A","selector":{"integration_id":"owned-auth","type":"credential","method":"key","label":"Owned A","membership":"sole-new-id"},"constraints":["nonempty","distinct-from-existing","stable-after-binding"]}

An argv template may contain {"binding":"U.A_ID"} only where the contract permits a credential ID. Capture records retain the actual source observation and fully resolved argv. Missing/ambiguous readback fails setup; do not select the first connection.

Selected-auth recipe: use Public HTTP operations and Account fixtures and exact projection in specs/rust-m0r1-auth-residual-test-operation.md and the companion tester brief. For each independent U/V/private dataset:

1. Freeze isolated configuration/state roots and synthetic service password before launch. All HTTP uses Basic authentication and encoded location[directory].
2. Activate the declared plugin; verify integration IDs and required method types.
3. POST /api/integration/owned-auth/connect/key {"key":"owned-key-a","label":"Owned A"} →204; read integration and bind A.
4. Seed B analogously; bind its sole new ID.
5. Seed owned-other with label Other Account; bind sentinel.
6. Activate A through POST /api/credential/A_ID/activate →204. Freeze canonical account state from readback, checked against independently declared identities, fields and order.
7. Reset each row through a fresh isolated dataset/recipe, not copying private credential storage. For standalone, seed the same owned dataset, stop the seed service, then launch the genuine private operation.

Distinguish valid explicit-server OPENCODE_PASSWORD from deliberately wrong-password overlay; preserve declared OPENCODE_SERVER_PASSWORD state.

Qualified plugin files contain fixed paths/ports. Freeze necessary literal path/port transformations with original hashes, replacement rules/counts and resulting hashes. Derived fixtures do not claim unchanged-byte qualification. Prevent cross-profile listener collisions.

MCP OAuth recipe: use specs/rust-m0r1-mcp-auth-tester-brief.md and logout companion. Freeze disabled remote configuration, static client ID and owned metadata/authorize/token endpoints. Resolve integrationID from /api/mcp; credential ID from sole new OAuth connection after genuine authorization. Logout setup requires that bound credential. Preserve config; independently stop services/endpoints/callback listeners. No credential-file access.

Reuse: curate exact auth report F01 /cases/38/steps/0, F06 /cases/43/steps/0, F08 /cases/45/steps/0, F09 /cases/46/steps/0 plus marker/account observations. Bind accepted qualification, report-member hash, actual original environment/argv and narrowly eligible row. MCP omitted-name sources: CLI qualification /capture_observation/cases/41 and /42. Other reuse requires its own exact join; otherwise execute.

Root normative source independently freezes recipes, symbol types/selectors, literal constraints, reset requirements and eligible reuse purposes. Generic purpose-bound-state prose is insufficient: every row references concrete preparation predicates. New CLI outputs remain capture_required. Scope21/65/80 unchanged; no runtime acceptance.
