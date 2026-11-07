# M0C HTTP reconciliation v1.1

M0C01: Immutable baseline 3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a. Inputs packages/protocol/openapi.json and V2_HTTP_API_AUDIT.md. No app modules, dotenv, credentials, user state or network. Workspace changes do not affect output.

M0C02: schema_version=1; baseline:{commit}; sources:[{path,blob}] with Git blob IDs. summary fields openapi_operations,openapi_paths,audit_declared_endpoints,audit_rows,audit_route_rows,audit_non_route_rows,matched,openapi_only,audit_only respectively 136,113,139,140,136,4,134,2,2. matched:[{method,path,operation_id,audit_label,decision}], openapi_only:[{method,path,operation_id}], audit_only:[{method,path,operation_id,audit_label,decision}], audit_non_routes:[{audit_label,decision,notes}], limitations:string[]. Route arrays lexical method/path/operation_id; exact tuple matching. Nonroutes preserve audit order labels086,091,101,136 all Remove with nonempty notes. OpenAPI-only POST /api/experimental/fs/write experimental.fs.write and POST /api/location/reload location.reload. Audit-only GET /api/config/preferences config.preferences and PATCH /api/config/preferences config.updatePreferences. All keys required; deterministic 2-space JSON+LF, no timestamps/checkout paths. Audit labels/ranges are not operation counts.

M0C03: bun --no-env-file <absolute-repo>/rust/tools/reconcile-http.ts [--stdout|--check] [--output <absolute-path>]. Any cwd. Default writes rust/baseline.http.json atomically, empty stdout. Output allowed alone or with check. stdout conflicts with any option. Unknown/duplicate flags, missing output value or relative output => exit2 no writes/stdout. stdout prints artifact only. Check succeeds0 silently without mutation; missing/drift exit1 concise stderr empty stdout no mutation. Other failures exit1 concise stderr empty stdout; failed output preserves destination.

M0C04: limitations distinguish declared snapshots/audit from assembled server, live behavior, consumers and Rust parity. Full M0 remains open.

M0C05: deterministic public e2e, strict Bun tool typecheck, existing inventory/behavior byte checks, CI generator check/e2e, canonical root bun run check. No provider calls.

Tester owns only rust/e2e/test_m0c_http.py; do not read production sources. Test plan first. Verify counts, sets, ordering, schema, determinism across cwd, paths with spaces, check mtime preservation, errors and failed output. Optional independent temporary Git fixture for workspace independence, never modify actual repo inputs. Run from rust/: PYTHONPATH=e2e python3 -m unittest test_m0c_http. Bun /home/btnt51/.bun/bin/bun, Python stdlib. Return public failures only.

## v1.1 analyst amendment

M0C05 test operation: honor absolute OPENCODE_BUN when configured. Invalid configured value fails clearly without fallback; when unset local discovery/fallback is allowed. CI supplies OPENCODE_BUN. No production CLI change.
M0C02 tests explicitly assert every required top-level/nested field, sources length2, matched134, openapi_only2, audit_only2, audit_non_routes4 alongside summary values and specified entries. Additional metadata allowed.
M0C04 tests explicitly assert limitations convey that declarations do not prove assembled-runtime/live behavior or Rust parity and full M0 remains open.
