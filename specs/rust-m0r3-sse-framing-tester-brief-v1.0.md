# Public Unicode and SSE framing check v1.0

UF01–UF06. Return a plan first. Own only rust/e2e/tests/sse-framing/. The approved manifest supplies exact public runtime binding, title, raw SSE entity-body files, and shared exit/cleanup receipts. No application invocation for this evidence check.

Independently parse captured durable and volatile SSE bytes as strict UTF-8. Require first volatile event server.connected. Find the matching Unicode rename at durable sequence 3 after the synced marker and in the volatile capture. Require exact matching application ID, session identity and title. Each selected ordinary frame is one data JSON line followed by a blank line; it has no explicit event or id field. The default event type is message. Volatile heartbeat comments do not count as application events.

Reparse using short byte partitions that split a multibyte scalar and frame delimiters. Require identical event recovery without replacement characters or changed title. Verify content types text/event-stream, original bytes/hash, provenance and bounded native exit0/reap/listener-refusal/root-cleanup. Report sanitized UF ID/field. Never infer network packet boundaries or other transport scenarios.

## Persistent public server profile v1.1

The positive capture uses the supplied server-process-bun-persist profile with events.persist true. The body remains real authenticated HTTP. Require the exact Unicode title from the manifest-bound runtime binding, including both bare LF and CRLF. Shared lifecycle stays separately bound. The default CLI observation is historical and supplies no selected Unicode bytes.

## Readiness operation v1.2

The persistent profile may produce incidental stdout lines before readiness. Read bounded complete lines until the approved exact JSON record with url, profile, pid and version. Use the expected child PID, app version 2.0.16, exact persistent profile and loopback nonzero port. Ignore unrelated diagnostics. Reject an invalid matching record, EOF or deadline before readiness. Continue draining both pipes and retain only counts, hashes and sanitized categories. The HTTP and Unicode acceptance criteria are unchanged.
