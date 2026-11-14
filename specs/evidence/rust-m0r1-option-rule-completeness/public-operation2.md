# M0.29.r07 public operation v1.1 — attempt2

Read revised paired public tester brief v1.1; return any plan adjustment, then wait for final-file notice.
Current candidate is map2/sources2. Map1/check1 and failed-history1 preserve failed attempt1;
no public QA was completed on that candidate. Verify MAP01–05 across all76/250/381 IDs,
all six applicability bindings and both accepted profile joins. Explicit artifact-specific
value mapping covers11 inputs;370 retain selected_value. Exact source pointers remain unchanged.
Use manual standard readers/hash commands (cat/sed/rg/sha256sum/python3 -m json.tool).
No validator snippets/programs/apps/new tests. Follow ONLY exact absolute allowlist below;
embedded source/private/raw/provenance paths outside it are opaque. Shared workspace is
not strict OS isolation. Distinct IDs with duplicate argv remain distinct.
Historical pending/candidate flags are not new failures or new acceptance; linked final
qualifications govern their own scope. Report first actual mismatch and STOP.

## Exact absolute public allowlist

- `/home/btnt51/ai/opencode/specs/rust-m0r1-option-rule-completeness-tester-brief.md`
- `/home/btnt51/ai/opencode/specs/evidence/rust-m0r1-option-rule-completeness/map2.json`
- `/home/btnt51/ai/opencode/specs/evidence/rust-m0r1-option-rule-completeness/sources2.json`
- `/home/btnt51/ai/opencode/specs/evidence/rust-m0r1-option-rule-completeness/navigation2.md`
- `/home/btnt51/ai/opencode/specs/evidence/rust-m0r1-option-rule-completeness/public-operation2.md`
- `/home/btnt51/ai/opencode/specs/evidence/rust-m0r1-option-rule-completeness/failed-history1.json`
- `/home/btnt51/ai/opencode/specs/evidence/rust-m0r1-option-rule-completeness/map1.json`
- `/home/btnt51/ai/opencode/specs/evidence/rust-m0r1-option-rule-completeness/mechanical-check1.json`
- `/home/btnt51/ai/opencode/specs/evidence/rust-m0r1-option-rule-completeness/mechanical-check2.json`
- `/home/btnt51/ai/opencode/specs/rust-m0r1-option-def-inventory.json`
- `/home/btnt51/ai/opencode/specs/rust-m0r1-cli-profile-matrix.json`
- `/home/btnt51/ai/opencode/specs/fixtures/rust-m0r1-option-rules/ledger.json`
- `/home/btnt51/ai/opencode/specs/evidence/rust-m0r1-option-rules-profile/corpus1.json`
- `/home/btnt51/ai/opencode/specs/evidence/rust-m0r1-connections-profile/corpus1.json`
- `/home/btnt51/ai/opencode/specs/rust-m0r1-option-tui-parameter-qualification.json`
- `/home/btnt51/ai/opencode/specs/evidence/rust-m0r1-option-tui-parameters/coverage-attempt4.json`
- `/home/btnt51/ai/opencode/specs/rust-m0r1-option-api-parameter-qualification.json`
- `/home/btnt51/ai/opencode/specs/rust-m0r1-option-api-parameter-public-coverage.json`
- `/home/btnt51/ai/opencode/specs/rust-m0r1-option-mini-parameter-qualification.json`
- `/home/btnt51/ai/opencode/specs/evidence/rust-m0r1-option-mini-parameters/coverage-attempt4.json`
- `/home/btnt51/ai/opencode/specs/rust-m0r1-option-pair-parameter-qualification.json`
- `/home/btnt51/ai/opencode/specs/evidence/rust-m0r1-option-pair-parameters/coverage-attempt4.json`
- `/home/btnt51/ai/opencode/specs/rust-m0r1-option-plugin-add-parameter-qualification.json`
- `/home/btnt51/ai/opencode/specs/evidence/rust-m0r1-option-plugin-add-parameters/coverage-attempt1.json`
- `/home/btnt51/ai/opencode/specs/rust-m0r1-option-plugin-check-parameter-qualification.json`
- `/home/btnt51/ai/opencode/specs/evidence/rust-m0r1-option-plugin-check-parameters/coverage-attempt1.json`
- `/home/btnt51/ai/opencode/specs/rust-m0r1-option-plugin-list-parameter-qualification.json`
- `/home/btnt51/ai/opencode/specs/evidence/rust-m0r1-option-plugin-list-parameters/coverage-attempt1.json`
- `/home/btnt51/ai/opencode/specs/rust-m0r1-option-plugin-remove-parameter-qualification.json`
- `/home/btnt51/ai/opencode/specs/evidence/rust-m0r1-option-plugin-remove-parameters/coverage-attempt1.json`
- `/home/btnt51/ai/opencode/specs/rust-m0r1-option-plugin-update-parameter-qualification.json`
- `/home/btnt51/ai/opencode/specs/evidence/rust-m0r1-option-plugin-update-parameters/coverage-attempt2.json`
- `/home/btnt51/ai/opencode/specs/rust-m0r1-option-run-parameter-qualification.json`
- `/home/btnt51/ai/opencode/specs/evidence/rust-m0r1-option-run-parameters/coverage-attempt4.json`
- `/home/btnt51/ai/opencode/specs/rust-m0r1-option-serve-hostname-parameter-qualification.json`
- `/home/btnt51/ai/opencode/specs/evidence/rust-m0r1-option-serve-hostname-parameters/coverage-attempt2.json`
- `/home/btnt51/ai/opencode/specs/rust-m0r1-option-serve-port-parameter-qualification.json`
- `/home/btnt51/ai/opencode/specs/evidence/rust-m0r1-option-serve-port-parameters/coverage-attempt1.json`
- `/home/btnt51/ai/opencode/specs/rust-m0r1-option-serve-cors-parameter-qualification.json`
- `/home/btnt51/ai/opencode/specs/evidence/rust-m0r1-option-serve-cors-parameters/coverage-attempt4.json`
- `/home/btnt51/ai/opencode/specs/rust-m0r1-option-serve-service-parameter-qualification.json`
- `/home/btnt51/ai/opencode/specs/evidence/rust-m0r1-option-serve-service-parameters/coverage-attempt1.json`
- `/home/btnt51/ai/opencode/specs/rust-m0r1-option-serve-stdio-parameter-qualification.json`
- `/home/btnt51/ai/opencode/specs/evidence/rust-m0r1-option-serve-stdio-parameters/coverage-attempt1.json`
- `/home/btnt51/ai/opencode/specs/rust-m0r1-option-service-parameter-qualification.json`
- `/home/btnt51/ai/opencode/specs/rust-m0r1-option-service-parameter-public-coverage.json`
- `/home/btnt51/ai/opencode/specs/rust-m0r1-option-session-parameter-qualification.json`
- `/home/btnt51/ai/opencode/specs/evidence/rust-m0r1-option-session-parameters/coverage-attempt3.json`
- `/home/btnt51/ai/opencode/specs/rust-m0r1-option-uninstall-keep-config-parameter-qualification.json`
- `/home/btnt51/ai/opencode/specs/evidence/rust-m0r1-option-uninstall-keep-config-parameters/coverage-attempt1.json`
- `/home/btnt51/ai/opencode/specs/rust-m0r1-option-uninstall-keep-data-parameter-qualification.json`
- `/home/btnt51/ai/opencode/specs/evidence/rust-m0r1-option-uninstall-keep-data-parameters/coverage-attempt1.json`
- `/home/btnt51/ai/opencode/specs/rust-m0r1-option-uninstall-dry-run-parameter-qualification.json`
- `/home/btnt51/ai/opencode/specs/evidence/rust-m0r1-option-uninstall-dry-run-parameters/coverage-attempt1.json`
- `/home/btnt51/ai/opencode/specs/rust-m0r1-option-uninstall-force-parameter-qualification.json`
- `/home/btnt51/ai/opencode/specs/evidence/rust-m0r1-option-uninstall-force-parameters/coverage-attempt1.json`
- `/home/btnt51/ai/opencode/specs/rust-m0r1-option-upgrade-target-parameter-qualification.json`
- `/home/btnt51/ai/opencode/specs/evidence/rust-m0r1-option-upgrade-target-parameters/coverage-attempt3.json`
- `/home/btnt51/ai/opencode/specs/rust-m0r1-option-upgrade-method-parameter-qualification.json`
- `/home/btnt51/ai/opencode/specs/evidence/rust-m0r1-option-upgrade-method-parameters/full-method-contracts10.json`
- `/home/btnt51/ai/opencode/specs/rust-m0r1-option-rules-profile-qualification.json`
- `/home/btnt51/ai/opencode/specs/rust-m0r1-connections-profile-qualification.json`
- `/home/btnt51/ai/opencode/specs/rust-m0r1-option-dispatch-qualification.json`
- `/home/btnt51/ai/opencode/specs/rust-m0r1-option-readonly-qualification.json`
- `/home/btnt51/ai/opencode/specs/rust-m0r1-option-mcp-add-parameter-qualification.json`
- `/home/btnt51/ai/opencode/specs/rust-m0r1-option-mcp-name-parameter-qualification.json`
- `/home/btnt51/ai/opencode/specs/rust-m0r1-option-auth-parameter-qualification.json`
- `/home/btnt51/ai/opencode/specs/rust-m0r1-option-auth-mcp-parameter-closeout.json`
- `/home/btnt51/ai/opencode/specs/evidence/rust-m0r1-option-def-inventory/acceptance.json`

## Handoff identities

- `map2.json`: `b991ab4777c01486db0591c96f7de875c535ba240045e31e50657666a16ded4c`
- `sources2.json`: `219891d4897ab6c2493b4730253740b3f73f893b93fc894d0557c2306277cfaa`
- `failed-history1.json`: `e72fede867df822b8b1ac90c85ebf5c46b2fa470ebe6f72daac93912e0e1d59e`
