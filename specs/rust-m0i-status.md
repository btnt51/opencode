# M0I immutable HTTP extraction — current profile

Accepted2026-11-09 for M0I01–06, pinned extraction profile only.
Final evidence review CLEAR; all findings resolved.

Independent public suite21/21PASS490.076s, including M0I, exact-byte CLI, M0H
and four retained M0B generator regressions. Fresh offline Cargo build and all36
Rust tests pass. Focused strict types/lint, inventory/behavior/HTTP checks and
canonical Bun check35/35 pass. Source hashes remain stable/current across runs.

Evidence under rust/target/qualification: m0i-independent-final-r2.log/.exit.json,
m0i-fresh-build-r1.log/.exit.json, m0i-static-final-r1.log/.exit.json and
m0i-native-inventory-r1.proof.json. Final bindings: m0i-qualification-final-r1.json. The fresh immutable CLI candidate has SHA256
a903a6edaf006fbbb55cb7f759020b1aedd132ff5afc79661d9876df0d824c00;
its inventory output matches current artifact bytes with PATH excluding Bun/Git.
The initial independent launch failed before tests due missing root-supplied
OPENCODE_BRIDGE_HOST; its failure is retained, not accepted.
Paired [implementation](rust-m0i-implementation-brief.md) and
[public tester](rust-m0i-tester-brief.md) briefs define M0I01–06.

This profile fixes declaration extraction from immutable Git baseline
3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a. Six project/worktree paths now
resolve same-file string constants/templates. Ten persistent PTY operations have
an additive effective identity grounded in their group and pinned OpenAPI tuples.
Explicit-only operation_id remains unchanged, including null; operation_identity
records explicit versus group_endpoint provenance. No application API changes.

Inventory:136 endpoints,zero unresolved,126explicit/10group identities.
All954 feature IDs are preserved, including the six historical placeholder IDs.
Their paths/signatures are corrected. Registry unresolved4773 comprises4770
scenario/semantic placeholders plus3 parameterized-return boundaries; enumeration
remains incomplete, all954 baseline statuses planned and Rust statuses blocked.

The348 evidence claim identities and previous references/history remain. Current
mapping totals are314mapped/34unmapped,136linked/818unlinked. All136 C and136 D
route claims now match method/path/effective identity exactly, normalizing only
parameter notation. The pinned HTTP reconciliation artifact is byte-identical.
This is extraction/linkage, not new runtime qualification or automatic promotion.

Historical M0H acceptance at e20305a8ac remains954/4779 and282/66/120/834;
its original status, reports and artifact bindings are preserved. Historical M0F
v1.2 and current v1.3 remain distinct. M0D raw-report availability limitation also
remains. This current profile supersedes only numerical assertions and effective
identity matching for the regenerated current artifacts.

Full M0/M2/M3 and existing-plugin compatibility obligations remain open. Remaining
M0 includes provider/media/CLI/platform inventory, broader transport/consumer and
Session profiles, data, security/fork features and measured performance/delivery.
