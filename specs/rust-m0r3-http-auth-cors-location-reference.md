# GET /api/info auth, CORS and Location

The pinned V2 operation remains `server.info`. The managed process checks
credentials before dispatch to the application or its own readiness response.
A rejected managed request returns an empty 401 with
`WWW-Authenticate: Basic realm="Secure Area"`. Embedded authorization
declares a 401 `UnauthorizedError` with message `Authentication required`
and sets the challenge in a pre-response handler.

Embedded authorization activates for a configured nonempty password. The
default username is `opencode`. The shared credential reader first uses a
nonempty `auth_token` query value. Otherwise it accepts case-insensitive
Basic with whitespace and Base64 credentials. Decoding splits at the first
colon. Missing or invalid credentials produce empty values. The comparison
is exact.

The process CORS middleware uses the source origin predicate. It accepts
missing Origin, the literal prefixes `http://localhost:`,
`http://127.0.0.1:` and `oc://renderer`, the three local Tauri origins,
the pinned HTTPS OpenCode-domain regex and exact configured origin membership.
The separate request-origin same-host rule belongs to a different predicate.

The accepted M0.14 capture supplies nine complete selected HTTP records,
including managed missing and wrong credentials, two configured allowed
origins and a blocked origin. The blocked-origin GET returned 200 and its
preflight returned 204. Both lacked Access-Control-Allow-Origin. All
recorded preflights carry the good-auth label.

ServerGroup has no Location request resolution. Independently, none of the
selected HTTP responses contains a Location header. The evidence does not
qualify arbitrary supplied Location inputs, browser enforcement or other
operations. The policy cards are source-derived. The nine HTTP records are
reused observations. No new runtime was executed for this task.
