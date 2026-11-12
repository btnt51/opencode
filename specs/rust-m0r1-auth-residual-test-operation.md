**PUBLIC operation/corpus annex — M0.24 v1.0.3**

### Frozen inputs

Use the supplied public files; preserve their identities:

| Input | SHA256 |
|---|---|
| `specs/fixtures/rust-m0r1-auth-residual/owned-auth-manifest.json` | `322f9e7d3c9b3684909d4aa816d0bcac250fb08a1d53e8c87a7cd91127ee444b` |
| `specs/fixtures/rust-m0r1-auth-residual/artifacts.json` | `4a749dcd827524467e1ad06d5c0ff0f60d94ad8117bf90cd771beee5e37d8f5a` |
| supplied public `accepted-bindings.json` | `cec6945786d19baf94faef964fa39dfb443b409eb476d0f10074722006511657` |

Accepted evidence remains:

- report: `a61f52ea6270068dffd085060838cbccef87e511b27aab96ceaf55d3ad0cdf37`;
- input manifest: `234ecd3f7400f1aaddb73d782f9441fa753edd4221aadbf67d379fef2c7228f7`;
- qualification: `12261c875ca433dd4991863dc3c48ada69c8464e50bb6a68a221bc4a7c30a3c0`.

Copy `package.json`, `server.js`, `input.json` from the supplied public `owned-auth/` directory into `{CONFIG_ROOT}/auth-fixture`, verifying manifest hashes/modes. Historical `source_path` entries are provenance, not instructions to read private historical directories.

Write the exact configuration template:

```json
{"plugins":["{CONFIG_ROOT}/auth-fixture"]}
```

Substitute only the actual owned configuration root. Do not alter plugin bytes. Only key/environment functionality is exercised; command/OAuth methods remain unused. Run observations sequentially.

### Environment and service setup

Each observation uses independently seeded owned application state. Keep bootstrap cwd fixed. Record the mapping of fixed logical fixture paths to actual disposable paths; do not introduce additional root/channel contrasts.

For each case, set owned OPENCODE_TEST_HOME, all XDG roots, OPENCODE_CONFIG_DIR and TMPDIR/TMP/TEMP. Preserve actual HOME. Disable automatic updates/models fetching and clear unrelated credentials/service overrides.

Before starting the service, seed mode0600, two-space JSON+LF:

```json
{
  "hostname":"127.0.0.1",
  "port":P,
  "password":"auth-residual-test-password",
  "env":{"OWNED_AUTH_TOKEN":"owned-environment-token"}
}
```

P is an owned reserved nonzero port; release its reservation immediately before start.

Selected service filenames:

| Invocation | Filename |
|---|---|
| Source P | `service-local.json` |
| compiled latest/dev/beta/next | `service.json` |
| compiled local | `service-local.json` |
| compiled prod | `service-prod.json` |
| compiled feature/a or feature?a | `service-feature-a.json` |

Service configuration is under the selected CONFIG_ROOT; registration is under that case’s `XDG_STATE_HOME/opencode`.

Use the selected invocation for **all** case service start/status/stop calls. Compiled observations must never start a source service as a substitute.

The server token above is configured before daemon start. Client password contrasts below apply only to their designated auth-list launch; they must not modify server credentials/environment.

### Public HTTP operations

Setup/readback Basic authentication is always:

```text
opencode:auth-residual-test-password
```

Every readiness, integration read, key seed and credential activation request includes:

```python
urllib.parse.urlencode({"location[directory]": str(ABS_BOOTSTRAP)})
```

For example:

```text
GET /api/model/default?location%5Bdirectory%5D=ENCODED_ABS_BOOTSTRAP
```

Never use `?directory=…`.

Require complete200 readiness envelopes with matching `location.directory`, then the owned integrations and available key method before seeding. Extra catalog metadata/methods are allowed; extra authenticated accounts are not.

Operations:

```text
GET  /api/model/default
GET  /api/integration
GET  /api/integration/owned-auth
GET  /api/integration/owned-other
POST /api/integration/ID/connect/key    {"key":KEY,"label":LABEL}
POST /api/credential/ID/activate
```

Reads use `{location:{directory,...},data:...}`; key/activation mutations return204. Encode opaque IDs safely in path segments.

Immediately after each seed, read the integration and bind its sole newly created stored credential by declared label/method. IDs must be nonempty, distinct where new accounts are required and stable afterward. Login’s new ID is bound from the independently verified before/after membership difference.

### Account fixtures and exact projection

```text
G: owned-auth / Owned Auth
U: owned-other / Other Auth
A: owned-key-a, label Owned A
B: owned-key-b
U sentinel: owned-other-key, label Other Account
```

All account observations seed U. Server environment exposes `OWNED_AUTH_TOKEN`.

For ordinary seeded-A list observations, the entire expected CLI JSON is:

