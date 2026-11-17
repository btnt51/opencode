# Public clarification v1b — IAM03

AUTH_FAILURE requires the literal string `"AI.Error"`, including the dot:

```text
outcome._tag === "Failure"
outcome.failure._tag === "AI.Error"
outcome.failure.reason._tag === "Authentication"
outcome.failure.reason.message startsWith "AWS default credential chain failed: "
```

`"Error"` is not an allowed replacement. Assert the public `_tag` discriminant,
not `name`, constructor name or exception display formatting. Read reason.message
after narrowing these tags; causes/stacks are unnecessary. This clarifies the
existing v1 literal oracle and does not change semantics or restart attempt1.
