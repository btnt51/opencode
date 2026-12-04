# M3.04.control-admission — public tester supplement v1.3

CA-R02/03, shared M3.04.r03, attempt 7. All CA-R01–04 outcomes in v1.2 apply with the following supported entry points.

Single-location V2 uses --tui-compat on without a manifest, Basic opencode:<token>, POST /api/session with {id,location:{directory}}, then GET /api/session/:id. Its control endpoints, inbox list shape and statuses match v1.2.

For multiple locations, launch --locations-config with no --tui-compat. Send JSON POST /experimental/m2/command with Bearer authentication. Commands have id and op. Verify correlated id, ok:true and result. For instance session.create {sessionID:"sB",location:{directory:"/abs/B"}} returns result.sessionID. Use a second Session in A and verify B's own model via its local provider request. Distinct directories/models and pending order must survive restart. Existing m3-location-host helper exposes these public operations.

session.move {sessionID,directory,delivery?} and session.compact {sessionID,itemID?,delivery?} return typed result {id,sessionID,type,payload,delivery,time:{created}}. Default steer; move ID generated. session.inbox.list control entries carry itemID,type,payload,delivery,time. Regular User/Synthetic entries keep prior fields. Native session.inbox.update/cancel use itemID. Check subdirectory resolution from B, project identity/alias/allowlist/invalid destination in normal manifest profile; inspect the native typed receipts. Test both A and B including reopen, catalog/model isolation, and guard against crossed Session ownership. The old unsupported combination --tui-compat on --locations-config still exits before ready. Existing retained guard proof can be rerun.

The closed-profile selector and held-span scenarios may use V2 single-location. Cancel the second distinct control while the span is held. Duplicate compact is the same singleton. Verify equality of the library selector object to the full pending item from the public API; selector proves selection only.