```json
[
  {
    "id": "owned-other",
    "name": "Other Auth",
    "connections": [
      {
        "type": "credential",
        "id": "BOUND_U_ID",
        "label": "Other Account",
        "method": "key"
      }
    ]
  },
  {
    "id": "owned-auth",
    "name": "Owned Auth",
    "connections": [
      {
        "type": "credential",
        "id": "BOUND_A_ID",
        "label": "Owned A",
        "method": "key"
      },
      {
        "type": "env",
        "name": "OWNED_AUTH_TOKEN"
      }
    ]
  }
]
```

Append exactly one LF. Bind IDs only through public operations. Do not copy an observed inventory wholesale into the expected result.

After mutations, U remains first and unchanged:

- Login: G connections `[new L(label "Owned Auth", method key), A, env]`.
- Switch: G connections `[B(label "Owned B", method key), A, env]`.
- Logout: G connections `[env]`.

Require exact membership/order and no extra authenticated integrations/connections. Retain complete HTTP responses; independently compare their authenticated projection. No extra target CLI observations are introduced by HTTP readback.

### Seventeen observations

1. **Unknown child**
   ```text
   P auth m0r1-unknown-child
   ```
   Exit1; exact frozen help stdout; stderr:
   ```text

   ERROR
     Unknown subcommand "m0r1-unknown-child" for "opencode auth"
   ```
   Leading/final LF are significant. Accepted A01 supplies bare-auth behavior; do not rerun it solely for accounting.

2–4. **Password environment selection**

Fresh owned service with A and U for each:

```text
P auth list --server OWN_URL --format json
```

| Observation | `OPENCODE_PASSWORD` | `OPENCODE_SERVER_PASSWORD` | Expected |
|---|---|---|---|
|02|absent|`auth-residual-test-password`|exit0, exact U→G JSON, empty stderr|
|03|`auth-residual-test-password`|`wrong-owned-password`|same success|
|04|`wrong-owned-password`|`auth-residual-test-password`|exit1, empty stdout|

Observation04 stderr is exactly:

```text
Server at {OWN_URL} did not provide a compatible V2 health response
```

Final LF; **no period**. Follow every call, including failure, with correctly authenticated inventory reads proving no mutation.

5. **Login with environment connection**

Seed A/U; run:

```text
P auth login owned-auth --method key
```

PTY80 columns×24 rows, TERM=xterm-256color, input echo disabled. Wait for `Enter your Owned Auth API key`, then send `owned-key-b` followed by CR (`0D`). Require natural exit0, empty stderr, logical `Connected to Owned Auth` and `Done`, no key leakage, and exact login projection above. Preserve raw terminal/input/EOF evidence.

6. **Switch**

Seed A/B/U, with B labeled `Owned B`; activate A through public API:

```text
P auth switch owned-auth B_ID
```

Require exact frozen switch stdout, exit0, empty stderr; afterward G order B,A,env and unchanged U/membership.

7. **Logout**

Seed A/U:

```text
P auth logout owned-auth A_ID
```

Require exact frozen logout stdout, exit0, empty stderr; afterward A is absent, G is env-only and U unchanged.

8–9. **Configuration-root contrasts**

Source/local P, declared logical roots `/sandbox/config` and `/sandbox/custom-config`, mapped only into owned fixture paths. Independently reset/seed A/U; retain fixed cwd/XDG recipe:

```text
P auth list --format json
```

Require exact U→G JSON, correct selected configuration/discovery and unchanged accounts.

10–17. **Genuine compiled channels**

In order: latest, dev, beta, next, local, prod, feature/a, feature?a. Version9.8.9, independently seeded A/U and selected configuration/plugin/environment:

```text
SELECTED_BIN auth list --format json
```

Require exact U→G JSON and preserved inventory. Compiled local is distinct from accepted source/local. Do not substitute source service operations or runtime channel variables.

### Oracles, lifecycle and closure

Use the frozen public auth-residual oracle JSON. Compare entire unknown-child/switch/logout streams, including supplied control bytes. No broad normalization. JSON uses exact declared fields/order/indentation/LF. PTY uses approved logical predicates while retaining all raw bytes.

Save each CLI/HTTP result, known status before body reading, partial/read errors, inventory and cleanup before assertions. Keys must never appear in CLI output. Root’s full raw records remain private/hash-bound.

Every case stops only its own service. Independently attempt stop, listener observation, pipe/PTY cleanup and helper cleanup even after an earlier error. Record actual outcomes; do not manufacture successful cleanup fields.

The fixed profile remains16 observations:10 root/channel plus six linked handler observations; unknown-child is the single additional residual. Preserve all16 parameter cells as missing M0.29 work with original variants and M0.24 provenance. M0.32, M0.36 and native parity remain open.

Public clarification for both v1.0.3 briefs: initial authenticated `GET /api/integration` returns `{location, data:[...]}`. Locate G (`owned-auth`) and U (`owned-other`) by `id`; require each entry’s `methods` array to contain an object with `type: "key"`. A key method has no required `id`.

Additional methods are allowed. Do not inspect or execute unused command/OAuth methods. This global inventory check establishes key availability; subsequent declared integration reads remain for credential binding and verification. No additional endpoint or property requirement is introduced.
