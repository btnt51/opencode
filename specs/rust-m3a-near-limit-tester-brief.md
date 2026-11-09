# M3A near-limit diagnostic — public tester brief v1.0

Stable requirements NEAR01–05. No production change is authorized; unchanged focused case passed but full retained run timed out. Public subscription is established by connected before drain. HTTP/SSE receipt is independent; documented pending-output limit is256 frames/1MiB and overflow disconnects, without cancelling admitted work. Do not infer overflow solely from payload size.

NEAR01: Preserve900000-character ID, request-under1MiB assertion, deadlines, correlated successful command, exact drain.started/stopped IDs, managed recovery, delivered1/reason limit and all existing functional assertions. No payload reduction, timeout increase or missing-event allowance.

NEAR02: Report reader reading/EOF/error/deliberate-stop state faithfully, with sanitized exception class/message and no private traceback. Reader errors must not silently become queue.Empty. Distinguish intentional cleanup.

NEAR03: Capture connected and every complete SSE frame in order: ordinal, event type, decoded UTF-8 frame byte count including delimiters, total bytes and incomplete trailing bytes. Retain parsed events; bounded owned raw synthetic artifacts where practical. Summaries may use ID length/hash, but exact full-ID comparisons remain.

NEAR04: On missing expected event, retain original failure plus actual HTTP status/envelope correlation/ok/result/error, reader state/aliveness, observed frames, provider request count/arrivals and bounded public Session history/active-state observations including terminal reason/counters. Diagnostic-query errors are supplemental and never replace original failure. Do not consume/discard observations to summarize.

NEAR05: Coordinator executes focused diagnostics and retains evidence on all outcomes. Distinguish reader failure, EOF/backpressure, provider settlement overlap and absent event with healthy subscription only when proved. Focused pass does not explain full failure. Product failure goes back to analyst before production edits. Full qualification stays open.

Own only rust/e2e/test_m3a_recovery.py. Plan first. No production inspection or private helpers. Root supplies runtime/artifact destinations. Release provider gates and close/join owned connections/readers/processes on every outcome. Report actual public observations.
