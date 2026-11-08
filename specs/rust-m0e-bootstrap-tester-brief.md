# M0E bootstrap correction — public tester addendum v1.2

Same normative public contract v1.1 and public tester brief v1.1.
Affected M0E01/03/06, no flags/fields/endpoints/acceptance changes. Plan first.
Own only existing authorized M0E tests/fixtures and limited M0B invocation change.
No production reads, introspection or source mutations; opaque variants supplied.

M0E01: Usable clean pinned baseline reaches readiness and returns genuine non-null
verified provenance. Escaped-import variant rejects before Session admissions:
BASELINE_IMPORT_ESCAPE, exit1, empty stdout, unchanged existing output.
M0E03: Baseline C01 executes real create, first admission, replacement retry and
pending reads. Both clauses pass: first text remains first; both acknowledgements
identify original ID and inbox contains one entry. Rust-only verifies baseline
without baseline Session admissions.
M0E06: Initial readiness failure yields BOOTSTRAP_FAILED/exit1/empty stdout and
preserved output. Identity errors retain categories; failed preflight publishes
no verified report. Successful baseline C01 exits0 with both clauses passed and
all ordinary cleanup flags true. Report/atomicity/deadline/sanitization unchanged.

Use documented run-session-corpus.ts CLI and supplied absolute artifacts. From
rust/: python3 -m unittest discover -s e2e -p test_m0e_corpus.py; preserve retained
M0B coverage. Return sanitized public observations. No implementation mechanism
is part of this brief. Full M0/M2/migration remains open.
