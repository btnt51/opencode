# Public headless declared facts v1

All10facts K, baseline3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a, no new execution.
OHK01: Core openai/chatgpt-headless, label ChatGPT Pro/Plus (headless), issuer
https://auth.openai.com, clientID app_EMoamEEZ73f0CkXaXp7hrann. No local callback
listener. Native OpenAI and browser applicability remain separate.
OHK02: POST https://auth.openai.com/api/accounts/deviceauth/usercode with JSON
Content-Type/application User-Agent and body {"client_id":"app_EMoamEEZ73f0CkXaXp7hrann"}.
Uses device_auth_id,user_code,interval. Non-success Request failed: <status>.
JSON parsed, no separately declared runtime device-response-schema diagnostic.
OHK03: Mode auto; URL https://auth.openai.com/codex/device; instructions Enter code: <user_code>.
Interval=max(Number.parseInt(interval)||5,1)*1000ms, parseInt without explicit radix.
Parsed0/failure uses5s, negative clamps1s.
OHK04: First poll immediate. POST https://auth.openai.com/api/accounts/deviceauth/token,
JSON headers/User-Agent, body {"device_auth_id":"<device_auth_id>","user_code":"<user_code>"}.
HTTP403/404 sleeps interval+3000ms then repeats. No JSON error-string pending or
slow_down handling inferred.
OHK05: Other non-success polling HTTP fails Device authorization failed: <status>.
Success parses authorization_code and code_verifier then separate exchange. No
specific malformed-success-response diagnostic declared.
OHK06: POST https://auth.openai.com/oauth/token, form Content-Type/application UA;
grant_type=authorization_code, code=<authorization_code>,
redirect_uri=https://auth.openai.com/deviceauth/callback, client_id=<fixedID>,
code_verifier=<returnedcode_verifier>. Non-success Request failed: <status>.
OHK07: OAuth method chatgpt-headless, access/refresh from access_token/refresh_token,
expiry=currentEpochMs+(expires_in??3600)*1000, no positive-lifetime clamp. Metadata
{accountID} only when extracted ID truthy.
OHK08: JWT middle segment base64url JSON decode, not signature verification. Within
token nullish precedence top-level chatgpt_account_id, namespaced key
https://api.openai.com/auth then property chatgpt_account_id, organizations[0].id.
id_token extraction before access_token using nullish fallback. Empty-string versus
absent values retain exact nullish semantics.
OHK09: Refresh POST same token endpoint/form headers: grant_type=refresh_token,
refresh_token=<storedrefresh>, client_id=<fixedID>. Reconstruct headless method/access/
refresh/expiry. New metadata replaces old when present; otherwise old retained.
Core reuses expiry strictly > now+300000ms; otherwise applicable successful refresh
persisted after success; failure does not replace stored value.
OHK10: Method supplies no custom expiresAt or independent polling timeout. Shared Core
created attempt default lifetime10minutes; pending/non-persisting expiry check
expires<=now closes attempt scope, not exact wall-clock network timeout. Requests
receive cancellation signals, no additional fixed HTTP timeout declared here.
Auth O03 is generic attempt-expiry N, not literal headless timing/stored-token renewal.
END_OPENAI_HEADLESS_FACTS_V1

## Projection contract (forthcoming public evidence views)

facts-v1:10{id,kind:K,statement,referenceIDs}, task,baseline,classification source_composed,
literalOpenAIHeadlessObserved false,literalOpenAIHeadlessRefreshObserved false,
authorities/reuse/limits/familyRosterRef,zero newOriginalRuns/newRuntimeTests,
whole_r03_accepted/whole_M032_accepted/whole_epic_accepted false.
accepted-shared-projection1 ROOT: task,auth,console,notLiteralOpenAIHeadless true,newOriginalRuns0.
auth.originQualification{path,sha256,accepted,scope}; auth.cases exactly O01/O02/O03/O04/O05/I07.
Each {caseID,kind:N,scope,reference,cliResults}. Reference{path,sha256,member,
memberSha256,pointer} hashes accepted archive bytes; pointer addresses uncompressed
JSON member, not archive/qualification. Archive HASH ONLY for public QA.
member m0r1-auth-runtime-v15-r4.report.json
memberSha256 a61f52ea6270068dffd085060838cbccef87e511b27aab96ceaf55d3ad0cdf37.
O01 /cases/58 steps O01-004 exits[0]; O02 /cases/59 O02-004 exits[1];
O03 /cases/60 O03-004 exits[1]; O04 /cases/61 O04-004 exits[0];
O05 /cases/62 O05-004 exits[0]; I07 /cases/81 I07-001,I07-002 exits[0,0].
cliResults items {stepID,exitCode,signal:null,timedOut:false,outputLimited:false}.
Scopes: O01/O05 generic auto/code persistence; O02 callback rejection/noaccount;
O03 authorization-attempt expiry; O04 pendingcancel; I07 cross-invocation persistence.
Exit metadata alone does not establish meaning; accepted public case contract binds it.
console.originQualification{path,sha256,accepted,scope},originAggregate{path,sha256},
acceptanceAttempt7,cases exactly OC01origin4/OC05origin5, executedInCurrentAttempt false.
Case fields preserve result/parent/watch/inputBinding/isolationProof/lifecycle refs,
requests/scopeMs/refusal/errors/exit/reap/rootcleanup; scope is bounded shared-Core N.
No observation/publicCallback/headless literal listener exists in this projection.
accepted-native-projection1 ROOT: task,namespace OpenAI,existing true,nativeProfileID
provider:OpenAI,originReference{path,sha256},pointers.auth /profiles/1/auth,
pointers.Core /profiles/1/Core,auth,Core,scope. Accepted config K only, no newexecution.

## Authority hashes

specs/rust-m0r1-auth-v15-qualification.json
12261c875ca433dd4991863dc3c48ada69c8464e50bb6a68a221bc4a7c30a3c0
specs/rust-m0r1-auth-public-contract.md
2773290f51192567f790a60e12e27a8bca11ce12bafcb469088cadf3304c395a
specs/rust-m0r3-opencode-device-qualification.json
d4b94ba1e5196776ec31ed317612e8b22f82f45e42b8c40abd63dd74be088eb3
specs/evidence/rust-m0r3-opencode-device/runtime-aggregate7.json
67e4f4d675556a76997cae5c51ca01b8c48dba9f58d742f818827154b7ea2722
specs/rust-m0r3-shared-key-env-qualification.json
fe06bea80a1ada576dda411d9c3b84a10736576d7b3d6c16ed692452331df7f2
specs/evidence/rust-m0r2-moonshot-openai-config/reference1.json
f337b5eae682e375c53a326724ba912631d1fbeac510eb5e80b84256403cc4cd
specs/evidence/rust-m0r1-auth-v15/result.tar.gz
de37fd8f03df415d6436c917dbe3def2c50de6e5f382c41e0e502d4c24ef4ec3
