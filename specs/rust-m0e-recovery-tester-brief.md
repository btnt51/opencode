# M0E recovery public tester brief v1.4

M0E01–07; normative specs/rust-m0e-public-contract.md v1.1 unchanged; read it.
Plan before writes. No production reads/introspection/SQL/source mutations.
Public CLI: bun --no-env-file rust/tools/run-session-corpus.ts --describe;
run with --target baseline|rust|compare --baseline-root ABS --bun ABS,
optional --rust-bin ABS --host ABS --case ID --output ABS per normative rules.

M0E01 clean baseline yields verified non-null canonical provenance; opaque dirty/
extra/escape variants reject before admission with exact categories. Missing/
unusable inputs/readiness failure publish no report and preserve old output.
M0E02 benchmark optional absolute --baseline-root, strict default and prior four
lanes/options/exits/fields retained; added environment.baseline_tree_sha:string,
baseline_root_explicit:boolean, separate target artifact identity.
M0E03–05 baseline executes all10cases34clauses; Rust20execute/14blocked:
C02metadata,C03all5,C04synthetic,C05both,C10all5. SIGKILL-unavailable platforms
may additionally block only C09.sigkill. Supported mismatches fail honestly.
Validate exact normative IDs/values: C01 first text/identity; C02 originals;
C03 synthetic originals; C04/C05 conflict preserving first; C06 A/B/C order,
middlecancel/repeat/missing noops; C07 omitted steer/explicitqueue/order/invisible;
C08 requeue sameID/text/order; C09 bothdurabilitymodes/invisible; C10 enqueue,
increasing integer sequences/single sync/exclusive cursor/stable reopen.
M0E06 describe without artifacts. Syntax exit2; preflight/publication exit1 no
stdout; executed reports exit0pass/1fail/3blocked. Stdout exactly one JSON plus
newline; atomic output same bytes. Genuine ordered raw operations, observations,
null blocked sides/allclauses/failureprecedence/exactcounts. Rust-only has no
baseline admissions. Case errors retain completed evidence, mark failed/unexecuted
clauses and continue cases. Cleanup ordinary alltrue; cleanup failure changes run
without rewriting case counts. M0E07 explicit partial admission/open wider scope.

Own only rust/e2e/test_m0e_corpus.py, fixtures/m0e/** and necessary baseline-root
invocation adaptation in rust/e2e/test_m0b_baseline.py; preserve retained asserts.
Persist fixtures/evidence on disk. Coordinator provides absolute OPENCODE_BUN,
OPENCODE_RUST_BIN, OPENCODE_BRIDGE_HOST, OPENCODE_BASELINE_ROOT and opaque
OPENCODE_M0E_DIRTY_ROOT/EXTRA_ROOT/ESCAPE_ROOT. Missing required inputs fail
setup, never skip mandatory checks. No installs/builds/external/provider calls.
From continuation rust/: python3 -m unittest discover -s e2e -p test_m0e_corpus.py;
retained test_m0b_baseline.py similarly. Root coordinates execution. Report
sanitized public results, exact command/artifact identity/count/duration.
