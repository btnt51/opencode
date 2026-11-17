# Public declared OpenAI browser facts v1

K contracts at baseline3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a; not new execution.

OBK01: Core integration openai, method chatgpt-browser, label ChatGPT Pro/Plus (browser).
Native namespace OpenAI exists; default managed-OAuth source N/A is separate and
preserves supported explicit/custom-auth ownership.
OBK02: Issuer https://auth.openai.com; client ID app_EMoamEEZ73f0CkXaXp7hrann.
Generated43character verifier, base64url SHA-256 PKCE challenge, independent state.
OBK03: Bind localhost primarily1455. Address-in-use causes best-effort local /cancel,
retry and fallback1457: at most10total attempts on primary (initial1+retry9), then
at most10total on fallback,200ms delays. Not forced IPv4. Final EADDRINUSE:
OpenAI browser login needs local port 1455 or 1457, but both are already in use. Stop the processes using those ports or choose ChatGPT Pro/Plus (headless), then try again.
OBK04: Redirect http://localhost:<selectedPort>/auth/callback; issuer/oauth/authorize
query response_type=code, client_id=<fixedID>, redirect_uri=<selectedredirect>,
scope=openid profile email offline_access, code_challenge=<generatedchallenge>,
code_challenge_method=S256, id_token_add_organizations=true,
codex_cli_simplified_flow=true, state=<generatedstate>, originator=opencode.
Mode auto; instructions: Complete authorization in your browser. This window will close automatically.
OBK05: Callback pathname /auth/callback without method restriction; others404 Not found.
Select error_description ?? error, truthy selected error fails400HTML. Otherwise missing/
empty code yields Missing authorization code; code with wrong state Invalid OAuth state,
also400. Valid code/state200HTML releases code BEFORE exchange;200does not prove exchange.
OBK06: POST https://auth.openai.com/oauth/token, form Content-Type and application
User-Agent; grant_type=authorization_code, code=<callbackcode>, redirect_uri=<same>,
client_id=<fixedID>, code_verifier=<same>. Non-success HTTP Request failed: <status>.
Successful JSON parsed; no separate token-schema diagnostic is declared here.
OBK07: OAuth method chatgpt-browser; access/refresh from access_token/refresh_token,
expiry=currentEpochMs+(expires_in??3600)*1000, no positive-lifetime clamp. Metadata
{accountID} only for truthy extracted ID, otherwise omitted.
OBK08: Decode JWT middle segment as base64url JSON claims; not signature verification.
Within token nullish precedence chatgpt_account_id, namespaced
https://api.openai.com/auth.chatgpt_account_id (namespace key then property),
organizations[0].id. id_token extraction then access_token extraction using nullish
fallback. Empty string can block fallback while metadata omitted. Unusable claims
supply no ID from that token.
OBK09: Refresh POST same endpoint/headers, grant_type=refresh_token,
refresh_token=<storedrefresh>, client_id=<fixedID>. Rebuild browser method/access/
refresh/expiry. New metadata if present replaces old; otherwise retain old. No merge.
OBK10: Shared Core reuses OAuth when expiry strictly > now+300000ms; equality dispatches
applicable refresh. Without a hook stored value returns before threshold comparison.
Successful refresh is persisted after success; failure does not replace stored value.
Literal OpenAI refresh unobserved; headless/model/transport obligations separate.
END_OPENAI_BROWSER_FACTS_V1

## Public projection interface

Literal projection root fields: task, originAuthority{id,path,sha256,accepted,scope},
acceptanceAttempt8, runtimeAttempt7, observation, publicOutcome, publicCallback,
originalErrors{operationError:null,cleanupError:null,cleanupErrors:[]}, scope,newOriginalRuns0.
publicOutcome/publicCallback are ROOT siblings of observation, not nested.
observation: id AUTH_OPENAI, outcome Success, scope_close_ms221, child_exit_code0,
child_reaped/root_removed true; record/result/parent each{path,sha256};
callback_endpoint{address:"::1",family:6,port:1455}.
publicOutcome: _tag Success, mode auto, attemptID, authorizationURL,
redirectURI http://localhost:1455/auth/callback.
publicCallback: probe404.status404, same numeric endpoint; cancelStartedAt/cancelledAt;
refusal.code ECONNREFUSED,error null,same endpoint. Probe/refusal each startedAt/observedAt;
preserve probe→cancel→refusal order. One observed environment, not platform/IPv6 requirement.
Console projection root fields: task,originQualification{id,path,sha256,accepted,scope},
originAggregate{path,sha256},acceptanceAttempt7,cases exactly OC01origin4/OC05origin5,
caseScope,notLiteralOpenAIGrantOrRefresh true,newOriginalRuns0.
Each case executedInCurrentAttempt false; refs result,parent,watch,inputBinding,
isolationProof,lifecycle{path,sha256}; requests,scopeMs,receiverRefusal,operationError,
cleanupErrors,childExitCode,childReaped,rootRemoved preserve accepted meanings.
Facts: ten{id,kind:K,statement,referenceIDs}, classification source_composed,
literalOpenAIBrowserCompletionObserved false,literalOpenAIRefreshObserved false,
familyRosterRef/14IDs/13otherIDs, zero new execution and false whole flags.
Native public projection: namespace OpenAI, existing true, auth and Core accepted
configuration views only; no native OAuth execution claim. Source authority hash-only.

## Authority hashes

EXTERNAL specs/rust-m0r2-external-initial-qualification.json
ad3cd45ba1c8dfdf26046c068dab499908e639d4cd635fa6f44c329274119376
AUTH specs/rust-m0r1-auth-v15-qualification.json
12261c875ca433dd4991863dc3c48ada69c8464e50bb6a68a221bc4a7c30a3c0
AUTH contract specs/rust-m0r1-auth-public-contract.md
2773290f51192567f790a60e12e27a8bca11ce12bafcb469088cadf3304c395a
CONSOLE specs/rust-m0r3-opencode-device-qualification.json
d4b94ba1e5196776ec31ed317612e8b22f82f45e42b8c40abd63dd74be088eb3
SHARED specs/rust-m0r3-shared-key-env-qualification.json
fe06bea80a1ada576dda411d9c3b84a10736576d7b3d6c16ed692452331df7f2
Native reference specs/evidence/rust-m0r2-moonshot-openai-config/reference1.json
f337b5eae682e375c53a326724ba912631d1fbeac510eb5e80b84256403cc4cd
