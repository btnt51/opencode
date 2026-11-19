# Native HTTP plugin RPC success implementation brief v1.0

RP01–06, M0.40.r02, 1-069. M0.40.r01 is accepted. The native public RPC request uses an authenticated POST at the owned location. A response is associated with its originating HTTP exchange, with no separate JSON-RPC request ID field. Request and response envelopes have optional input and output respectively.

Use the pinned public server-process entrypoint and immutable Promise fixture from rust/e2e/fixtures/m1c/legacy-promise.ts. Copy it into an owned configured plugin directory and project pinned public dependencies. Require selected plugin active via public list. First echo Unicode and nested JSON and compare exact output. Then start hold on one connection, wait for its started file, and send a distinct echo on another connection while hold is outstanding. Require exact independent responses and actual request/response timing overlap.

Verify exact fixture SHA before and after, awaited cleanup marker after process EOF/scope closure, native exit/reap/refusal and temporary root removal. No error, missing method, reconnect or performance qualification. Prior embedded SDK echo retains its own scope.
