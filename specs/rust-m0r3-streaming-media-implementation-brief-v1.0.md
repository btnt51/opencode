# M0.34.r03 implementation brief v1.0

MSR01 establishes the eight stream identities from accepted M0.34.r01 attempt 2 against baseline 3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a.

MSR02 and MSR03 retain each selected request, raw/NDJSON/SSE framing, ordered decoder events, accumulated result and normal EOF condition. Record the corresponding missing done, missing completed result or empty-audio error with its route and message. The synthetic wire establishes mapping.

MSR04 verifies that the eight media routes share normal end and early consumer termination semantics. Normal completion invokes the protocol finish operation. Early termination stops upstream consumption and skips normal finish. Streaming routes have no protocol-level cancellation operation.

MSR05 targets the unresolved physical effect at the shared media HTTP stream boundary. Use the actual pinned OpenAI Speech public client in an isolated namespace, take a single audio delta from a held loopback SSE response, and observe real abort or body cancellation before server stop. Verify scope disposal, TCP refusal, successful exit, child reap and owned root removal. Child limit 20s, scope limit 10s, callback and refusal limits 3s each, total 40s. Reuse accepted launcher helpers.

MSR06 records MS07.CANCEL as the sole literal observation. The other seven retain the shared mechanism as source evidence. Physical route-specific effects and provider generation stay outside those seven contracts.

The coordinator owns the briefs, evidence and reference under specs. The tester owns rust/e2e/tests/media-stream-cancel. Production and accepted helper files require no changes. Complete source review, strict and parse gates, bounded runtime, independent public QA, canonical lint and type checks and final review. End the attempt on its first required gate failure.
