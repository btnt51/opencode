# Public tester supplement v1d — EX01–06

Supplements v1/v1a/v1b/v1c. Twelve cases, deadlines, expected child results and accepted
process-driver consumption are unchanged. First failed gate stops the attempt.

Verify each owned node_modules entry itself is a symlink, the target exists, and the
canonical resolved path matches:

| Entry | Absolute target |
| --- | --- |
| @opencode/server | /home/btnt51/ai/opencode/rust/target/v2-baseline/packages/server |
| @opencode/core | /home/btnt51/ai/opencode/rust/target/v2-baseline/packages/core |
| @opencode/schema | /home/btnt51/ai/opencode/rust/target/v2-baseline/packages/schema |
| effect | /home/btnt51/ai/opencode/rust/target/v2-baseline/packages/server/node_modules/effect |
| @types/bun | /home/btnt51/ai/opencode/rust/target/v2-baseline/packages/server/node_modules/@types/bun |

Replace only owned scaffold entries. A link inside an existing directory does not
satisfy this contract. Never modify targets or dependency stores.

Public Integration.Attempt has attemptID, url:string, instructions:string,
mode:"auto"|"code", time:{created:number,expires:number}. Parse attempt.url.
The owned child outcome.authorizationURL remains the serialized alias of this URL.
Select OAuth inputs with a function returning:
```ts
{ integrationID: string; methodID: string; answer: Record<string, string> }
```
Every case provides an answer object, including {}.

Use public Effect.tryPromise for asynchronous operations that can reject, mapping
caught unknown into a typed error. Register cancellation immediately after acquiring
an attempt using public Effect.acquireUseRelease or Effect.ensuring. Release must
run on typed failure, defects and interruption. Retain acquired resource identity
before probing. Preserve primary and cleanup errors independently. For normal cases,
cancellation completes before the real TCP refusal probe. Keep v1b marker placement.

Writes remain within rust/e2e/tests/external-initial/. No tester-run gates or targets.
