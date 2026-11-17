# Implementation brief v1 — M0.32.r03.provider-opencode.device

Attempt1/14 reserved after ledger/alias/path-history reconciliation. Production and
accepted-helper edits NONE. New tests only rust/e2e/tests/opencode-device-lifecycle/;
coordinator owns qualification/reference/evidence under rust-m0r3-opencode-device-*.

OC01: owned device pending once→success, exact account/activeconnection, validresolve
without HTTP, public expiry mutation, literal refresh→replacement persistence sameID.
OC02: device-code500→Integration.Authorization, no credential.
OC03: grantaccess_denied→failedstatus/exactmessage, no user/org/config or credential.
OC04: unknown org→user/org reads then failed, no persistence/config.
OC05: successful login then expired refresh500→Authorization; exact expired value,
identity/label/activeconnection retained.
OC06: javascript verification URL→beginAuthorization/exactmessage, no token/credential.
Six cases21requests (7/1/2/4/6/1). Named missingN is literal Core refresh dispatch→wire→
replacement persistence and failed-refresh retention; old genericAuth did not observe it.

Reuse accepted Local process/isolation/cleanup API and selected EXTERNAL generic
watch/marker/parent APIs by immutable hashes; no copying/rebuilding their machinery,
no case-specific External runner/validator reuse. New code: Console receiver, cases,
result validator and thin orchestration. Bounds child45/native270/overall300/scope10.
Public operation v1 plus v1a/v1b settle exact DTO/API/phaseclocks/strict/receipt protocol.

Strict types, owned AST/Bun transpilerparse, helper/probe reuse, immutable readiness,
six isolated cases/21requests, actual receiverstop/TCP/scope/exit/reap/root evidence,
canonical check and review required. First unexpected failedgate ends attempt. No
cloud/user credentials/model operations. Only this leaf accepted; r03/M032/Epicfalse.
