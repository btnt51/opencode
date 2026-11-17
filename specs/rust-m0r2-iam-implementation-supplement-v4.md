# Implementation supplement v4 — IAM01–06

Oracle unchanged:16 cases/13 requests; production NONE. Root recheck: readiness
creates legitimate immutable evidence; containing-directory existence does not
mean runtime already executed. Use separate attempt<N>/readiness/ and runtime/
namespaces. Each operation exclusively claims its own namespace without removing
or overwriting the other. Runtime requires matching PASS readiness with current
launcher and owned-input hashes, and no existing runtime artifacts. Preserve3.

Reserve4. Reuse strict PASS only for identical runner/package/tsconfig hashes.
Cleanup regression reuse requires identical test/finalizer inputs. Current launcher
requires current parse/readiness. Order: immutable input snapshot, reusable-receipt
validation or affected checks, current AST/Bun parse/readiness, raw isolation proof,
fresh runtime claim, native operation, bounded cleanup/evidence, canonical, review.
First failure stops; collision never permits deleting evidence and retrying.
