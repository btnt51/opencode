# M0E immutable Session admission — public tester brief v1.1

Requirements M0E01–07, normative [public contract v1.1](rust-m0e-public-contract.md).
Stable requirement map: M0E01 provenance; M0E02 benchmark baseline selection;
M0E03 genuine corpus execution; M0E04 immutable ten-case/34-clause corpus;
M0E05 honest comparison; M0E06 CLI/report/atomicity/cleanup;
M0E07 bounded qualification claim. All34 baseline clauses must execute;
only the14 explicitly unsupported Rust clauses are predeclared blocked.

Plan first. Receive only this brief/contract and public operation details, never
production/implementation findings. No source inspection/introspection/SQL or
constructing source mutations. Coordinator supplies opaque rejected baselines.

Expected public behavior: clean pin runs genuine Session corpus; dirty production/
config, extra runtime and escaped workspace imports reject before admissions or
measurements. Separate pinned root permits benchmark despite target source edits.
Supported Rust differences fail; unsupported clauses block, never count as pass.
Graceful/SIGKILL after acknowledged admission preserves pending inputs. Reports
expose raw public requests/replies, genuine provenance and cleanup, not counts
masquerading as behavioral proof. Full M0 remains open.

Test exact CLI distinctions: syntax exit2/no stdout/output preservation; missing
absolute inputs, identity/resolution or bootstrap preflight exit1/no stdout/output
preservation; executed failures/blocked/case errors emit reports and atomic
requested output; publication failure exit1/no stdout/preserve old output.
Every report has verified non-null provenance. Rust-only import probe creates no
baseline Session admissions. Aborted executable clauses fail with explicit reason
and null absent observations; retain completed observations. Global cleanup
failure fails run without rewriting case results.

Own ONLY rust/e2e/test_m0e_corpus.py, rust/e2e/fixtures/m0e/** and necessary
--baseline-root invocation adaptation in rust/e2e/test_m0b_baseline.py. Preserve
all retained assertions and other work. Coordinator supplies absolute
OPENCODE_BUN/OPENCODE_RUST_BIN/OPENCODE_BRIDGE_HOST/OPENCODE_BASELINE_ROOT and
opaque OPENCODE_M0E_DIRTY_ROOT/OPENCODE_M0E_EXTRA_ROOT/OPENCODE_M0E_ESCAPE_ROOT.
Missing required inputs fail setup; never skip mandatory coverage. Do not inspect
these roots' source; their expected rejection categories are public contract.

Existing benchmark adds optional absolute --baseline-root, strict default retained;
all prior fields/lanes preserved, new baseline_tree_sha:string and
baseline_root_explicit:boolean under environment. Validate full ten-case matrix,
exact case/clause mapping/status/aggregation, provenance/schema, actual execution,
preflight categories, failed assertion reports, normalization, atomicity and
owned process/stream/temp cleanup. No real provider/user profiles/external calls.

After root execution routing, from rust/:
python3 -m unittest discover -s e2e -p test_m0e_corpus.py
Also retained M0B operations from rust/ with existing dependencies. No build,
installation or repository-root test runs. Report actual command/artifact identity,
exit/count/duration and sanitized public failures without private tracebacks.
