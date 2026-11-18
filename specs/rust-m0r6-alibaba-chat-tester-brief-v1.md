# Public tester brief v1 — M0.32.r06 / 1-009

Read-only artifact QA, MS01–06. Return a plan first. Use exact approved public inputs and access manifest only. No source/fixtures, imports, runtime calls, tests or writes.

Public API: `Alibaba.configure(options).model(modelID)` and `.chat(modelID)` from `@opencode/ai/providers`. They select chat semantics; no object-identity equality is promised.

- MS01: Check pinned baseline and accepted r05 dependency.
- MS02–04: Six K cases match the public contract below, including preserved model ID, explicit URL prefix and exact configuration errors. Check known ID membership in r05 and unknown ID absence. Unknown native construction does not imply Core lookup, cloud existence, valid credentials or generation success.
- MS05: Two N cases reuse DIRECT9 AL01/AL08 with original inputs and runtime origin9. AL01 expected authorization `Bearer OPT` is an accepted in-memory assertion; visible serialized authorization is `<redacted>`. AL08 is missing auth with a supplied baseURL, distinct from S06 missing placement. Supplement v1a defines the approved projection.
- MS06: Finite bindings, zero new Original/runtime, unchanged counts and retained owners, whole M0.32/Epic false. No model traffic or fresh capture is claimed.

Assess scopes manually. Use short Python standard-library comparisons or manual checks. Join explicit IDs; no unrelated positional alignment or free-text substring assertions. Empty pointer means whole document. Decode only manifest decode entries using declared formats; hash-only is bytes only. First failed required read/check stops QA with exact path/pointer. Return MS01–06 actual results, hashes and limitations.
