# Public runtime boundary addendum v4.2

Identical addendum to implementation and tester briefs. Makes existing ZFL deadline and cleanup requirements testable. Tester ownership also includes `rust/e2e/zen-live-runtime.ts`. No production changes or live calls.

```ts
export function settleBefore<T>(
  operation: () => Promise<T>,
  deadlineAt: number,
  now?: () => number,
): Promise<
  | { status: "completed"; value: T }
  | { status: "deadline" }
  | { status: "failed" }
>
```

Default clock Date.now. If expired, do not invoke operation; otherwise actively enforce remaining time. Completion at/after deadline returns deadline; late settlement cannot change result. Catch synchronous throws/rejections without exposing details.

Use for asynchronous runtime setup against invocation global deadline, and iterator closure against earlier of five seconds or global deadline. Closure confirmed only when iterator.return() completes within boundary. Timed-out/rejected/unavailable closure is unconfirmed.

Public Outcome additionally accepts optional cleanupConfirmed:boolean. Omission means no unfinished iterator needs confirmation. False overrides restrictions: stop blocked with sanitized reason `iterator cleanup unconfirmed`, never another callback.

When request/global deadlines coincide, global expiry wins (blocked); request-only timeout fails.

Offline acceptance: pending setup settles by deadline; expired setup never starts; successful/rejected/pending closure distinguished; quota with unconfirmed cleanup never rotates; confirmed cleanup permits rotation; exact shared deadline blocks. Scripted promises/clocks, no SDK/gateway mocks.
