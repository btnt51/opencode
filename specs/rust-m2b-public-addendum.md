# Public contract addendum M2B v1.1

Overrides only forwarding-limit interpretation of M2B-02/03/07. All other v1.0 requirements remain unchanged.

The decoded HTTP body supports up to and including 1,048,576 bytes. Private correlation IDs, serialization and adapter bookkeeping must not introduce a smaller effective limit.

After valid transport/session/item identities, same-session item retry retains first admission despite malformed/oversized replacement text/resume throughout this body range. Cross-session reuse CONFLICT; above body limit always413/LIMIT_EXCEEDED before parsing.

Public boundary cases:

1. Create s, admit i with resume:false, retry i with public id0 and replacement text sized to make complete body exactly1,048,576 bytes. Expect200, original inbox unchanged, no provider access.
2. Repeat with malformed text/resume and harmless JSON whitespace filling body to same limit. Same success.
3. Within-limit oversized-text request for NEW item =>413/LIMIT_EXCEEDED, no admission.
4. Body1,048,577 bytes =>413/LIMIT_EXCEEDED even duplicate.
5. Concurrent public id0 commands keep respective results.

No other scope or test-operation changes.
