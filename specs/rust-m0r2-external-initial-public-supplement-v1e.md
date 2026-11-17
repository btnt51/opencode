# Public operation supplement v1e — EX01–06

All expected outcomes remain unchanged. The CLI accepts a positive --attempt N with
--check or --run. Reserved attempt3 commands:
```text
python3 launcher.py --check --attempt 3
python3 launcher.py --run --attempt 3
```
Derive every attempt-specific receipt, expected attempt field, stage directory and
runtime directory from that value. Use strict3.json, adapter-regression3.json and
/tmp/opencode-external-initial/story1-005/attempt3/runtime. Preserve old evidence.
Both scaffold and readiness use all five pinned baseline link targets in v1d.

--check is host-safe. Parse each owned TS/JS input without evaluating it via Bun
--eval with absolute OWN_PARSE_INPUT supplied only to the parse process:
```js
const input = process.env.OWN_PARSE_INPUT
if (!input) throw new Error("OWN_PARSE_INPUT is required")
new Bun.Transpiler({ loader: "ts" }).transformSync(await Bun.file(input).text())
```
Use loader js for owned JavaScript modules. No target module imports or Original
execution. Retain parser stdout/stderr, exit status and input hashes before failure
handling. --run requires matching current-hash PASS readiness and a fresh isolation
proof before targets. Normal target child environment remains unchanged.
