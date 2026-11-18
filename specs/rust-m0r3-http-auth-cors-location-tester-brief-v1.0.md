# Public tester brief v1.0 · 1-034

Verify documentary contract HC01–HC06 for M0.38.r03. Use only allowlisted
public JSON/Markdown and opaque SHA-256 inputs designated in the manifest.
Send the test plan first. No network, credentials, runtime or source
inspection.

HC01 checks `server.info`, GET `/api/info`, with separately labeled
managed and embedded auth contexts. HC02 checks managed GET missing/wrong
credentials each returns HTTP 401, empty body and
`WWW-Authenticate: Basic realm="Secure Area"`. The embedded declaration
is UnauthorizedError (401). Conditional password, default username
`opencode`, a nonempty `auth_token` taking precedence over Basic,
case-insensitive Basic, the first colon and exact credential comparison
are source policy.

HC03 checks nine reused records in the following order:

| ID suffix | Archive index | Method/auth | Origin | Status | ACAO |
| --- | ---: | --- | --- | ---: | --- |
| 01 | 0 | GET/good | none | 200 | absent |
| 02 | 1 | GET/missing | none | 401 | absent |
| 03 | 2 | GET/wrong | none | 401 | absent |
| 04 | 4 | GET/good | https://serve-one.invalid | 200 | same origin |
| 05 | 5 | OPTIONS/good | https://serve-one.invalid | 204 | same origin |
| 06 | 6 | GET/good | https://serve-two.invalid | 200 | same origin |
| 07 | 7 | OPTIONS/good | https://serve-two.invalid | 204 | same origin |
| 08 | 8 | GET/good | https://serve-blocked.invalid | 200 | absent |
| 09 | 9 | OPTIONS/good | https://serve-blocked.invalid | 204 | absent |

OPTIONS requests GET and authorization, response allow-headers
authorization, allow-methods GET/HEAD/PUT/PATCH/POST/DELETE, max-age 86400
and Vary Access-Control-Request-Headers. Vary sets for GET 01/04/06 are
Origin and Accept-Encoding, 02/03 Origin, and 08 Accept-Encoding. All
bodies complete, with zero bytes for 401/204 and accepted flat identity
JSON for GET 200. No read errors, timeouts or deadline breaches.

HC04 checks Location resolution inapplicable and the independently absent
response header. HC05 checks the nine read-only N records from M0.14
brief 1.0.4 and source-only K policy. HC06 checks the zero new runtime
and Original counts, keeping browser enforcement, arbitrary Location input,
global HTTP and parent acceptance outside the scope. Retained transport
values are historical. Do not interpret them as fixture defaults.
