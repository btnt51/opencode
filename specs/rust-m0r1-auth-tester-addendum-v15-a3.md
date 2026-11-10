# Public tester addendum v1.5-A3

M0-R1-CLI-AUTH, AUTH06-AGGREGATION. Supplements A1/A2; existing expectations
and contract remain unchanged.

Within a structurally usable report retain every independently assessable failure
across CLI captures, HTTP/server operations, state observations, cases,
completeness, identity/isolation and cleanup. Local malformed evidence must not
end assessment of unrelated usable evidence.

Synthetic examples with usable report framing and identifiable actions:

1. Early CLI result omits mandatory elapsed_ms; later independent action has an
   incorrect exit result. Record both. Separately cover malformed observed-file
   base64 followed by a later independent failure.
2. Early HTTP action contains malformed required JSON; later independent HTTP
   and server actions violate expected outcomes. Record every failure and assess
   action completeness. Cover both malformed request JSON and response JSON.
3. Early state confirmation contains malformed JSON; later independent state
   confirmation is validly encoded but has an incorrect complete inventory.
   Record both failures.
4. Include independent identity/isolation and cleanup violations in these
   malformed-evidence scenarios. Their failures must remain observable afterward.

Identify public case/action IDs and check categories. Diagnostic wording/order
is not prescribed. Every mandatory failure keeps qualification failing. Invalid
or unavailable prerequisites cannot yield passing dependent checks; preserve the
failure and continue checks with usable evidence. Entirely unparsable report
documents need not support action-level continuation.

Own only rust/e2e/tests/cli-auth/**. Root runs all apps/tests using established
invocation/environment. No production, frozen manifest or capture changes.
