# M3B DATE-HINT — implementation brief v1.0

DATE01–04; existing M3B semantics unchanged. Qualification correction only,
production writes NONE. Frozen4ff source c6b34291ab; current NI Rust is not that
binary. Full r6 remains failed/unqualified:196PASS/1FAIL,25notrun. Unchanged
focused repetition passed1/1 in8.314s; neither proves6977ms was correct.

DATE01 retain finite numeric precedence, classification eligibility, hint900000ms
cap, first-retry jitter1600–2400ms, upward rounding, immediate interruption.
DATE02 replace unsupported fixed7–9s date bound with public timestamp bracket,
exact header/parsed UTC target and truthful generation/dispatch/response-emission/
retry-event receipt wall+monotonic observations.
DATE03 future date must dominate jitter over observed evaluation interval;
expired/insufficient/inconsistent timing fails fixture precondition, never pass.
DATE04 preserve correlated Session/item, initial provider count, scheduledattempt2,
interrupted terminal outcome and cleanup; numeric arms unchanged.

Tester owns ONLY test_retry_after_numeric_precedence_and_date_hints in
rust/e2e/test_m3b_retry.py plus strictly necessary opt-in timing support serving
that case. No shared defaults/timeouts, unrelated cases or production edits.
Root executes focused checks then required full qualification/review. Plan first.
