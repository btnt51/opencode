# PUBLIC TESTER CLARIFICATION — M0.29.c v1.1.3

OPTC02: new connection observations use distinct roles:

| Invocation class | Required selection |
| --- | --- |
| Omitted connection flags | Managed V |
| Explicit --server U, with the same V client environment | U |
| Standalone | Isolated private child/dataset |

U, V and private have distinguishable seeded account bindings. Verify selected endpoint/child and corresponding account effects. Explicit U overrides otherwise selected V; default-U and explicit-U alone do not establish this contrast. Preserve parser rejection where syntax is not admitted.

OPTC01: reuse exactly these six original qualified observations:

- F01 → auth-login-answer-single: a=b consumption.
- F06 → auth-login-answer-omitted: hidden default base.
- F08 → auth-login-answer-repeated: last answer wins.
- F09 → auth-login-answer-malformed: exact malformed-answer rejection.
- Qualified MCP auth missing-name observation → mcp-auth-name-omitted.
- Qualified MCP logout missing-name observation → mcp-logout-name-omitted.

Require each published qualification, pointer, original argv/context representation, result descriptors and purpose-specific evidence. These rows declare no new-U execution; historical unknown context fields remain explicitly unknown rather than adopting prospective values.

Dedicated connection rows remain executions. Complete scope remains21 records,65 variants and80 rows:74 execute+6 reuse. No additional scenario, behavioral acceptance or broad evidence equivalence.
