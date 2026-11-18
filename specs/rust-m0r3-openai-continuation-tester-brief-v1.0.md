# M0.33.r05 OpenAI Responses continuation v1.0

- EC01: EC01, protocol:openai-responses, baseline 3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a, accepted M0.33.r01 attempt 7.
- EC02: Ordered initial full, incremental and full retry messages in one pinned recording. Route transport http-json/sse, selected WebSocket carrier, checkpoint protocol open-responses.websocket.v1.
- EC03: Exact previous_response_not_found provider error, Transport websocket read receive, rejected delivery and retry-full recovery. Rejection has no usage, successful result or invented HTTP metadata.
- EC04: Incremental delta contains previous response ID. Full retry restores ordered prior history and new user input without previous_response_id. The caller explicitly initiates it. Exact body hash binds each request; opaque encrypted reasoning is digest and length only.
- EC05: Ready. then Recovered., response.completed with normalized stop and absent raw reason, distinct usage 22/20/42 and 40/17/57 with reasoning 12 and 9. Retain raw usage.
- EC06: One historical wire case plus K source projections. No current execution, automatic retry, cleanup, connection behavior or timing claim. Parent and epic remain open.

Plan first. Compare exact manifest-declared public JSON/Markdown only. Hash opaque hashOnly inputs without decoding; do not reconstruct opaque record payloads. Python3 stdlib only. Assess prose scope manually. No source access, writes or execution. Stop on first required failure.
