# M0.24 public atomic corrections — AUTHR05, v1.0.4

Contract recheck: these are test reliability and evidence requirements under **AUTHR05**, with no production change or expanded scope. Use three sequential corrections in the same owned test file. Keep R5 frozen until terminal; preserve its actual result.

**Mini-brief A — setup, service ownership and final persistence**

Acceptance: cleanup is armed before any owned start invocation. A setup or persistence failure must still leave a saveable evidence object and trigger independent bounded cleanup and canonical final-save attempts. For example, failure before helper setup completes must retain the failure and all available ownership facts. Save actual cleanup outcomes without masking the original error.

**Mini-brief B — inventory and HTTP evidence**

Acceptance: validate the actual global authenticated inventory against independently constructed U→G expectations: exact account IDs/order, connection fields/order and no additional authenticated accounts or environment connections. Individual integration reads remain credential-binding checks; they do not replace the global inventory assertion.

For every response, preserve known headers/status before body reading. Any body-read failure must retain available partial bytes, error and timing before propagation, including error-status responses. An incomplete response fails even when its status was expected.

**Mini-brief C — PTY ownership and exceptional completion**

Acceptance: PTY setup, launch, interaction and teardown all retain available evidence on failure. Record actual geometry/ECHO flags, sent input, raw streams, timeout partials from their corresponding streams, fallback actions and final process facts. A setup failure must still close acquired resources; a timeout must remain a failed timeout even if fallback later reaps the process. Cleanup stages continue independently within their bounds.

Complete and statically validate each batch before beginning the next. All **17 observations**, frozen oracles, deadlines, privacy rules and unchanged-snapshot persistence clarification remain mandatory. These examples define failure handling; they do not add fault-injection scenarios, mocks or a framework.

Public clarification: if a response delivers body bytes and a later read times out without `exception.partial`, the final record must retain all bytes already received. This applies to both success-status and error-status responses.

Use a public stream API that exposes chunks, retaining each chunk before the next read. Incorporate any exception-provided partial bytes without losing or duplicating earlier data. Preserve known status, headers, timing and the read error; the incomplete response still fails.

No new scenario, fault injection or framework is required. Mini-A and all 17 observations remain unchanged.

Public stdlib operation clarification for Mini-B: use `response.read1(4096)` where supported, or an equivalent stream API that returns available chunks without waiting to fill the requested size.

Retain each returned chunk before the next read. On failure, preserve prior chunks and any `exception.partial`, merging them without duplication. Record exact received bytes, known status/headers, timing and the error; enforce the existing total deadline and reject incomplete responses.

Do not fall back to an all-or-nothing buffered read that can hide a received prefix on timeout. No new scenario, framework or scope is introduced.

Public Mini-C clarification: after a PTY exception, independently attempt a bounded drain of available terminal stdout after child stop/reap and before closing the descriptor. Preserve queued bytes plus EOF, read-error and elapsed-time facts alongside collected stderr.

Treat PTY `EIO` as EOF where applicable. Drain failure must not skip remaining cleanup or replace the original exception. Existing deadlines, 17 observations and scope remain unchanged; no new scenario or framework is required.
