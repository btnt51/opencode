# Public native RPC error tests v1.1

RE01–06. Return a plan first. Own only rust/e2e/tests/rpc-errors/. Use the bound native host and local synthetic credentials. Poll public plugin list at the owned workspace until fixture.m1c.legacy and fixture.rpc.errors are active.

POST each bound case to /api/rpc/<rpcID>/<method> with encoded location[directory]. Exact body and response status/body follow binding. For invalid-envelope [] require HTTP400 and a UTF-8 JSON object with exactly _tag, kind, message. Require _tag InvalidRequestError, kind Payload, and a nonempty string message. Record actual body, byte length and SHA-256. Wording is observed. On mismatch retain only a safe shape summary and size/hash. The normalized thrown response omits the supplied sentinel, stack and handler details. Finish with exact unchanged echo200 after all errors.

Check both source/copy fixture digests before calls and after host EOF. Require cleanup-marker done, exit0/reap/ECONNREFUSED and coordinator root cleanup. Preserve public cases, safe outputs, hash receipts and sanitized errors. No production inspection or unauthorized app invocation.
