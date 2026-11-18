# M0.34.r04 implementation brief v1.0

MQ01 binds exactly nine queued routes to baseline 3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a and M0.34.r01 accepted attempt 2.

MQ02–04 qualify one selected submit, poll, serialized token, resume, result and error per route from pinned source. Resume decodes the token and immediately fetches status. Malformed tokens fail before dispatch. BFL eager materialization and Google, Replicate and Runway URL retention are source contracts. Preserve the result decoder's exact error message and normalized reason.

MQ05 records HTTP cancellation for Fal Images and Fal Video (PUT), Replicate Images (POST) and Runway Video (DELETE). The remaining five public cancellations succeed without a request.

MQ06 verifies the exact unresolved file-backed resume boundary through one actual Fal Images loopback run. The submit process writes a token file and exits. A fresh process reads the same bytes, resumes, refreshes, obtains a URL result and dispatches PUT cancel. The scope includes real worker exits, listener teardown, TCP refusal, child reap and owned root removal. Worker limit 8s each, orchestrator limit 30s, scope 10s, stop/refusal 3s, outer 50s. Preserve remote cancellation outcome as unobserved and the other eight physical route lifecycles as source-only.

Tester owns rust/e2e/tests/media-queue-lifecycle. Coordinator owns briefs and evidence under specs. Reuse the accepted case driver and watchdog. Production writes are unnecessary. Require public QA, strict and parse checks, runtime readiness, canonical and format checks, and final independent review before acceptance. The first required failure ends the attempt.
