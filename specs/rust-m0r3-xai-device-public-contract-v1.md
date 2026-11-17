# Public XAI device declared facts v1

Twelve K, baseline3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a, no new execution.
XDK01: Core xai/device, label SuperGrok Subscription. Issuer https://auth.x.ai/oauth2,
clientID b1a00492-073a-47ea-816f-4c329264a828. Native XAI separate; browser→device
stored-credential migration not accepted here.
XDK02: POST <issuer>/device/code, form Content-Type, JSON Accept/application UA,
client_id=<fixedID>,scope=openid profile email offline_access grok-cli:access api:access,
referrer=opencode. Device schema strings device_code/user_code/verification_uri,
optional string verification_uri_complete and numeric expires_in/interval.
XDK03: Mode auto, URL=verification_uri_complete??verification_uri, empty/nullish
semantics preserved. Instructions Open <verification_uri> on any device and enter code: <user_code>.
No extra verification-URL scheme validation declared.
XDK04: positiveSeconds uses finite numeric>0, else supplied fallback. Positive device
expires_in gives expiresAt=authorization-created-time+lifetime*1000; absent/nonpositive
omits expiresAt, leaves shared Core default attempt lifetime.
XDK05: Poll deadline=poll-start+positiveSeconds(device.expires_in,300)*1000. Before
each request now>=deadline fails xAI device authorization timed out. Loop-boundary
check, not fixed in-flight request timeout.
XDK06: First poll immediate. POST <issuer>/token same headers,
grant_type=urn:ietf:params:oauth:grant-type:device_code,client_id=<fixedID>,device_code=<code>.
Initial interval=max(positiveSeconds(device.interval,5)*1000,1000)ms.
XDK07: Successful HTTP polling decodes token schema. Non-success parses optional
string error/error_description. authorization_pending sleeps interval+3000ms, keeps
interval. slow_down increases interval5000ms and sleeps newinterval+3000ms, retaining
increased interval. access_denied/authorization_denied: xAI device authorization was denied.
expired_token: xAI device code expired - please re-run login. Other:
xAI device token exchange failed (<status>), plus : <detail> if nullish-selected
error_description/error truthy. HTTP200error body is not non-success polling branch.
XDK08: Device-init/refresh non-success xAI request failed (<status>), plus : <response text>
if nonempty. Success JSON/schema decoded. No additional fixed invalid-response string.
XDK09: Token string access_token, optional string refresh_token/numeric expires_in.
Refresh token uses nullish previous fallback; falsy selected value fails
xAI token response is missing refresh_token. Refresh omission may reuse old token,
explicit empty string fails; initial no previous fallback.
XDK10: OAuth/device access/selectedrefresh/calculatedexpiry; initial metadata absent,
refresh preserves old metadata. Truthy expires_in: now+positiveSeconds(expires_in,3600)*1000.
Else decode access-token middle-segment base64url JSON, truthy numeric exp*1000;
absent/unusable/falsy exp defaults now+3600000ms. No signature verification/positive
JWT expiry validation/general lifetime clamp established.
XDK11: Refresh POST <issuer>/token same headers, grant_type=refresh_token,
refresh_token=<stored>,client_id=<fixedID>. Device methodID, selected refresh fallback,
metadata retained. Core reuses OAuth strictly >now+300000ms; otherwise success persisted,
failure retains previous stored value.
XDK12: Shared attempt expiry distinct from provider poll deadline. Auth O03 generic
attempt-expiry N, not literal XAI deadline. Requests get cancellation signals; literal
XAI init/poll/expiry/refresh unobserved. Browsermigration/transport/WebSocket/model separate.
END_XAI_DEVICE_FACTS_V1

## Public artifact interface

Facts task,baseline,classification source_composed,literalXAIDeviceObserved false,
literalXAIRefreshObserved false,browserMigrationAccepted false,12K{id,kind,statement,
referenceIDs},authorities/reuse/familyRosterRef/publicRosterProjection/limits,zero
newOriginalRuns/newRuntimeTests,whole_r03_accepted/whole_M032_accepted/whole_epic_accepted false.
Shared projection ROOT task,auth,console,notLiteralXAIDevice true,newOriginalRuns0.
auth.originQualification acceptedref, auth.cases exactly O01/O02/O03/O04/O05/I07
{caseID,kind,scope,reference,cliResults}. Sanitized accepted archive/report reference
metadata and CLI fields retain generic meanings. No literal XAI case/callback expected.
console.acceptanceAttempt7,cases exactly OC01origin4/OC05origin5, executedInCurrentAttempt
false, accepted result/parent/watch/inputBinding/isolationProof/lifecycle refs and scopes.
Native namespace XAI,existing true,nativeProfileID provider:XAI,originReference{path,sha256},
pointers.auth /profiles/0/auth,pointers.Core /profiles/0/Core,auth,Core,scope source-only.
Roster originInventory{path,sha256},familyIDs14,nativeProfileIDs43,retainedOtherFamilyIDs13,
scope ID-only projection. Raw sources/roster/report archive HASHONLY; coordinator/
reviewer verifies canonical projection fidelity.

## Authority hashes

specs/rust-m0r1-auth-v15-qualification.json
12261c875ca433dd4991863dc3c48ada69c8464e50bb6a68a221bc4a7c30a3c0
specs/rust-m0r1-auth-public-contract.md
2773290f51192567f790a60e12e27a8bca11ce12bafcb469088cadf3304c395a
specs/rust-m0r3-opencode-device-qualification.json
d4b94ba1e5196776ec31ed317612e8b22f82f45e42b8c40abd63dd74be088eb3
specs/rust-m0r3-shared-key-env-qualification.json
fe06bea80a1ada576dda411d9c3b84a10736576d7b3d6c16ed692452331df7f2
specs/evidence/rust-m0r2-xai-zai-config/reference3.json
078be68e695343d91063b0dc4b6a4d7241ff88b3eb9e24e9c992220cb981ea22
