# Core Snowflake browser lifecycle — bounded reference

Twelve K facts and eight reused N. Source_composed; no new Original/runtime or literal
Snowflake token exchange/refresh/env-bypass/retry qualification. Account normalization,
fixed issuer and nullish/truthy bypass rules remain source claims. Native generic
source/catalog applicability and Core OAuth separate. Broader flags false.

- SFK01 (K): Core snowflake-cortex/browser, label Login with Snowflake (External Browser). Required account form, optional role. Separate pasted PAT/bearer methods and environment SNOWFLAKE_CORTEX_TOKEN/SNOWFLAKE_CORTEX_PAT. SNOWFLAKE_ACCOUNT configures account/endpoint, not a token.
- SFK02 (K): Account normalization trims strings, removes leading HTTP(S) prefix case-insensitively, all trailing slashes, then trailing .snowflakecomputing.com case-insensitively. Non-string becomes empty. String normalization, not arbitrary URL validation. Missing normalized authorization/token account: Snowflake account is required.
- SFK03 (K): Issuer always https://<normalizedAccount>.snowflakecomputing.com; clientID LOCAL_APPLICATION. Model baseURL does not change issuer. Role trimmed.
- SFK04 (K): Generate PKCE/state, bind127.0.0.1 ephemeral port, redirect http://127.0.0.1:<port>/. Missing numeric address: Missing OAuth callback port. <issuer>/oauth/authorize query client_id,response_type=code,redirect_uri,state,code_challenge,code_challenge_method=S256.
- SFK05 (K): Scope refresh_token without role. Role matching ^[-_A-Za-z0-9]+$ adds session:role:<role>; otherwise session:role-encoded:<encodeURIComponent(role)>. URL query encoding applied afterward. Mode auto; instructions: Complete Snowflake sign-in in your browser.
- SFK06 (K): Callback pathname / without method restriction; other paths404. State mismatch first Invalid OAuth state; otherwise truthy error_description, error, or missing/empty code supplies error. Missing code: Missing authorization code. Error400HTML, valid code/state200HTML releases code BEFORE exchange. No trimmed-code requirement.
- SFK07 (K): POST <issuer>/oauth/token-request URL-form, JSON Accept/User-Agent and Basic auth from UTF-8 LOCAL_APPLICATION:LOCAL_APPLICATION. Initial form grant_type=authorization_code, code=<callbackcode>,redirect_uri=<same>,code_verifier=<same>,client_id=LOCAL_APPLICATION.
- SFK08 (K): Nonempty access_token, optional string refresh_token and numeric expires_in. Select truthy returned refresh_token, else request form refresh_token. Neither truthy: Snowflake token response did not include refresh_token. Initial grant requires returned token; refresh may retain old token.
- SFK09 (K): OAuth/browser access/selected refresh, expiry=currentEpochMs+(expires_in??600)*1000, metadata {account:<normalizedaccount>}, no positive-lifetime clamp. Non2xx: Snowflake token request failed (<status>): <response text> No invented separate token-schema diagnostic.
- SFK10 (K): Environment selection TOKEN??PAT exactly; empty TOKEN masks PAT. Refresh bypass only if selected value truthy: return saved OAuth unchanged even expired. Otherwise normalized stored metadata.account and grant_type=refresh_token,refresh_token=<stored>, client_id=LOCAL_APPLICATION. Bypass does not replace stored credential by env token.
- SFK11 (K): Endpoint account nullish precedence SNOWFLAKE_ACCOUNT, then active saved key configuration.account/metadata.account or OAuth metadata.account, then configured account; normalize afterward. Empty defined values may block fallback. Endpoint/model settings separate from observed OAuth acquisition/model discovery.
- SFK12 (K): Core OAuth reuse strictly >now+300000ms, else applicable refresh, persist only success. Env bypass may return/persist unchanged expired value. Separate retry rule only401 on attempt2, no truthy selected env token, saved browser OAuth: refresh/persist then immediate retry. These are K, not literal Snowflake retry/rotation. No automatic credential removal established.

Frozen artifacts:
- specs/evidence/rust-m0r3-snowflake-browser/facts-v1.json SHA256 9800c5cf7a0df24ec2d8a15879840f246e6bcd018cb2a7558c1ea8f0ad47313b
- specs/evidence/rust-m0r3-snowflake-browser/source-proof1.json SHA256 c493b99cf101ae710a372c8d7cc8bcb195f149f0d428678bcda62dd16fc0acf1
- specs/evidence/rust-m0r3-snowflake-browser/accepted-literal-projection1.json SHA256 b85981af8095bde71502e713379723b4614cedd9d5f3774c8a9b07223cc3a3c1
- specs/evidence/rust-m0r3-snowflake-browser/accepted-console-projection1.json SHA256 74101a4df0f690bc15bb658c79ff70aaee94d97f60bc6407c13aba2a567aac09
- specs/evidence/rust-m0r3-snowflake-browser/accepted-compatibility-projection1.json SHA256 261d61bbcbe599c152b35ac6ae2380a1ea7a3ab37e59a95c190f75f11ee3279f
- specs/evidence/rust-m0r3-snowflake-browser/accepted-roster-ids1.json SHA256 f3870a70ab4dd57aac67eb7d988693fa4afc7df076fd7776bb76b7ef231115c8
