# Public Step and physical stream receipt v1.0

Story 1-138 / M0.45.r01. Read-only audit of approved projected receipt and bindings. No test runs. Raw artifacts opaque to tester. Two cases aliases G01.1/G02.2 correspond to archived G01/G02.

- **SA01** Final accepted M0G r4 report SHA ad7128f05a32186cca1ae11b0f94c04663fee6fea9452246d511724450797302. Pinned source 3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a and Bun1.4.2, exit0/no watchdog and cleanup passed.
- **SA02** G01 one distinct primary POST /v1/responses stream true with status200. Durable start/streamed/end/success seq7/10/11/12, one assistant.
- **SA03** G02 two distinct primary POST providers stream true, status503 with retry flag true then status200. Two starts linked to same generated assistant and one end, retry attempt2/error503.
- **SA04** G01 assistant msg_1bfdaef01001Ga1kkCnAgFfEQ7 and times 1794220159263/1794220159519/1794220159614. G02 assistant msg_1bfdbc07e001qj8UztiqiWKVuQ and times 1794220214972/1794220215129/1794220215247. The G02 creation value matches the second started payload. Text fixture answer, finish stop, cost0, tokens20/4. No added attempt ID or Step number.
- **SA05** G02 exact durable ordering 7,8,9,12,13,14. Separate title requests from primary and pair receive/response. Same source message identity across starts, distinct from original user input ID. G01 historical reopen does not double count durable event IDs.
- **SA06** Scope only one-per-attempt stream and selected durable Step record. No allowance/restart/claim/full-parent acceptance. Canonical35/35 and independent final audit.

Projection {task,schemaVersion,authority,cases,lifecycle,bindings}. Case binds Session/input IDs, provider receipt pairs, durable events and sanitized assistant summary.
