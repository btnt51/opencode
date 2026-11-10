# M0-R1 lifecycle v1.4 — profile order clarification

Analyst clarification for R1L07, 2026-11-10. Scope and schema unchanged;
no revision of either paired brief is required.

`profile_ids` uses the profile-table order `s, a, b` after deduplication,
not lexical sorting. Therefore C04 is `["s", "a"]`, C02/C03 are
`["a", "b"]`, and single-profile cases contain their sole ID.

This resolves the public companion phrase “profile_ids dedupsorted s,a,b”.
Both the runtime capture and independent public validator must use this order.
