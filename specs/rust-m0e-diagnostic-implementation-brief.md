# M0E diagnostic implementation addendum v1.3

M0E01/03/06; normative v1.1 and paired v1.2 unchanged. No established correction.
Child raw stdout ready-only/exit0 rules out parent readline-only frame loss;
prequeued close succeeds. Existing framing/awaited writes cannot distinguish:
(1) child exits/ends stdin before delayed close; (2) close parsed then exits during
asynchronous scope shutdown/acknowledgement.

Collect ONE bounded private diagnostic, ordered milestones outside protocolstdout:
parent ready received, write submitted/completed, child exit/close; child stdin
 data/end/close, close parsed, scope close start/end, ack write call/callback,
beforeExit/exit. If beforeExit occurs with outstanding work, a diagnostic-only
referenced keepalive may test event-loop lifetime. Do not ship blind keepalive.
Distinguish premature exit from shutdown hang before changing transport again.
No new C01 retry or production correction until evidence establishes cause.

Existing harness ownership only, no app/dependency/provenance/admission/timeout/
public API changes. Keep public errors sanitized. Clean all owned children/temp.
Acceptance remains genuine delayed-close roundtrip then clean C01 real admissions
and provenance; full corpus/cleanup/publication/checks unchanged. Isolated and
prequeued success do not establish bootstrap fixed.
