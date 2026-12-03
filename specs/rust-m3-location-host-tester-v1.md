# M3.11.location-host public tester brief v1.0

Worktree /home/btnt51/ai/opencode/rust/target/continuation-worktree. Only own rust/e2e/tests/m3-location-host/test_location_host.py. Return plan first. Use existing public e2e fixtures, own temporary profiles/directories, local scripted provider, unique OPENCODE_RUST_HTTP_TOKEN. Remove provider API keys. Read matching test skill if applicable. Coordinator runs tests.

LH-R01. Provided OPENCODE_RUST_BIN, OPENCODE_BUN, OPENCODE_BRIDGE_HOST. Launch:
```sh
"$OPENCODE_RUST_BIN" serve --db "$PROFILE/state.sqlite" --directory "$A" \
  --locations-config "$PROFILE/locations.json" --base-url "$PROVIDER_URL" \
  --model fixture-default --bun "$OPENCODE_BUN" --host "$OPENCODE_BRIDGE_HOST" \
  --port 0 --step-accounting logical --max-steps 3 --tool-policy none
```

Ready response gives URL. POST /experimental/m2/command, Authorization: Bearer TOKEN, JSON body. Config {"version":1,"locations":[...]} lists entries with required absolute existing directory and optional model, toolPolicy, permissionConfig, maxSteps inheriting CLI. Include default --directory. Invalid manifest (e.g. duplicate directory or unknown key) -> startup INVALID_ARGUMENTS. No --tui-compat.

LH-R02. One server; A=fixture-A/read, B=fixture-B/question. Create sA without location, sB via {"id":"create-B","op":"session.create","sessionID":"sB","location":{"directory":"/abs/B"}}; result {"sessionID":"sB"}. Ordinary session.prompt (sessionID,itemID,text) A→B→A. Provider observes corresponding model and tool catalogs, returns plain text. session.awaitIdle/history show correct completed sessions. Repeat create sB with allowed A: still B. After close/reopen with same config, B still uses fixture-B without recreate.

LH-R03. Separate case, one server, both read. A/marker.txt=ONLY_A; B/marker.txt=ONLY_B. Each permissionConfig is a local JSON file {"projectID":"owned-A","agentRules":[{"action":"read","resource":"marker.txt","effect":"deny"}]}; B has owned-B and allow. Provider requests only read({"path":"marker.txt"}). A→B→A yields PERMISSION_DENIED, ONLY_B, PERMISSION_DENIED. No marker in A result, no ONLY_A in B. Observe public history/events and next provider context if present; unchanged files.

LH-R04. While A provider request held, concurrent session.resume for A joins same period, one request, waiters settle when released. Unknown directory at create -> HTTP 400 error.code INVALID_REQUEST, unknown Session afterward, no provider work. After saving B, close, exclude B from manifest -> startup DIRECTORY_MISMATCH without provider work. Single-directory mode remains compatible.

Run from product rust/:
```sh
python3 -m unittest discover -s e2e/tests/m3-location-host -p test_location_host.py -v
python3 -m unittest discover -s e2e/tests/m3-session-location -p test_placement.py -v
PYTHONPATH=e2e python3 -m unittest test_m3c_execution.M3CExecutionTests.test_resume_joins_selected_period_and_returns_after_settlement -v
```
