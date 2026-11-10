# CLI Auth reference qualification — 10 November 2026

Accepted: fixed reference scope; runtime/code/document/archive review CLEAR.
Scope is the fixed offline Linux source/local v1.5 reference profile. Native Rust
auth parity, broader CLI profiles and full M0 remain OPEN.

Unchanged baseline: `3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a`.
The profile covers88cases,93CLI calls (16PTY captures in15cases),86controlled
server launches,397HTTP operations,77credential aliases and880fixture files.
It exercises account listing, selection, switch/logout, key/form/OAuth/command
login, cancellation, persistence, explicit endpoints and loopback discovery.
All accounts/endpoints are owned synthetic fixtures; no real provider/model call.

Capture v15/r4 completed in1934.790s without timeout or stderr. Independent
adjudication r16 passed17/17 tests, zero skips, in3.972s (4.631s wrapper), including
all88actual scenarios,72individual required-member omission variants,9encoding/
JSON syntax/shape variants and2nested-inventory variants. The latter require
subsequent same-case HTTP/server/state/completeness failures to remain observable
after local rejection, followed by provenance/isolation/cleanup assessment.
Code and final document/archive reviews CLEAR.

Physical audit found all465union process generations and4538owned paths absent.
All267mandatory mappings (88control/93CLI/86server) and9auxiliary mappings matched
external observations with no namespace mismatch. The observer samples every5ms;
it is not an exhaustive process/syscall trace. Unmapped external generations had
control Python/Bun/bwrap/sleep observations; no unclassified command remained.

Ten production files,741preserved paths,7908baseline records and1485resolved/
native inputs were unchanged during capture. Expected fixture bytes froze before
capture. The independent checker was corrected after capture began, with each
revision and actual execution hash retained; neither captured evidence nor frozen
expectations was edited or rebound. Source strict/lint and canonical root
`bun run check`35/35 passed; plugin27/27 and lifecycle17/17 regressions passed.
Those results apply to the unchanged production source.

Raw report SHA256:
`a61f52ea6270068dffd085060838cbccef87e511b27aab96ceaf55d3ad0cdf37`.
Frozen manifest SHA256:
`234ecd3f7400f1aaddb73d782f9441fa753edd4221aadbf67d379fef2c7228f7`.
Final checker SHA256:
`5e500a7d09099f133f4cfe7f5776ccc7fc8366c2319cfbb62a32e6f40a6f6ae0`.

The [history manifest](evidence/rust-m0r1-auth-history/manifest.json) binds3867
retained preparation/failed-attempt files. The [result manifest](evidence/rust-m0r1-auth-v15/manifest.json)
binds78new/changed files and its base-history archive. Every member was verified
by decompression, length, mode and SHA256 before mirroring both trees.
Rejected v1.3/r2 retains its original expectations and failures. Corrected
server130/null and health-denial diagnostics were discovered before v1.5 froze.

See [qualification data](rust-m0r1-auth-v15-qualification.json),
[replay](rust-m0r1-auth-v15-replay.md), primary paired briefs/public annex, and
paired A1–A5 addenda. Further CLI/provider/legacy/channel/platform profiles,
native auth implementation and all remaining original M0 obligations stay open.
This reference checkpoint adds no native Rust functionality and does not promote
M2/M3 or change the accepted macro count of1/9 (M1).
