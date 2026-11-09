# M3B DATE-HINT — public tester brief v1.0

DATE01–04, M3B retry semantics unchanged. Plan FIRST; root runs runtime.
Own ONLY test_retry_after_numeric_precedence_and_date_hints in
rust/e2e/test_m3b_retry.py and necessary opt-in timing support for it. No production/
private-state/SQL access or unrelated edits; preserve other writers.

Keep all existing numeric cases and date interrupt/terminal assertions. HTTP-date
is an absolute UTC target, not a fresh8s delay at receipt. Keep exactheader and
parsed targetepoch milliseconds D; wall+monotonic generation, commanddispatch/
response, provider-responseemission and matchingretry-eventreceipt observations;
Session/item/commandIDs, providercount, fullretryevent delay/at, cleanup.

Labels must be true: commandsend≠providerheadersend; queueconsumption≠originalreceipt.
Instrumentation opt-in only, othercasesunchanged. Let L be wall lowerbound BEFORE
providerresponse emission; U wallupperbound immediately AFTERreceiving matching
retryevent. In milliseconds:
lower = ceil(max(1600, clamp(D-ceil(U),0,900000)))
upper = ceil(max(2400, clamp(D-floor(L),0,900000)))
Require lower<=delay<=upper and D-ceil(U)>2400 to prove date dominates jitter.
No arbitrarytolerance/lowered7000. Preservepublic at deadline as evidence; do not
assume at-delay is parsinginstant. Precondition failure reports fixturetiming;
discrepantdelay withvalidprofile is applicationfailure forrootclassification.

Currentfullfrozen4fffailed withdelay6977<7000 andlackstimestamps. Unchanged
isolatedrepetitionPASS8.314s; causeunclassified, no concurrencyinference.
Root supplies OPENCODE_RUST_BIN=/home/btnt51/ai/opencode/rust/target/compat/release/opencode-rust,
OPENCODE_BUN=/home/btnt51/.bun/bin/bun, OPENCODE_BRIDGE_HOST=continuation/rust/bridge-host/main.ts,
and optionalexisting OPENCODE_DATE_ARTIFACTS. Case CLI/protocol in publicM3B/M2A docs.
Record artifacts evenfailure; preserveoriginalassertion ifdiagnosticsfail.
Syntax/AST duringauthoring, noapplicationruntime bytester; rootrunsfromrust with
PYTHONPATH=e2e unittest targetedselector. No productioncorrection authorized.
