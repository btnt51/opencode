# Public Snowflake browser declared facts v1

Twelve K facts, baseline3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a; no new execution.
SFK01: Core snowflake-cortex/browser, label Login with Snowflake (External Browser).
Required account form, optional role. Separate pasted PAT/bearer methods and environment
SNOWFLAKE_CORTEX_TOKEN/SNOWFLAKE_CORTEX_PAT. SNOWFLAKE_ACCOUNT configures account/endpoint,
not a token.
SFK02: Account normalization trims strings, removes leading HTTP(S) prefix case-insensitively,
all trailing slashes, then trailing .snowflakecomputing.com case-insensitively. Non-string
becomes empty. String normalization, not arbitrary URL validation. Missing normalized
authorization/token account: Snowflake account is required.
SFK03: Issuer always https://<normalizedAccount>.snowflakecomputing.com; clientID
LOCAL_APPLICATION. Model baseURL does not change issuer. Role trimmed.
SFK04: Generate PKCE/state, bind127.0.0.1 ephemeral port, redirect http://127.0.0.1:<port>/.
Missing numeric address: Missing OAuth callback port. <issuer>/oauth/authorize query
client_id,response_type=code,redirect_uri,state,code_challenge,code_challenge_method=S256.
SFK05: Scope refresh_token without role. Role matching ^[-_A-Za-z0-9]+$ adds
session:role:<role>; otherwise session:role-encoded:<encodeURIComponent(role)>.
URL query encoding applied afterward. Mode auto; instructions:
Complete Snowflake sign-in in your browser.
SFK06: Callback pathname / without method restriction; other paths404. State mismatch
first Invalid OAuth state; otherwise truthy error_description, error, or missing/empty
code supplies error. Missing code: Missing authorization code. Error400HTML, valid
code/state200HTML releases code BEFORE exchange. No trimmed-code requirement.
SFK07: POST <issuer>/oauth/token-request URL-form, JSON Accept/User-Agent and Basic auth
from UTF-8 LOCAL_APPLICATION:LOCAL_APPLICATION. Initial form grant_type=authorization_code,
code=<callbackcode>,redirect_uri=<same>,code_verifier=<same>,client_id=LOCAL_APPLICATION.
SFK08: Nonempty access_token, optional string refresh_token and numeric expires_in.
Select truthy returned refresh_token, else request form refresh_token. Neither truthy:
Snowflake token response did not include refresh_token. Initial grant requires returned
token; refresh may retain old token.
SFK09: OAuth/browser access/selected refresh, expiry=currentEpochMs+(expires_in??600)*1000,
metadata {account:<normalizedaccount>}, no positive-lifetime clamp. Non2xx:
Snowflake token request failed (<status>): <response text>
No invented separate token-schema diagnostic.
SFK10: Environment selection TOKEN??PAT exactly; empty TOKEN masks PAT. Refresh bypass
only if selected value truthy: return saved OAuth unchanged even expired. Otherwise
normalized stored metadata.account and grant_type=refresh_token,refresh_token=<stored>,
client_id=LOCAL_APPLICATION. Bypass does not replace stored credential by env token.
SFK11: Endpoint account nullish precedence SNOWFLAKE_ACCOUNT, then active saved key
configuration.account/metadata.account or OAuth metadata.account, then configured
account; normalize afterward. Empty defined values may block fallback. Endpoint/model
settings separate from observed OAuth acquisition/model discovery.
SFK12: Core OAuth reuse strictly >now+300000ms, else applicable refresh, persist only
success. Env bypass may return/persist unchanged expired value. Separate retry rule
only401 on attempt2, no truthy selected env token, saved browser OAuth: refresh/persist
then immediate retry. These are K, not literal Snowflake retry/rotation. No automatic
credential removal established.
END_SNOWFLAKE_BROWSER_FACTS_V1

## Public artifact interface

Facts: task,baseline,classification source_composed,literalSnowflakeCompletionObserved/
literalSnowflakeRefreshObserved/literalSnowflakeEnvBypassObserved false,12K{id,kind,statement,
referenceIDs},authorities/reuse/familyRosterRef/publicRosterProjection/limits,zero
newOriginalRuns/newRuntimeTests,whole_r03_accepted/whole_M032_accepted/whole_epic_accepted false.
Literal projection ROOT task,originAuthority,acceptanceAttempt8,runtimeAttempt7,
observation,publicOutcome,publicCallback,originalErrors,scope,newOriginalRuns0.
publicOutcome/publicCallback are observation siblings, not nested. Observation
AUTH_SNOWFLAKE scope244ms, child exit0/reaped/root removed, historical endpoint
127.0.0.1/family4/44685; probe404, cancellation, same-endpoint ECONNREFUSED. Preserve
exact record/result/parent hashes. Historical port not fixed future requirement.
Console projection acceptance7,cases exactly OC01origin4/OC05origin5, executedInCurrentAttempt
false, refsresult/parent/watch/inputBinding/isolationProof/lifecycle and bounded scopes.
No literal Snowflake effects inferred.
ID projection originInventory{path,sha256},familyIDs14,nativeProfileIDs43,
retainedOtherFamilyIDs13,scope ID-only projection. Raw inventory HASH ONLY.
Compatibility projection dedicatedNativeSnowflakeListed false,genericCompatibility
{nativeProfileID:provider:OpenAICompatible,declaredID:openai-compatible,
catalogRouteID:snowflake-cortex,classification:source_applicability},
originReference{path,sha256,pointer}. Public QA never decodes raw source-bearing rows;
coordinator/reviewer verifies projection fidelity.

## Authority hashes

specs/rust-m0r2-external-initial-qualification.json
ad3cd45ba1c8dfdf26046c068dab499908e639d4cd635fa6f44c329274119376
specs/rust-m0r1-auth-v15-qualification.json
12261c875ca433dd4991863dc3c48ada69c8464e50bb6a68a221bc4a7c30a3c0
specs/rust-m0r1-auth-public-contract.md
2773290f51192567f790a60e12e27a8bca11ce12bafcb469088cadf3304c395a
specs/rust-m0r3-opencode-device-qualification.json
d4b94ba1e5196776ec31ed317612e8b22f82f45e42b8c40abd63dd74be088eb3
specs/rust-m0r3-shared-key-env-qualification.json
fe06bea80a1ada576dda411d9c3b84a10736576d7b3d6c16ed692452331df7f2
