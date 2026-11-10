# Public tester addendum v1.5-A4

M0-R1-CLI-AUTH, AUTH06-AGGREGATION. Supplements A1–A3. Contract unchanged.

In a structurally usable report invalid local evidence produces an observable
failure while unrelated usable evidence remains assessable. An action may be
locally unassessable; it cannot cause an unrecorded abort of independent checks.

Exercise systematically using required members from the public schema:

| Category | Invalid local evidence |
| --- | --- |
| CLI captures | Omit each required capture/result member individually. |
| HTTP/server captures | Omit each required capture/result member individually. |
| PTY/file observations | Omit each required member individually where required. |
| Encoded bytes | Invalid HTTP request/response, before/after file and state-confirmation base64. |
| JSON syntax | Malformed JSON wherever JSON is required. |
| JSON shape | Valid array instead of required object, or object missing required account-data envelope. |
| State confirmations | Invalid encoding, syntax or shape early; later confirmation independently usable. |

If omission prevents identifying the action, retain a case-level structural
failure and continue identifiable independent evidence. Each scenario retains
applicable later independent failures: CLI/HTTP/controlled-server outcome,
complete inventory and action completeness; include later cases and later
evidence within a case. Also demonstrate independent identity/isolation and
cleanup failures remain reported. Identify public case/action IDs and categories;
exact wording/order/duplicate counts are not prescribed.

Invalid prerequisites remain failures and cannot yield passing dependent checks.
Continue checks with usable prerequisites. Entirely unparsable report documents
remain outside action-level continuation. Own only rust/e2e/tests/cli-auth/**.
Root runs all checks. No production, frozen-manifest or capture changes.
